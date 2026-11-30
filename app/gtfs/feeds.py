"""Besleme (veri kaynağı) ayarları.

Bir besleme: kimliği, kodlama/bozulma düzeltmeleri, mod kuralları ve hangi hatların
planlamadan dışarıda bırakılacağı. Önceden tanımlı ayarlar, `docs/veri-kaynaklari.md`'deki
araştırmaya dayanır.
"""
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Optional

from app.gtfs.modes import ModeRules, validate_modes
from app.gtfs.textfix import ascii_katla


@dataclass(frozen=True)
class FeedConfig:
    feed_id: str                                   # kimlik öneki: "iett", "ibb", ...
    name: str
    data_date: Optional[date] = None               # verinin KENDİ tarihi (biliniyorsa)
    source_note: Optional[str] = None
    fix_mojibake: bool = False                     # İETT'de isimlerde çift kodlama bozulması var
    mode_rules: ModeRules = field(default_factory=ModeRules)
    exclude_modes: frozenset = frozenset()         # bu modlardaki hatlar yüklenmez
    exclude_agencies: frozenset = frozenset()      # bu (ham) kurum kimliklerinin hatları yüklenmez
    # Normalleştirilmiş hat sözlüğü ({"short_name", "long_name", "mode", ...}) alıp True dönerse
    # hat yüklenmez (ör. turistik vapur seferleri).
    exclude_route: Optional[Callable[[dict], bool]] = None

    def __post_init__(self):
        if not re.fullmatch(r"[a-z0-9_]{1,32}", self.feed_id):
            raise ValueError(f"feed_id küçük harf/rakam/alt çizgi olmalı: {self.feed_id!r}")
        validate_modes(self.exclude_modes)
        validate_modes(m for _, m in self.mode_rules.name_modes)
        validate_modes(self.mode_rules.agency_modes.values())

    def prefixed(self, ham_id: str) -> str:
        """Ham kimliğe kaynak öneki ekler: "292235" -> "iett:292235"."""
        return f"{self.feed_id}:{ham_id}"


# Turistik / özel vapur seferleri günlük yolculuk planına girmemeli (docs/veri-kaynaklari.md).
_TURISTIK = re.compile(r"BOGAZ(A|DAN)\s+(GIDIS|GELIS)|\bTURU\b|FESTIVAL")


def _turistik_vapur(hat: dict) -> bool:
    if hat.get("mode") != "ferry":
        return False
    metin = ascii_katla(f"{hat.get('short_name', '')} {hat.get('long_name', '')}")
    return bool(_TURISTIK.search(metin))


# İETT: otobüs + metrobüs. Tüm hatlar route_type=3; metrobüs hatları kısa adla ayrılır:
# gerçek veride "34" ile başlayan tüm hatlar metrobüstür (34, 34A, 34AS, 34B, 34BZ, 34C, 34G, 34T,
# 34U, 34Z) ve bu kalıba uyan başka hat yoktur. Adında "METROBÜS" geçen yüzlerce hat metrobüse
# bağlanan normal otobüslerdir. route_type'ı boş olan satırlar bozuk (sütunları kaymış) satırlardır
# ve yüklenmez. İsimlerde UTF-8 çift kodlama bozulması var.
IETT = FeedConfig(
    feed_id="iett",
    name="İETT GTFS (İBB Açık Veri Portalı)",
    data_date=date(2026, 4, 21),
    source_note="iett-gtfs-verisi; tarih portaldaki son güncelleme tarihidir.",
    fix_mojibake=True,
    mode_rules=ModeRules(name_modes=((r"^34[A-Z]*$", "metrobus"),)),
    exclude_modes=frozenset({"other"}),
)

# Çok modlu besleme: Metro İstanbul, Marmaray (TCDD), Şehir Hatları, İDO, Turyol, Dentur,
# minibüs, taksi dolmuş. Kodlama Windows-1254 (reader otomatik algılar).
# TCDD (agency 4) hatları YÜKLENMEZ: 2019 tarihli Marmaray verisi bugünkü hizmetle uyuşmuyor
# (Halkalı-Bahçeşehir, Söğütlüçeşme-Zeytinburnu kalıpları yok, Ataköy-Pendik kalıbı eksik);
# Marmaray, TCDD'nin resmi tarifesinden elle tanımlanır (MARMARAY, data/marmaray.json).
# Minibüs/taksi dolmuş ve tipi bilinmeyen hatlar ilk aşamada yüklenmez. Vapur hatları da yüklenmez:
# 2019 verisi güvenilmez (tek yönlü hatlar, çift kayıtlar, imkânsız süreler); bkz. VAPUR beslemesi.
IBB_MULTIMODAL = FeedConfig(
    feed_id="ibb",
    name="İBB Toplu Ulaşım GTFS (çok modlu, 2018-2020)",
    source_note=(
        "public-transport-gtfs-data; güncellenmeyecek. Veri tarihleri: Metro İstanbul 09.07.2020, "
        "TCDD 16.10.2019 (yüklenmez, bkz. marmaray beslemesi), Şehir Hatları 25.09.2019, İDO 16.10.2019, "
        "Turyol 02.10.2019, Dentur 30.10.2019, Minibüs 20.02.2018, Taksi dolmuş 16.01.2018. "
        "Not: Metro İstanbul bölümü açıklamadaki tarihten yeni (M8 içeriyor, takvim 31.12.2022'den başlıyor)."
    ),
    mode_rules=ModeRules(agency_modes={"4": "rail"}),
    exclude_modes=frozenset({"minibus", "taxi", "other", "ferry"}),
    exclude_agencies=frozenset({"4"}),
    exclude_route=_turistik_vapur,
)

# Vapur: Şehir Hatları'nın resmi kış tarifesinden elle tanımlı (data/vapur.json, bkz. app/gtfs/vapur.py).
VAPUR = FeedConfig(
    feed_id="vapur",
    name="Şehir Hatları vapurları (resmi kış tarifesi, elle tanımlı)",
    data_date=date(2026, 9, 7),
    source_note=(
        "Şehir Hatları 2026-2027 Kış Tarifesi (7 Eylül 2026 - 27 Haziran 2027). Saatler kitapçıktan; "
        "yolculuk süreleri ve iskele konumları yaklaşıktır."
    ),
)

# Marmaray: elle tanımlı (kurallardan üretilir, bkz. app/gtfs/manual.py). Veri tarihi: TCDD tarifesi.
MARMARAY = FeedConfig(
    feed_id="marmaray",
    name="Marmaray (TCDD, elle tanımlı)",
    data_date=date(2026, 5, 5),
    source_note=(
        "TCDD Taşımacılık Marmaray Günlük Tren Saatleri, 5 Mayıs 2026. Çizelge kurallardan üretilir "
        "(data/marmaray.json); istasyon konumları ve süreleri İBB çok modlu GTFS'ten (2019)."
    ),
)

# M11 (Gayrettepe - İstanbul Havalimanı - Halkalı): İBB çok modlu beslemesinde yok; TCDD'nin ilk/son tren saatlerinden elle
# tanımlanır (data/m11.json, scripts/m11_olustur.py). Mod: kısa ada göre metro (route_type 2 olarak üretilir).
M11 = FeedConfig(
    feed_id="m11",
    name="M11 Gayrettepe - İstanbul Havalimanı - Halkalı (TCDD, elle tanımlı)",
    data_date=date(2026, 11, 24),
    source_note=(
        "TCDD Taşımacılık Gayrettepe - İstanbul Havalimanı - Halkalı Metro Hattı ilk ve son tren saatleri "
        "(tcddtasimacilik.gov.tr/marmaray/tr/gayrettepetrensaatleri). Çizelge kurallardan üretilir (data/m11.json)."
    ),
    mode_rules=ModeRules(name_modes=((r"^M11$", "metro"),)),
)

# T5 (Eminönü - Alibeyköy Cep Otogarı tramvayı): İBB çok modlu beslemesinde yok; Vikipedi'deki istasyon listesi, koordinat ve sıklıktan elle
# tanımlanır (data/t5.json, scripts/rayli_olustur.py). İlk/son sefer saatleri resmî tarifeden doğrulanmadı (#80).
T5 = FeedConfig(
    feed_id="t5",
    name="T5 Eminönü - Alibeyköy Cep Otogarı (Metro İstanbul, elle tanımlı)",
    data_date=date(2026, 11, 29),
    source_note="Vikipedi T5 (İstanbul Tramvayı); sıklık 10 dk, 32 dk; saatler doğrulanmadı. Çizelge kurallardan üretilir (data/t5.json).",
    mode_rules=ModeRules(name_modes=((r"^T5$", "tram"),)),
)

# M4 Tavşantepe - Sabiha Gökçen Havalimanı uzantısı (2022): İBB beslemesindeki M4 Tavşantepe'de bitiyor. Ayrı besleme olarak eklenir, Tavşantepe'de
# aktarmayla bağlanır (kesintisiz sefer modellenmedi). Bkz. data/m4_uzatma.json, scripts/rayli_olustur.py (#80).
M4_UZATMA = FeedConfig(
    feed_id="m4x",
    name="M4 Tavşantepe - Sabiha Gökçen Havalimanı uzantısı (Metro İstanbul, elle tanımlı)",
    data_date=date(2026, 11, 30),
    source_note="Vikipedi M4 (İstanbul Metrosu); uzantı 02.10.2022'de açıldı; saatler doğrulanmadı. Çizelge data/m4_uzatma.json'dan.",
    mode_rules=ModeRules(name_modes=((r"^M4$", "metro"),)),
)

# M5 Çekmeköy - Sultanbeyli uzatması: ana hat (Üsküdar - Çekmeköy) İBB beslemesinde; uzatma ayrı besleme olarak eklenir ve Çekmeköy'de
# aktarmayla bağlanır (kesintisiz sefer modellenmedi). Bkz. data/m5_uzatma.json, scripts/rayli_olustur.py (#80).
M5_UZATMA = FeedConfig(
    feed_id="m5x",
    name="M5 Çekmeköy - Sultanbeyli uzatması (Metro İstanbul, elle tanımlı)",
    data_date=date(2026, 11, 29),
    source_note="Vikipedi M5 (İstanbul Metrosu); Çekmeköy-Sultanbeyli 2024-2026'da açıldı; saatler doğrulanmadı. Çizelge data/m5_uzatma.json'dan.",
    mode_rules=ModeRules(name_modes=((r"^M5$", "metro"),)),
)

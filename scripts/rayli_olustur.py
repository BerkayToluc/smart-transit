"""T5, M5 uzatması ve M4 uzantısı için elle tanımlı besleme dosyalarını (data/t5.json, m5_uzatma.json, m4_uzatma.json) üretir (#80, #92).

Neden elle: İBB çok modlu beslemesi (2018-2023) T5'i (Eminönü - Alibeyköy), M5'in Çekmeköy sonrasını (Sultanbeyli'ye kadar) ve M4'ün Tavşantepe
sonrasını (Sabiha Gökçen Havalimanı) içermiyor. İstasyon sırası ve konumları Vikipedi'den (tr.wikipedia.org istasyon sayfalarının koordinatları,
2026-11-29). Süreler hat toplam süresinden (T5: 32 dk / 10,1 km; M5: 50 dk / 36,3 km; M4: 52 dk / 33,5 km) istasyonlar arası mesafeyle orantılı dağıtılır.

SEFER SAATLERİ: `data/metro_tarifeleri.json` (Metro İstanbul sitesi, proje sahibinin 4 Aralık 2026'da yapıştırdığı hat sayfaları). Hafta içi (Pzt-Cum)
kalkış saatleri TEK TEK alınır (Cuma gecesi seferleri dahil); Cumartesi/Pazar için yalnızca sefer sayısı + ilk/son sefer olduğundan eşit aralıklı kural üretilir
(sayı tutacak şekilde yuvarlanmış aralık: YAKLAŞIK). Uzatma beslemelerinin saatleri, tam hat tarifesinin uzatmaya ulaşma süresiyle kaydırılır
(M5: Üsküdar -> Çekmeköy `CEKMEKOY_DK`; M4: Kadıköy -> Tavşantepe `KADIKOY_TAVSANTEPE_DK`): kaydırmalar YAKLAŞIK.

Kullanım:  python scripts/rayli_olustur.py
"""
import json
import math
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from app.gtfs.reader import parse_time  # noqa: E402

VERI_TARIHI = "2026-12-04"
KAYNAK_TR = "https://tr.wikipedia.org/wiki/"
TARIFE_YOLU = os.path.join(KOK, "data", "metro_tarifeleri.json")
CEKMEKOY_DK = 36                # M5: Üsküdar -> Çekmeköy (tüm hat 50 dk; uzatma ~14 dk, geri kalanı 36 dk)
KADIKOY_TAVSANTEPE_DK = 38      # M4: Kadıköy -> Tavşantepe (İBB beslemesindeki M4: 18 durak, 38 dk)
SABIHA_DONUS_DK = 4             # M4: Sabiha Gökçen'de dönüş bekleme süresi (tahmin)

# (kimlik, ad, enlem, boylam): Vikipedi istasyon sayfası koordinatları (5 hane)
T5 = [
    ("eminonu", "Eminönü", 41.01833, 28.97000),
    ("kucukpazar", "Küçükpazar", 41.02139, 28.96306),
    ("cibali", "Cibali", 41.02417, 28.96028),
    ("fener", "Fener", 41.02861, 28.95444),
    ("balat", "Balat", 41.03417, 28.94806),
    ("ayvansaray", "Ayvansaray", 41.03972, 28.94389),
    ("feshane", "Feshane", 41.04556, 28.93806),
    ("eyupsultan_teleferik", "Eyüpsultan Teleferik", 41.05056, 28.93528),
    ("eyupsultan_devlet_hastanesi", "Eyüpsultan Devlet Hastanesi", 41.05667, 28.94111),
    ("silahtaraga_mahallesi", "Silahtarağa Mahallesi", 41.06472, 28.94306),
    ("universite", "Üniversite", 41.06972, 28.94278),
    ("alibeykoy_merkez", "Alibeyköy Merkez", 41.07361, 28.94583),
    ("alibeykoy_metro", "Alibeyköy Metro", 41.07833, 28.94944),
    ("alibeykoy_cep_otogari", "Alibeyköy Cep Otogarı", 41.08694, 28.94389),
]
# M5: Çekmeköy (mevcut hattın son durağı, aktarma noktası) ve işletmedeki uzatma (Sultanbeyli'ye kadar)
M5_UZATMA = [
    ("cekmekoy", "Çekmeköy", 41.01444, 29.18917),
    ("meclis", "Meclis", 41.00972, 29.19889),
    ("sarigazi", "Sarıgazi", 41.01000, 29.21250),
    ("sancaktepe_sehir_hastanesi", "Sancaktepe Şehir Hastanesi", 41.00139, 29.21722),
    ("sancaktepe", "Sancaktepe", 40.99222, 29.22889),
    ("samandira_merkez", "Samandıra Merkez", 40.98361, 29.23139),
    ("veysel_karani", "Veysel Karani", 40.96917, 29.23972),
    ("hasanpasa", "Hasanpaşa", 40.96861, 29.25472),
    ("sultanbeyli", "Sultanbeyli", 40.96611, 29.27250),
]
# M4: İBB beslemesindeki M4 Tavşantepe'de bitiyor; Tavşantepe - Sabiha Gökçen Havalimanı uzantısı (2 Ekim 2022) yok. Tavşantepe bağlantı durağı.
M4_UZATMA = [
    ("tavsantepe", "Tavşantepe", 40.88222, 29.24889),
    ("fevzi_cakmak_hastane", "Fevzi Çakmak-Hastane", 40.88889, 29.26250),
    ("yayalar_seyhli", "Yayalar-Şeyhli", 40.90389, 29.27556),
    ("kurtkoy", "Kurtköy", 40.91000, 29.29667),
    ("sabiha_gokcen_havalimani", "Sabiha Gökçen Havalimanı", 40.90639, 29.31139),
]


def _km(a, b):
    r = 6371.0088
    p1, p2 = math.radians(a[2]), math.radians(b[2])
    dp, dl = p2 - p1, math.radians(b[3] - a[3])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def ofsetler(ist, saniye_km=None, toplam_sn=None, en_az_sn=60):
    """İstasyonlar arası mesafeyle orantılı ofset (sn). `toplam_sn` verilirse toplam süre tam o olur; yoksa `saniye_km` ile ölçeklenir."""
    ara = [_km(ist[i], ist[i + 1]) for i in range(len(ist) - 1)]
    olcek = toplam_sn / sum(ara) if toplam_sn else saniye_km
    o, t = [0], 0
    for km in ara:
        t += max(en_az_sn, round(km * olcek / 10) * 10)
        o.append(t)
    if toplam_sn:  # yuvarlama/en az süre sonrası toplamı tam hedefe getir (son aralığa)
        o[-1] += toplam_sn - o[-1]
    return o


def tarife_oku() -> dict:
    with open(TARIFE_YOLU, encoding="utf-8") as f:
        return json.load(f)


def kaydir(saat: str, dk: int) -> str:
    """"06:13" + 36 dk -> "06:49"; gece yarısından sonrası 24 saati aşar ("24:13")."""
    sn = parse_time(saat) + dk * 60
    return f"{sn // 3600:02d}:{sn % 3600 // 60:02d}"


def aralik_dk(g: dict) -> int:
    """Yalnızca sefer sayısı + ilk/son sefer biliniyorsa eşit aralık (dk): (son - ilk) / (sefer - 1), en az 1."""
    return max(1, round((parse_time(g["son"]) - parse_time(g["ilk"])) / 60 / (g["sefer"] - 1)))


HIZMETLER = {
    "pzt_per": {"gunler": [1, 1, 1, 1, 0, 0, 0], "aciklama": "Pazartesi-Perşembe"},
    "cuma": {"gunler": [0, 0, 0, 0, 1, 0, 0], "aciklama": "Cuma (gece seferleri dahil)"},
    "cumartesi": {"gunler": [0, 0, 0, 0, 0, 1, 0], "aciklama": "Cumartesi"},
    "pazar": {"gunler": [0, 0, 0, 0, 0, 0, 1], "aciklama": "Pazar"},
}


def yon_seferleri(y: dict, kayma_dk: int) -> list:
    """Bir yönün tarifesinden `seferler` listesi: Pzt-Per ve Cuma tek tek saat; Cumartesi/Pazar eşit aralıklı kural. `kayma_dk` saatleri kaydırır."""
    hi = y["hafta_ici"]
    kay = lambda liste: [kaydir(t, kayma_dk) for t in liste]  # noqa: E731
    sf = [{"hizmet": "pzt_per", "saatler": kay(hi["saatler"])},
          {"hizmet": "cuma", "saatler": kay(hi["saatler"] + y.get("cuma_gecesi", []))}]
    for ad in ("cumartesi", "pazar"):
        g = y[ad]
        sf.append({"hizmet": ad, "araliklar": [{"ilk": kaydir(g["ilk"], kayma_dk), "son": kaydir(g["son"], kayma_dk), "aralik_dk": aralik_dk(g)}]})
    return sf


def tanim(besleme, kurum, hat, ist, ofs, yonler):
    """`yonler`: [(yon_no, baslik, nereden_indeksi, nereye_indeksi, tarife_yonu, kayma_dk)]."""
    kaliplar = []
    for yon_no, baslik, i, j, tarife, kayma in yonler:
        a, b = ist[i], ist[j]
        kaliplar.append({"id": f"{a[0]}_{b[0]}", "hat": hat["id"], "yon": yon_no, "baslik": baslik, "nereden": a[0], "nereye": b[0],
                         "seferler": yon_seferleri(tarife, kayma)})
    return {
        "besleme": besleme,
        "kurum": kurum,
        "istasyonlar": [{"id": i[0], "ad": i[1], "enlem": i[2], "boylam": i[3], "ofset_sn": o} for i, o in zip(ist, ofs)],
        "hizmetler": HIZMETLER,
        "hatlar": [hat],
        "kaliplar": kaliplar,
    }


KURUM = {"id": "metro_istanbul", "ad": "Metro İstanbul", "url": "https://www.metro.istanbul"}
TARIFE_NOTU = ("Sefer saatleri: Metro İstanbul sitesi (data/metro_tarifeleri.json, 4 Aralık 2026): hafta içi tek tek; Cumartesi/Pazar yalnızca sefer sayısı + ilk/son "
               "sefer olduğundan eşit aralıkla YAKLAŞIK (yaklasik).")


def uret():
    t = tarife_oku()
    t5_ofs = ofsetler(T5, toplam_sn=32 * 60, en_az_sn=60)
    t5 = tanim(
        {"id": "t5", "ad": "T5 Eminönü - Alibeyköy Cep Otogarı (Metro İstanbul, elle tanımlı)", "veri_tarihi": VERI_TARIHI,
         "kaynak": f"Vikipedi {KAYNAK_TR}T5_(İstanbul_Tramvayı) ve istasyon sayfaları: 14 istasyon, 10,1 km, yolculuk süresi 32 dk; süreler mesafeyle "
                   f"orantılı dağıtıldı. {TARIFE_NOTU} Saatler hattın başlangıç istasyonundan kabul edildi."},
        KURUM, {"id": "t5", "kisa_ad": "T5", "uzun_ad": "Eminönü - Alibeyköy Cep Otogarı"}, T5, t5_ofs,
        [(0, "Alibeyköy Cep Otogarı", 0, -1, t["hatlar"]["T5"]["yonler"]["alibeykoy"], 0),
         (1, "Eminönü", -1, 0, t["hatlar"]["T5"]["yonler"]["eminonu"], 0)])
    m5_ofs = ofsetler(M5_UZATMA, saniye_km=50 * 60 / 36.3, en_az_sn=90)
    m5 = tanim(
        {"id": "m5x", "ad": "M5 Çekmeköy - Sultanbeyli uzatması (Metro İstanbul, elle tanımlı)", "veri_tarihi": VERI_TARIHI,
         "kaynak": f"Vikipedi {KAYNAK_TR}M5_(İstanbul_Metrosu): Çekmeköy - Samandıra Merkez 16.03.2024, Sancaktepe Şehir Hastanesi ve Samandıra Merkez - "
                   f"Sultanbeyli 22.05.2026; süreler hat ortalamasından (36,3 km / 50 dk) mesafeyle ölçeklendi. {TARIFE_NOTU} Sultanbeyli yönü saatleri Üsküdar "
                   f"kalkışlarının {CEKMEKOY_DK} dk (Üsküdar -> Çekmeköy) kaydırılmışı, Üsküdar yönü saatleri Sultanbeyli kalkışları (yaklasik). Ana hat "
                   f"(Üsküdar - Çekmeköy) İBB beslemesinde; bu besleme Çekmeköy'de ona AKTARMAYLA bağlanır (kesintisiz sefer modellenmedi)."},
        KURUM, {"id": "m5x", "kisa_ad": "M5", "uzun_ad": "Çekmeköy - Sultanbeyli (uzatma)"}, M5_UZATMA, m5_ofs,
        [(0, "Sultanbeyli", 0, -1, t["hatlar"]["M5"]["yonler"]["sultanbeyli"], CEKMEKOY_DK),
         (1, "Çekmeköy", -1, 0, t["hatlar"]["M5"]["yonler"]["uskudar"], 0)])
    m4_ofs = ofsetler(M4_UZATMA, saniye_km=52 * 60 / 33.5, en_az_sn=90)
    m4_ek_dk = round(m4_ofs[-1] / 60)
    m4 = tanim(
        {"id": "m4x", "ad": "M4 Tavşantepe - Sabiha Gökçen Havalimanı uzantısı (Metro İstanbul, elle tanımlı)", "veri_tarihi": VERI_TARIHI,
         "kaynak": f"Vikipedi {KAYNAK_TR}M4_(İstanbul_Metrosu): Tavşantepe - Sabiha Gökçen Hvl. 2 Ekim 2022, 4 istasyon, 7,4 km; süreler hat ortalamasından "
                   f"(33,5 km / 52 dk) mesafeyle ölçeklendi. {TARIFE_NOTU} Yalnızca Sabiha Gökçen yönü tarifesi var: Tavşantepe kalkışları Kadıköy kalkışlarının "
                   f"{KADIKOY_TAVSANTEPE_DK} dk, Sabiha Gökçen'den dönüş kalkışları {KADIKOY_TAVSANTEPE_DK + m4_ek_dk + SABIHA_DONUS_DK} dk kaydırılmışıdır (yaklasik). Ana hat "
                   f"(Kadıköy - Tavşantepe) İBB beslemesinde; bu besleme Tavşantepe'de ona AKTARMAYLA bağlanır (kesintisiz sefer modellenmedi)."},
        KURUM, {"id": "m4x", "kisa_ad": "M4", "uzun_ad": "Tavşantepe - Sabiha Gökçen Havalimanı (uzantı)"}, M4_UZATMA, m4_ofs,
        [(0, "Sabiha Gökçen Havalimanı", 0, -1, t["hatlar"]["M4"]["yonler"]["sabiha"], KADIKOY_TAVSANTEPE_DK),
         (1, "Tavşantepe", -1, 0, t["hatlar"]["M4"]["yonler"]["sabiha"], KADIKOY_TAVSANTEPE_DK + m4_ek_dk + SABIHA_DONUS_DK)])
    return {"t5.json": t5, "m5_uzatma.json": m5, "m4_uzatma.json": m4}


if __name__ == "__main__":
    for ad, t in uret().items():
        yol = os.path.join(KOK, "data", ad)
        with open(yol, "w", encoding="utf-8", newline="\n") as f:
            json.dump(t, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(yol, len(t["istasyonlar"]), "istasyon; toplam", t["istasyonlar"][-1]["ofset_sn"] // 60, "dk")

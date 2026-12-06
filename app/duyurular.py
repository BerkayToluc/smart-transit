"""İETT hat duyuruları (#28): rota kartında uyarı rozeti için.

Kaynak: İETT Duyurular servisi (`GetDuyurular_json`, parametresiz; İETT Web Servis Kullanım Dokümanı v1.5, 5.1). Gerçek yanıt (yerelde alındı):
`HATKODU` (hat kodu, ör. "10B"), `HAT` (hat adı), `TIP`, `GUNCELLEME_SAATI` ("Kayit Saati: 16:07": yalnız saat, tarih yok: bugüne ait), `MESAJ`.
İki tip vardır:
  * `Günlük`: hattın o günkü güzergah/durak değişikliği (ör. "MAÇ NEDENIYLE ... CADDESI KAPALIDIR ...") -> tür "line".
  * `Sefer`: tek bir seferin iptali ("TEPEÜSTÜ dan Saat 20:10 de hareket etmesi planlanan seferimiz çesitli nedenlerle yapilamayacaktir.") -> tür "trip"
    (durak adı ve kalkış saati ayrıştırılır; rota kartındaki sefer, ilk durağı ve kalkış saatiyle eşleşirse `trip_match`).

Plan isteğini bekletmemek için istek yolunda ASLA ağ çağrısı yapılmaz: önbellek arka plan iş parçacığında yenilenir (başarıda 5 dk, hatada 1 dk).
Servis yanıt vermezse eldeki (bayat) veri kullanılır, hiç yoksa duyuru gösterilmez (rota yine çalışır).
"""
import json
import logging
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

import requests

from app.gtfs.textfix import ascii_katla

logger = logging.getLogger(__name__)
URL = "https://api.ibb.gov.tr/iett/UlasimDinamikVeri/Duyurular.asmx"
ISLEM = "GetDuyurular_json"
NS = "http://tempuri.org/"
ZAMAN_ASIMI = (3, 6)                 # (bağlanma, okuma) sn
BASARI_SN = 300                      # başarılı yanıt önbellek süresi
HATA_SN = 60                         # başarısızlıktan sonra yeniden deneme aralığı
BAGLANTI_HATA_SN = 600               # servise hiç bağlanılamıyorsa (bulut IP engeli) deneme aralığı
BAYAT_SN = 3600                      # bundan eski veri hiç kullanılmaz
EN_COK_SEFER_DUYURUSU = 5            # bir etapta gösterilecek eşleşmeyen sefer iptali sayısı
SEFER_DESENI = re.compile(r"^\s*(?:(?P<durak>.+?)\s+)?(?:dan|den|tan|ten)\s+saat\s+(?P<saat>\d{1,2}:\d{2})\s+de\s+hareket", re.IGNORECASE)
KAYIT_DESENI = re.compile(r"(\d{1,2}:\d{2})")

_kilit = threading.Lock()
_durum: Dict = {"veri": {}, "an": 0.0, "deneme": 0.0, "ok": None, "adet": 0, "yenileniyor": False, "bekle": HATA_SN}


class DuyuruHatasi(Exception):
    baglanti = False                 # bağlantı düzeyinde hata (zaman aşımı/ağ engeli): yeniden deneme aralığı uzar


def _zarf() -> str:
    return ('<?xml version="1.0" encoding="utf-8"?><soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
            f'<{ISLEM} xmlns="{NS}"></{ISLEM}></soap:Body></soap:Envelope>')


def indir(http_post=requests.post) -> list:
    """Servisten ham duyuru listesini alır; her türlü hata DuyuruHatasi olur."""
    try:
        y = http_post(URL, data=_zarf().encode("utf-8"), timeout=ZAMAN_ASIMI,
                      headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{NS}{ISLEM}"'})
        y.raise_for_status()
        sonuc = ET.fromstring(y.text).find(f".//{{{NS}}}{ISLEM}Result")
        if sonuc is None or not (sonuc.text or "").strip():
            raise DuyuruHatasi("sonuç boş")
        veri = json.loads(sonuc.text)
    except DuyuruHatasi:
        raise
    except (requests.RequestException, ET.ParseError, ValueError) as e:
        hata = DuyuruHatasi(f"{type(e).__name__}: {e}")
        hata.baglanti = isinstance(e, requests.ConnectionError)
        raise hata from e
    if not isinstance(veri, list):
        raise DuyuruHatasi(f"liste değil: {type(veri).__name__}")
    return veri


def _kayit_saati(metin: str) -> Optional[str]:
    m = KAYIT_DESENI.search(metin or "")
    return m.group(1).rjust(5, "0") if m else None


def duzenle(ham: list) -> Dict[str, List[dict]]:
    """Ham listeyi {katlanmış hat kodu: [duyuru, ...]} sözlüğüne çevirir. Duyuru: {kind, message, recorded_at, stop, time}."""
    sonuc: Dict[str, List[dict]] = {}
    for d in ham:
        if not isinstance(d, dict):
            continue
        kod = ascii_katla(str(d.get("HATKODU", "")).strip())
        mesaj = " ".join(str(d.get("MESAJ", "")).split())
        if not kod or not mesaj:
            continue
        sefer = str(d.get("TIP", "")).strip().lower().startswith("sefer")
        e = {"kind": "trip" if sefer else "line", "message": mesaj, "recorded_at": _kayit_saati(str(d.get("GUNCELLEME_SAATI", ""))),
             "stop": None, "time": None}
        if sefer and (m := SEFER_DESENI.match(mesaj)):
            e["stop"], e["time"] = (m.group("durak") or "").strip() or None, m.group("saat").rjust(5, "0")   # İETT bazen durak adını boş bırakır
        sonuc.setdefault(kod, []).append(e)
    return sonuc


def _yenile(http_post=requests.post) -> None:
    try:
        ham = indir(http_post)
        veri = duzenle(ham)
        with _kilit:
            _durum.update(veri=veri, an=time.monotonic(), ok=True, adet=len(ham), bekle=HATA_SN)
    except DuyuruHatasi as e:
        logger.warning("İETT duyuruları alınamadı: %s", e)
        with _kilit:
            _durum["ok"] = False
            _durum["bekle"] = BAGLANTI_HATA_SN if e.baglanti else HATA_SN
    finally:
        with _kilit:
            _durum["deneme"] = time.monotonic()
            _durum["yenileniyor"] = False


def yenile_gerekirse(http_post=requests.post, arka_plan: bool = True) -> None:
    """Önbellek bayatsa yenilemeyi başlatır (arka planda; çağıran beklemez). `IETT_DUYURU_DEVRE_DISI=1` ve varsayılan HTTP istemcisiyle (testler) hiçbir şey yapmaz."""
    if os.getenv("IETT_DUYURU_DEVRE_DISI") == "1" and http_post is requests.post:
        return
    with _kilit:
        simdi = time.monotonic()
        bekleme = BASARI_SN if _durum["ok"] else _durum["bekle"]
        if _durum["yenileniyor"] or (_durum["deneme"] and simdi - _durum["deneme"] < bekleme):
            return
        _durum["yenileniyor"] = True
    if arka_plan:
        threading.Thread(target=_yenile, args=(http_post,), name="iett-duyuru", daemon=True).start()
    else:
        _yenile(http_post)


def hat_duyurulari(hat_kodu: Optional[str]) -> List[dict]:
    """Bir hattın eldeki duyuruları (ağ çağrısı yapmaz; gerekirse arka planda yenilemeyi başlatır)."""
    if not hat_kodu:
        return []
    yenile_gerekirse()
    with _kilit:
        if time.monotonic() - _durum["an"] > BAYAT_SN:
            return []
        return list(_durum["veri"].get(ascii_katla(hat_kodu.strip()), []))


def _saat_sn(saat: str) -> int:
    sa, dk = saat.split(":")
    return int(sa) * 3600 + int(dk) * 60


def etap_icin(hat_kodu: Optional[str], ilk_durak_adi: str, ilk_durak_saat_sn: int) -> List[dict]:
    """Bir etap için gösterilecek duyurular: hattın tüm güzergah duyuruları + bu seferin iptali (eşleşirse `trip_match`) + AYNI uçtan (ilk durak) kalkan diğer seferlerin iptalleri (bu seferin saatine en yakın 5).

    Eşleşme: duyurudaki durak adı, etabın seferinin İLK durağıyla (Türkçe karakter/büyük harf duyarsız, önek) ve kalkış saati ±1 dk."""
    liste = hat_duyurulari(hat_kodu)
    if not liste:
        return []
    ilk = ascii_katla(ilk_durak_adi)
    cikti, eslesen, digerleri = [], [], []
    for d in liste:
        e = dict(d, trip_match=False)
        if d["kind"] != "trip":
            cikti.append(e)
        elif d["stop"] and d["time"]:
            durak = ascii_katla(d["stop"])
            if not (ilk.startswith(durak) or durak.startswith(ilk)):
                continue                                           # başka uçtan (ters yön) kalkan sefer: bu etabı ilgilendirmez
            if abs(_saat_sn(d["time"]) - ilk_durak_saat_sn) <= 60:
                e["trip_match"] = True
                eslesen.append(e)
            else:
                digerleri.append(e)
        # durağı/saati ayrıştırılamayan sefer duyurusu yön ve saat bilinmediğinden etapta gösterilmez
    digerleri.sort(key=lambda e: abs(_saat_sn(e["time"]) - ilk_durak_saat_sn))
    return eslesen + cikti + digerleri[:EN_COK_SEFER_DUYURUSU]


def durum() -> dict:
    """/health için: {"durum": bilinmiyor|ok|erisilemiyor, "duyuru": N, "saniye_once": ...}."""
    with _kilit:
        if _durum["ok"] is None:
            return {"durum": "bilinmiyor"}
        return {"durum": "ok" if _durum["ok"] else "erisilemiyor", "duyuru": _durum["adet"], "saniye_once": round(time.monotonic() - _durum["deneme"], 1)}


def sifirla() -> None:
    """Testler için."""
    with _kilit:
        _durum.update(veri={}, an=0.0, deneme=0.0, ok=None, adet=0, yenileniyor=False, bekle=HATA_SN)

"""İETT PlanlananSeferSaati servisini dener (#15): bir hattın ya da bir DURAĞIN planlı sefer saatleri.

Servis: https://api.ibb.gov.tr/iett/UlasimAnaVeri/PlanlananSeferSaati.asmx. WSDL'inde `GetPlanlananSeferSaati_json(HatKodu)` ve şemada
`GetPlanlananSeferSaatiAraDurak_json(DurakKodu)` (ara duraktaki planlı saatler) geçer. İETT GTFS'inde birçok hattın yalnızca ilk/son durak saati
vardır, aradaki duraklar sıraya göre doldurulur (hatalı süre); ara durak saatleri servisten alınabilirse bu boşluk gerçek veriyle kapanır.
Bulut IP'lerinden erişim engellenmiş olabilir: yerel makinede çalıştırın.

Kullanım:
    python scripts/iett_planli_saat.py --durak 291234        # bir durağın planlı saatleri (GTFS durak kimliğindeki sayı: iett:291234)
    python scripts/iett_planli_saat.py --hat 145T            # bir hattın planlı saatleri (kontrol için)
Yanıtın tamamı gtfs_data/iett_planli_*.json dosyasına yazılır; ilk satırlar ve alan adları ekrana basılır.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_kacis

import requests

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://api.ibb.gov.tr/iett/UlasimAnaVeri/PlanlananSeferSaati.asmx"
NS = "http://tempuri.org/"
HAT_DESENI = re.compile(r"^[0-9A-Za-zÇĞİÖŞÜçğıöşü./\-]{1,20}$")
DURAK_DESENI = re.compile(r"^\d{1,10}$")


class ServisHatasi(Exception):
    pass


def zarf(islem: str, alan=None, deger: str = "") -> str:
    """SOAP zarfı. `alan` None ise parametresiz işlem (örn. GetDuyurular_json)."""
    govde = f"<{alan}>{xml_kacis(deger)}</{alan}>" if alan else ""
    return (f'<?xml version="1.0" encoding="utf-8"?>'
            f'<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
            f'xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><{islem} xmlns="{NS}">{govde}'
            f'</{islem}></soap:Body></soap:Envelope>')


def cagir(islem: str, alan=None, deger: str = "", *, url: str = URL, http_post=requests.post, zaman_asimi: int = 30):
    """SOAP çağrısı; `<islem>Result` içindeki JSON dizesini çözüp döndürür. SOAP Fault ve HTTP hatası ServisHatasi olur."""
    basliklar = {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{NS}{islem}"'}
    try:
        y = http_post(url, data=zarf(islem, alan, deger).encode("utf-8"), headers=basliklar, timeout=zaman_asimi)
    except requests.RequestException as e:
        raise ServisHatasi(f"bağlantı hatası: {e}") from e
    try:
        kok = ET.fromstring(y.text)
    except ET.ParseError as e:
        raise ServisHatasi(f"HTTP {y.status_code}: yanıt XML değil: {y.text[:200]!r}") from e
    fault = kok.find(".//{http://schemas.xmlsoap.org/soap/envelope/}Fault")
    if fault is not None:
        msg = fault.findtext("faultstring") or ET.tostring(fault, encoding="unicode")[:200]
        raise ServisHatasi(f"SOAP Fault (HTTP {y.status_code}): {msg}")
    sonuc = kok.find(f".//{{{NS}}}{islem}Result")
    if sonuc is None or not (sonuc.text or "").strip():
        raise ServisHatasi(f"HTTP {y.status_code}: sonuç boş")
    try:
        return json.loads(sonuc.text)
    except ValueError as e:
        raise ServisHatasi(f"sonuç JSON değil: {sonuc.text[:200]!r}") from e


def ozet(veri) -> str:
    """Yanıtın şekli: satır sayısı ve alan adları (ilk satırdan) ile ilk 5 satır."""
    if not isinstance(veri, list):
        return f"liste değil: {type(veri).__name__}: {str(veri)[:300]}"
    if not veri:
        return "0 satır (boş liste)"
    alanlar = list(veri[0]) if isinstance(veri[0], dict) else []
    satirlar = "\n".join("  " + json.dumps(s, ensure_ascii=False) for s in veri[:5])
    return f"{len(veri)} satır; alanlar: {', '.join(alanlar)}\n{satirlar}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--durak", help="durak kodu (GTFS kimliği iett:291234 ise 291234)")
    g.add_argument("--hat", help="hat kodu (örn. 145T)")
    a = ap.parse_args(argv)
    if a.durak:
        if not DURAK_DESENI.match(a.durak):
            print("--durak yalnızca rakam olmalı (örn. 291234)")
            return 2
        islem, alan, deger, ad = "GetPlanlananSeferSaatiAraDurak_json", "DurakKodu", a.durak, f"durak_{a.durak}"
    else:
        if not HAT_DESENI.match(a.hat):
            print("--hat geçersiz")
            return 2
        islem, alan, deger, ad = "GetPlanlananSeferSaati_json", "HatKodu", a.hat, f"hat_{a.hat}"
    print(f"== {islem}({alan}={deger})")
    try:
        veri = cagir(islem, alan, deger)
    except ServisHatasi as e:
        print("HATA:", e)
        return 1
    print(ozet(veri))
    yol = os.path.join(KOK, "gtfs_data", f"iett_planli_{ad}.json")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    print(f"-> {yol}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

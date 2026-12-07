"""İETT canlı servislerini yoklar ve HTTP hatasında İBB'nin döndürdüğü gövdeyi (SOAP Fault) gösterir.

`app/live.py` yalnızca "500 Server Error" yazar; hatanın gerçek nedeni yanıt gövdesindedir. Kullanım (proje kökünden):
    python scripts/iett_canli_yokla.py            # hat 34
    python scripts/iett_canli_yokla.py --hat 15F
"""
import argparse
import re
import sys

import requests

CANLI = "https://api.ibb.gov.tr/iett/FiloDurum/SeferGerceklesme.asmx"
DUYURU = "https://api.ibb.gov.tr/iett/UlasimDinamikVeri/Duyurular.asmx"
NS = "http://tempuri.org/"


def zarf(islem: str, ic: str = "") -> str:
    return ('<?xml version="1.0" encoding="utf-8"?><soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
            f'<{islem} xmlns="{NS}">{ic}</{islem}></soap:Body></soap:Envelope>')


def istek(ad: str, url: str, islem: str, ic: str = "") -> None:
    print(f"== {ad}: POST {url.rsplit('/', 1)[-1]} {islem}")
    try:
        y = requests.post(url, data=zarf(islem, ic).encode("utf-8"), timeout=(6, 15),
                          headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{NS}{islem}"'})
    except requests.RequestException as e:
        print(f"   bağlantı hatası: {type(e).__name__}: {e}")
        return
    print(f"   HTTP {y.status_code}, {len(y.content)} bayt, {y.elapsed.total_seconds():.1f} sn")
    govde = re.sub(r"\s+", " ", y.text).strip()
    print(f"   gövde: {govde[:700]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hat", default="34")
    a = ap.parse_args()
    for ad, url in (("canlı servis WSDL", CANLI + "?WSDL"), ("duyuru servisi WSDL", DUYURU + "?WSDL")):
        try:
            y = requests.get(url, timeout=(6, 15))
            print(f"== {ad}: HTTP {y.status_code}, {len(y.content)} bayt")
        except requests.RequestException as e:
            print(f"== {ad}: bağlantı hatası {type(e).__name__}: {e}")
    istek("canlı konum", CANLI, "GetHatOtoKonum_json", f"<HatKodu>{a.hat}</HatKodu>")
    istek("duyurular", DUYURU, "GetDuyurular_json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

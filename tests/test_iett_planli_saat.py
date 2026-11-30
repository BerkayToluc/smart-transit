"""scripts/iett_planli_saat.py: SOAP zarfı, JSON sonuç ayrıştırma, Fault/boş/bozuk yanıt hataları, giriş doğrulama."""
import json
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import iett_planli_saat as ips  # noqa: E402


class Yanit:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status


def sonuc_zarfi(islem, icerik):
    return (f'<?xml version="1.0"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
            f'<{islem}Response xmlns="http://tempuri.org/"><{islem}Result>{icerik}</{islem}Result></{islem}Response></soap:Body></soap:Envelope>')


def test_zarf_xml_kacisli_ve_islem_adli():
    z = ips.zarf("GetPlanlananSeferSaatiAraDurak_json", "DurakKodu", "1<2&3")
    assert "<DurakKodu>1&lt;2&amp;3</DurakKodu>" in z and 'xmlns="http://tempuri.org/"' in z


def test_cagir_json_sonucu_cozer_ve_soapaction_gonderir():
    veri = [{"SHATKODU": "145T", "DT": "08:37"}]
    gonderilen = {}

    def post(url, data, headers, timeout):
        gonderilen.update(url=url, headers=headers, data=data.decode())
        return Yanit(sonuc_zarfi("GetPlanlananSeferSaatiAraDurak_json", json.dumps(veri).replace('"', "&quot;")))

    assert ips.cagir("GetPlanlananSeferSaatiAraDurak_json", "DurakKodu", "291234", http_post=post) == veri
    assert gonderilen["headers"]["SOAPAction"] == '"http://tempuri.org/GetPlanlananSeferSaatiAraDurak_json"'
    assert gonderilen["url"] == ips.URL and "<DurakKodu>291234</DurakKodu>" in gonderilen["data"]


@pytest.mark.parametrize("yanit,parca", [
    (Yanit('<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault><faultstring>Server was unable to process request</faultstring></s:Fault></s:Body></s:Envelope>', 500), "SOAP Fault"),
    (Yanit("<html>403 Forbidden</html>x", 403), "XML değil"),
    (Yanit(sonuc_zarfi("X_json", "")), "sonuç boş"),
    (Yanit(sonuc_zarfi("X_json", "bozuk{")), "JSON değil"),
])
def test_cagir_hata_turleri(yanit, parca):
    with pytest.raises(ips.ServisHatasi, match=parca):
        ips.cagir("X_json", "HatKodu", "1", http_post=lambda *a, **k: yanit)


def test_cagir_baglanti_hatasi():
    def post(*a, **k):
        raise requests.ConnectionError("tünel kapandı")

    with pytest.raises(ips.ServisHatasi, match="bağlantı hatası"):
        ips.cagir("X_json", "HatKodu", "1", http_post=post)


def test_ozet_ve_giris_dogrulama(monkeypatch, capsys):
    assert "0 satır" in ips.ozet([]) and "liste değil" in ips.ozet({"a": 1})
    o = ips.ozet([{"A": 1, "B": 2}] * 7)
    assert "7 satır; alanlar: A, B" in o and o.count('{"A": 1, "B": 2}') == 5          # yalnızca ilk 5 satır
    assert ips.main(["--durak", "abc"]) == 2 and ips.main(["--hat", "<x>"]) == 2

"""İETT hat duyuruları (#28): ayrıştırma, sefer eşleştirme, önbellek/yenileme, plan yanıtında `alerts`, /health."""
import json

import pytest
import requests

from app import duyurular
from app.routing import servis
from tests.test_routing import HAFTA_ICI, ag  # noqa: F401  (ag: fixture)

HAM = [
    {"HATKODU": "10B", "HAT": "BOSTANCI - KADIKÖY", "TIP": "Günlük", "GUNCELLEME_SAATI": "Kayit Saati: 16:07",
     "MESAJ": "MAÇ NEDENIYLE RECEP PEKER CADDESI KAPALIDIR.  ARAÇLARIMIZ IHLAMUR DURAGINDAN GÜZERGAHA GIRECEKTIR."},
    {"HATKODU": "11H", "HAT": "ORTAÇESME - ÜMRANIYE", "TIP": "Sefer", "GUNCELLEME_SAATI": "Kayit Saati: 04:04",
     "MESAJ": "TEPEÜSTÜ dan Saat 20:10 de hareket etmesi planlanan seferimiz  çesitli nedenlerle yapilamayacaktir."},
    {"HATKODU": "11ÜS", "HAT": "SULTANBEYLI - ÜSKÜDAR ", "TIP": "Sefer", "GUNCELLEME_SAATI": "Kayit Saati: 4:04",
     "MESAJ": "SULTANBEYLI dan Saat 8:05 de hareket etmesi planlanan seferimiz yapilamayacaktir."},
    {"HATKODU": "129L", "TIP": "Sefer", "GUNCELLEME_SAATI": "Kayit Saati: 04:04", "MESAJ": "Başka bir biçimde yazılmış sefer duyurusu"},
    {"HATKODU": "", "TIP": "Günlük", "MESAJ": "hat kodu yok"},
    {"HATKODU": "X1", "TIP": "Günlük", "MESAJ": "   "},
    "bozuk satır",
]


@pytest.fixture(autouse=True)
def temiz():
    duyurular.sifirla()
    yield
    duyurular.sifirla()


class Yanit:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def zarf(veri):
    govde = json.dumps(veri).replace('"', "&quot;")
    return ('<?xml version="1.0"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
            f'<GetDuyurular_jsonResponse xmlns="http://tempuri.org/"><GetDuyurular_jsonResult>{govde}</GetDuyurular_jsonResult>'
            "</GetDuyurular_jsonResponse></soap:Body></soap:Envelope>")


def test_duzenle_turleri_saat_ve_sefer_ayristirma():
    d = duyurular.duzenle(HAM)
    assert set(d) == {"10B", "11H", "11US", "129L"}                                  # Türkçe karakter katlanır, boş hat/mesaj atlanır
    assert d["10B"][0] == {"kind": "line", "message": "MAÇ NEDENIYLE RECEP PEKER CADDESI KAPALIDIR. ARAÇLARIMIZ IHLAMUR DURAGINDAN GÜZERGAHA GIRECEKTIR.",
                           "recorded_at": "16:07", "stop": None, "time": None}        # fazla boşluklar tekleşir
    assert d["11H"][0]["kind"] == "trip" and d["11H"][0]["stop"] == "TEPEÜSTÜ" and d["11H"][0]["time"] == "20:10"
    assert d["11US"][0]["time"] == "08:05" and d["11US"][0]["recorded_at"] == "04:04"      # tek haneli saatler 0'la tamamlanır
    assert d["129L"][0]["kind"] == "trip" and d["129L"][0]["stop"] is None                   # ayrıştırılamayan sefer duyurusu yine de korunur
    bos = duyurular.duzenle([{"HATKODU": "132P", "TIP": "Sefer", "MESAJ": "  dan Saat 20:12 de hareket etmesi planlanan seferimiz yapilamayacaktir."}])
    assert bos["132P"][0]["stop"] is None and bos["132P"][0]["time"] == "20:12"              # durak adı boş gelen gerçek duyuru


def test_indir_hata_turleri():
    assert duyurular.indir(lambda *a, **k: Yanit(zarf(HAM[:1])))[0]["HATKODU"] == "10B"
    for yanit, parca in ((Yanit("<html>403</html>", 403), "HTTPError"), (Yanit("x"), "ParseError"), (Yanit(zarf([]).replace("[]", "")), "sonuç boş"),
                         (Yanit(zarf({"a": 1})), "liste değil")):
        with pytest.raises(duyurular.DuyuruHatasi, match=parca):
            duyurular.indir(lambda *a, **k: yanit)

    def baglanti(*a, **k):
        raise requests.ConnectionError("tünel")

    with pytest.raises(duyurular.DuyuruHatasi, match="ConnectionError"):
        duyurular.indir(baglanti)


def test_etap_icin_eslesen_sefer_iptali_once_gelir_digerleri_sinirli():
    duyurular._yenile(lambda *a, **k: Yanit(zarf(HAM)))
    assert duyurular.durum()["durum"] == "ok" and duyurular.durum()["duyuru"] == len(HAM)
    # 11H: TEPEÜSTÜ'nden 20:10 kalkan sefer -> eşleşir (durak adı önek ve büyük/küçük/Türkçe karakter duyarsız)
    e = duyurular.etap_icin("11H", "Tepeüstü Mah.", 20 * 3600 + 10 * 60)
    assert len(e) == 1 and e[0]["trip_match"] is True
    e = duyurular.etap_icin("11H", "TEPEUSTU", 20 * 3600 + 11 * 60)                # 1 dk sapma tolerans içinde
    assert e[0]["trip_match"] is True
    e = duyurular.etap_icin("11H", "TEPEÜSTÜ", 20 * 3600 + 12 * 60)                # 2 dk fark: eşleşmez, yine de bilgi olarak listelenir
    assert len(e) == 1 and e[0]["trip_match"] is False
    assert duyurular.etap_icin("11H", "BAŞKA DURAK", 20 * 3600 + 10 * 60) == []    # başka uçtan kalkan sefer: iptal listelenmez
    # güzergah duyurusu her etapta; sefer iptalleri sınırlı
    assert [x["kind"] for x in duyurular.etap_icin("10B", "X", 0)] == ["line"]
    assert duyurular.etap_icin("34", "X", 0) == [] and duyurular.hat_duyurulari(None) == []
    duyurular._durum["veri"]["ZZ"] = [dict(kind="trip", message=str(i), recorded_at=None, stop="X", time=f"{20 + i // 6}:{i % 6 * 10:02d}") for i in range(9)]
    duyurular._durum["veri"]["ZZ"].append(dict(kind="trip", message="durak yok", recorded_at=None, stop=None, time="20:00"))      # ayrıştırılamayan: gösterilmez
    duyurular._durum["veri"]["ZZ"].append(dict(kind="trip", message="ters uç", recorded_at=None, stop="Y", time="22:00"))          # başka uç: gösterilmez
    z = duyurular.etap_icin("zz", "X", 22 * 3600)
    assert len(z) == duyurular.EN_COK_SEFER_DUYURUSU and all(x["stop"] == "X" for x in z)
    assert z[0]["time"] == "22:00" or abs(duyurular._saat_sn(z[0]["time"]) - 22 * 3600) <= abs(duyurular._saat_sn(z[-1]["time"]) - 22 * 3600)   # saate en yakın önce


def test_baglanti_hatasinda_yeniden_deneme_araligi_uzar(monkeypatch):
    cagri = []

    def kopuk(*a, **k):
        cagri.append(1)
        raise requests.ConnectTimeout("bağlantı zaman aşımı")

    duyurular.yenile_gerekirse(kopuk, arka_plan=False)
    assert len(cagri) == 1 and duyurular._durum["bekle"] == duyurular.BAGLANTI_HATA_SN
    t0 = duyurular.time.monotonic()
    monkeypatch.setattr(duyurular.time, "monotonic", lambda: t0 + duyurular.HATA_SN + 5)          # 1 dk sonra: bağlantı hatasında hâlâ beklenir
    duyurular.yenile_gerekirse(kopuk, arka_plan=False)
    assert len(cagri) == 1
    monkeypatch.setattr(duyurular.time, "monotonic", lambda: t0 + duyurular.BAGLANTI_HATA_SN + 5)
    duyurular.yenile_gerekirse(kopuk, arka_plan=False)
    assert len(cagri) == 2
    duyurular.sifirla()

    def yavas(*a, **k):
        raise requests.ReadTimeout("okuma zaman aşımı")                  # servise ulaşıldı: kısa aralık

    duyurular.yenile_gerekirse(yavas, arka_plan=False)
    assert duyurular._durum["bekle"] == duyurular.HATA_SN


def test_yenileme_basari_hata_araligi_ve_bayat_veri(monkeypatch):
    cagri = []

    def post(*a, **k):
        cagri.append(1)
        return Yanit(zarf(HAM[:1]))

    duyurular.yenile_gerekirse(post, arka_plan=False)
    duyurular.yenile_gerekirse(post, arka_plan=False)                              # 5 dk dolmadan yeniden çağrılmaz
    assert len(cagri) == 1 and duyurular.hat_duyurulari("10B")
    # servis düşünce eldeki veri kullanılmaya devam eder; hata 1 dk sonra yeniden denenir
    t = [1000.0]
    monkeypatch.setattr(duyurular.time, "monotonic", lambda: t[0])
    duyurular._durum.update(an=1000.0, deneme=1000.0)
    t[0] = 1000.0 + duyurular.BASARI_SN + 1

    def dus(*a, **k):
        raise requests.ConnectionError("x")

    duyurular.yenile_gerekirse(dus, arka_plan=False)
    assert duyurular.durum()["durum"] == "erisilemiyor" and duyurular._durum["veri"]["10B"]            # bayat veri duruyor
    assert duyurular.hat_duyurulari("10B")                                                             # 1 saatten az: hâlâ gösterilir
    t[0] += duyurular.BAYAT_SN + 1
    assert duyurular.hat_duyurulari("10B") == []                                                       # 1 saatten eski veri hiç kullanılmaz


def test_plan_yanitinda_alerts_yalniz_ibb_hatlarinda_ve_sefer_eslesmesiyle(client, ag, monkeypatch):  # noqa: F811
    from tests.test_routing import yer
    ag.durak("TEPEUSTU", 0, 0)
    ag.durak("B", 3000, 0)
    ag.sefer("11H", "bus", [("TEPEUSTU", "20:10"), ("B", "20:25")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a1")     # iptal edilen sefer
    ag.sefer("11H", "bus", [("TEPEUSTU", "20:30"), ("B", "20:45")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a2")     # sağlam sefer
    ag.sefer("M1", "metro", [("TEPEUSTU", "20:10"), ("B", "20:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="m1")    # metro: duyuru uygulanmaz
    ham = [HAM[1], {"HATKODU": "11H", "TIP": "Günlük", "GUNCELLEME_SAATI": "Kayit Saati: 09:00", "MESAJ": "Güzergah değişikliği"}]
    duyurular._yenile(lambda *a, **k: Yanit(zarf(ham)))
    monkeypatch.setattr(duyurular, "yenile_gerekirse", lambda *a, **k: None)
    servis.graf_ayarla(ag.graf())
    try:
        o, d = yer(0, 0), yer(3000, 0)

        def bacaklar(saat, modlar):
            c = client.post("/api/plan", json={"origin": {"lat": o[0], "lng": o[1]}, "dest": {"lat": d[0], "lng": d[1]},
                                               "depart_at": f"2026-11-23T{saat}:00+03:00", "modes": modlar})
            assert c.status_code == 200, c.text
            return [e for y in c.json()["itineraries"] for e in y["legs"] if e["type"] == "transit"]

        b = bacaklar("20:00", ["bus"])
        iptal = next(x for x in b if x["trip_id"].endswith("a1"))
        assert [a["kind"] for a in iptal["alerts"]] == ["trip", "line"] and iptal["alerts"][0]["trip_match"] is True
        assert iptal["alerts"][0]["time"] == "20:10" and iptal["alerts"][0]["stop"] == "TEPEÜSTÜ"
        saglam = next((x for x in bacaklar("20:20", ["bus"]) if x["trip_id"].endswith("a2")), None)
        assert saglam is not None and not any(a["trip_match"] for a in saglam["alerts"])               # sağlam sefer: iptal eşleşmez; bilgi olarak listelenir
        assert [a["kind"] for a in saglam["alerts"]] == ["line", "trip"]
        metro = bacaklar("20:00", ["metro"])
        assert metro and all("alerts" not in x for x in metro)                                         # metro: alan yok
    finally:
        servis.graf_ayarla(None)


def test_health_duyuru_bileseni(client):
    d = client.get("/health").json()["bilesenler"]["iett_duyurular"]
    assert d["durum"] in ("bilinmiyor", "ok", "erisilemiyor")

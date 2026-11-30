"""Altın-sonuç testleri (#15): bilinen yolculukların sonucu algoritma/veri değişikliğinde sessizce bozulmasın.

`farklar` mantığı CI'da sentetik veriyle sınanır. Gerçek veri testi (`gercek_veri`) yalnızca yerelde, gtfs_data/graf.pkl ve
tests/altin/ornek.json varsa koşar (kayıt: python scripts/altin_kaydet.py); aksi hâlde atlanır."""
import json
import os
import sys

import pytest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, "scripts"))
import altin_kaydet  # noqa: E402
from tests.test_routing import HAFTA_ICI, ag  # noqa: E402,F401


def s(sure_dk, hatlar, aktarma=0):
    return {"hatlar": hatlar, "sure": sure_dk * 60, "aktarma": aktarma}


def test_farklar_uyumlu_sonuc():
    kayit = [s(40, ["M2"]), s(55, ["500T", "M2"], 1)]
    assert altin_kaydet.farklar(kayit, [s(42, ["M2"]), s(60, ["34"], 0)]) == []          # +%5, hat dizisi aynı


def test_farklar_sure_sapmasi():
    sorun = altin_kaydet.farklar([s(40, ["M2"])], [s(50, ["M2"])])                       # +%25
    assert len(sorun) == 1 and "40 dk -> 50 dk" in sorun[0]
    assert altin_kaydet.farklar([s(40, ["M2"])], [s(46, ["M2"])]) == []                  # +%15 sınırda geçer
    assert len(altin_kaydet.farklar([s(40, ["M2"])], [s(30, ["M2"])])) == 1              # -%25 de sapma


def test_farklar_hat_dizisi_kaybolursa():
    sorun = altin_kaydet.farklar([s(40, ["M2"])], [s(40, ["34"]), s(41, ["500T"])])
    assert len(sorun) == 1 and "M2" in sorun[0]
    assert altin_kaydet.farklar([s(40, ["M2"])], [s(40, ["A"]), s(41, ["B"]), s(42, ["C"]), s(43, ["M2"])]) == []   # ilk 5 içinde (4.) yeterli
    # ilk 5 dışındaysa da kayıp sayılır
    uzun = [s(40, [f"H{i}"]) for i in range(5)] + [s(41, ["M2"])]
    assert len(altin_kaydet.farklar([s(40, ["M2"])], uzun)) == 1                         # süre uyumlu, yalnızca hat dizisi kayıp


def test_farklar_rota_kaybi_ve_bos_kayit():
    assert altin_kaydet.farklar([s(40, ["M2"])], []) == ["rota bulunamıyor (kayıtta vardı)"]
    assert altin_kaydet.farklar([], []) == [] and altin_kaydet.farklar([], [s(40, ["M2"])]) == []


def test_ozet_ve_planla_tum_sentetik_grafta(ag):  # noqa: F811
    from tests.test_guzergah import nokta
    ag.durak("A", 30, 1000)
    ag.durak("B", 30, 4000)
    ag.sefer("M2", "metro", [("A", "08:40"), ("B", "08:50")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a1")
    tanim = {"gun": 0, "saat": "08:30", "ciftler": [{"ad": "A-B", "bas": list(nokta(30, 900)), "bit": list(nokta(30, 4100))},
                                                      {"ad": "uzak", "bas": [40.5, 28.0], "bit": [40.6, 28.1]}]}
    sonuc = altin_kaydet.planla_tum(ag.graf(), tanim)
    assert sonuc["A-B"][0]["hatlar"] == ["M2"] and sonuc["A-B"][0]["sure"] > 0 and sonuc["uzak"] == []


def test_ciftler_dosyasi_gecerli():
    t = json.load(open(altin_kaydet.CIFTLER, encoding="utf-8"))
    assert len(t["ciftler"]) >= 10 and len({c["ad"] for c in t["ciftler"]}) == len(t["ciftler"])
    for c in t["ciftler"]:
        for la, lo in (c["bas"], c["bit"]):
            assert 40.7 < la < 41.5 and 28.3 < lo < 29.9, c["ad"]


@pytest.mark.gercek_veri
def test_gercek_veride_sonuclar_kayitla_uyumlu():
    """Yerelde: gtfs_data/graf.pkl ve tests/altin/ornek.json varsa bilinen çiftleri yeniden planlayıp kayıtla karşılaştırır."""
    from app.routing import graph
    if not (os.path.exists(altin_kaydet.GRAF) and os.path.exists(altin_kaydet.ORNEK)):
        pytest.skip("gerçek veri/kayıt yok (python scripts/altin_kaydet.py)")
    g = graph.oku(altin_kaydet.GRAF)
    if g is None:
        pytest.skip("graf okunamadı")
    kayit = json.load(open(altin_kaydet.ORNEK, encoding="utf-8"))["sonuclar"]
    tanim = json.load(open(altin_kaydet.CIFTLER, encoding="utf-8"))
    adlar = {c["ad"] for c in tanim["ciftler"]}
    assert set(kayit) == adlar, (f"kayıt güncel değil (çift adları uyuşmuyor); yeniden kaydedin: python scripts/altin_kaydet.py. "
                                 f"Yalnızca kayıtta: {sorted(set(kayit) - adlar)}; yalnızca çiftlerde: {sorted(adlar - set(kayit))}")
    yeni = altin_kaydet.planla_tum(g, tanim)
    sorunlar = {ad: f for ad in kayit if (f := altin_kaydet.farklar(kayit[ad], yeni.get(ad, [])))}
    assert not sorunlar, json.dumps(sorunlar, ensure_ascii=False, indent=1)


def test_varsayilan_hedef_veritabani_varsa_adres_yoksa_none(tmp_path):
    assert altin_kaydet.varsayilan_hedef(str(tmp_path / "yok.db")) is None
    var = tmp_path / "gtfs.db"
    var.write_bytes(b"")
    assert altin_kaydet.varsayilan_hedef(str(var)) == "sqlite:///gtfs_data/gtfs.db"


def test_hat_saatleri_supheli_hizi_isaretler(ag):  # noqa: F811
    """İki durak arası 10 km 3 dakikada (200 km/s) ise işaretlenir; makul hız (30 km/s) işaretlenmez."""
    from tests.test_guzergah import nokta
    sys.path.insert(0, os.path.join(KOK, "scripts"))
    import hat_saatleri
    ag.durak("A", 0, 0)
    ag.durak("B", 0, 10_000)
    ag.durak("C", 0, 11_000)
    ag.sefer("X1", "bus", [("A", "08:40"), ("B", "08:43"), ("C", "08:45")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a1")
    g = ag.graf()
    p = next(p for p in g.paternler if g.hat_kisa[p.hat] == "X1")
    s = hat_saatleri.sefer_sec(p, 8 * 3600 + 30 * 60)
    assert s is not None
    r = hat_saatleri.satirlar(g, p, s)
    assert [x["ad"] for x in r] == ["A", "B", "C"] and r[0]["km"] is None
    assert r[1]["km"] == pytest.approx(10.0, abs=0.2) and r[1]["supheli"] and 190 < r[1]["hiz_kmh"] < 210
    assert not r[2]["supheli"] and 25 < r[2]["hiz_kmh"] < 35                  # 1 km / 2 dk = 30 km/s
    assert r[2]["dk"] == 5.0
    assert hat_saatleri.sefer_sec(p, 23 * 3600) == s                          # sonrası yoksa ilk sefer
    assert hat_saatleri._saat("08:30") == 30600

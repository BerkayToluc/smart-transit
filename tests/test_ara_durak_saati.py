"""#115: İETT'de saati boş ara duraklar durak SIRASINA değil yol boyu MESAFEYE göre doldurulur (145T: 20 km'lik aralık 2,9 dk = 420 km/s sorunu)."""
from sqlalchemy import update

from app.gtfs.models import GtfsStopTime
from app.routing import graph
from tests.test_routing import ag, hm  # noqa: F401  (ag: fixture)


def tamamla(arr, mesafe=None):
    a, d = list(arr), list(arr)
    ok = graph._saatleri_tamamla(a, d, mesafe)
    return ok, a, d


def test_mesafe_verilmezse_eski_davranis_siraya_gore_esit_aralik():
    ok, a, d = tamamla([0, None, None, 300])
    assert ok and a == [0, 100, 200, 300] and d == a


def test_mesafe_orani_bilinen_saatler_degismez():
    # 0 -> 500 m -> 1000 m -> 21000 m: toplam 30 dk; ara duraklar mesafe oranında
    ok, a, _ = tamamla([0, None, None, 1800], [0, 500, 1000, 21000])
    assert ok and a[0] == 0 and a[3] == 1800                                    # bilinenler aynen
    assert a[1] == int(1800 * 500 / 21000) and a[2] == int(1800 * 1000 / 21000)
    assert a == sorted(a)


def test_ikiden_cok_bos_ve_birden_cok_bosluk_ayri_ayri_oranlanir():
    # 0, ?, 600 (bilinen), ?, ? , 1200 : her boşluk kendi bilinen uçları arasında
    ok, a, _ = tamamla([0, None, 600, None, None, 1200], [0, 100, 400, 500, 1000, 1400])
    assert ok and a[2] == 600 and a[5] == 1200
    assert a[1] == int(600 * 100 / 400)
    assert a[3] == 600 + int(600 * 100 / 1000) and a[4] == 600 + int(600 * 600 / 1000)


def test_bilinen_duraklar_arasi_mesafe_sifirsa_siraya_gore():
    ok, a, _ = tamamla([0, None, None, 300], [0, 0, 0, 0])
    assert ok and a == [0, 100, 200, 300]


def test_ilk_ya_da_son_saat_yoksa_basarisiz():
    assert tamamla([None, 10, 20], [0, 1, 2])[0] is False
    assert tamamla([0, 10, None], [0, 1, 2])[0] is False


def test_kumulatif_mesafe_ardisik_kus_ucusu_toplami(ag):
    from tests.test_routing import yer
    for ad, k in (("A", 0), ("B", 500), ("C", 1500)):
        ag.durak(ad, k, 0)
    g = ag.graf()
    kum = graph._kumulatif_mesafe(g, [g.durak_id.index("t:A"), g.durak_id.index("t:B"), g.durak_id.index("t:C")])
    assert kum[0] == 0 and abs(kum[1] - 500) < 5 and abs(kum[2] - 1500) < 15


def test_graf_kurulurken_ara_duraklar_mesafeye_gore_dolar(ag):
    """145T benzeri: uzun ekspres aralık + sık duraklar. Yalnızca ilk ve son durak saatli; ara duraklar mesafeyle orantılı olmalı."""
    konum = {"A": 0, "B": 400, "C": 800, "D": 20800, "E": 21200, "F": 21600}
    for ad, k in konum.items():
        ag.durak(ad, k, 0)
    saatler = [(d, "08:00") for d in konum]
    saatler[-1] = ("F", "08:30")
    tid = ag.sefer("X1", "bus", saatler, kimlik="e1")
    ag.o.execute(update(GtfsStopTime).where(GtfsStopTime.trip_id == tid, GtfsStopTime.stop_id.in_([f"t:{d}" for d in "BCDE"]))
                 .values(arrival_secs=None, departure_secs=None))
    g = ag.graf()
    p = g.paternler[0]
    t = {g.durak_id[d].split(":")[1]: p.varis[i][0] for i, d in enumerate(p.duraklar)}
    assert t["A"] == hm("08:00") and t["F"] == hm("08:30")
    sure = {a: (t[b] - t[a]) for a, b in zip("ABCDE", "BCDEF")}
    # 21,6 km / 30 dk: 20 km'lik C->D aralığı çoğu süreyi alır (sıraya göre doldurma 6 dk verirdi)
    assert sure["C"] > 25 * 60 and sure["A"] < 40 and sure["E"] < 40
    hizlar = [d_m / s for d_m, s in zip((400, 400, 20000, 400, 400), sure.values())]
    assert max(hizlar) / min(hizlar) < 1.05                                           # sabit hız: aralıklar mesafeyle orantılı


def test_surum_artirildi_eski_onbellek_gecersiz():
    assert graph.SURUM >= 2


def test_tara_supheli_hizli_araligi_olan_hatti_bulur(capsys):
    import types
    from array import array
    from scripts import hat_saatleri
    g = types.SimpleNamespace(durak_lat=[41.0, 41.0036, 41.18], durak_lon=[29.0] * 3, durak_ad=["A", "B", "C"], hat_kisa=["T1", "T2"])
    kotu = types.SimpleNamespace(hat=0, duraklar=[0, 1, 2], kalkis=[array("i", [0]), array("i", [10]), array("i", [200])],
                                 varis=[array("i", [0]), array("i", [10]), array("i", [190])])        # B->C 19,6 km, 3 dk
    iyi = types.SimpleNamespace(hat=1, duraklar=[0, 1, 2], kalkis=[array("i", [0]), array("i", [60]), array("i", [1500])],
                                varis=[array("i", [0]), array("i", [60]), array("i", [1440])])        # sabit hız
    g.paternler = [kotu, iyi]
    assert hat_saatleri.tara(g, 80.0, 5) == 0
    cikti = capsys.readouterr().out
    assert "2 örüntü tarandı" in cikti and "şüpheli aralığı olan hat sayısı: 1" in cikti and "T1" in cikti and "B -> C" in cikti
    assert "T2" not in cikti

"""Raylı hat çizgileri (#15): OSM yanıtından GeoJSON, yolların zincirlenmesi, hat adı eşleme, API'de `geometry: resmi`."""
import json
import os
import sys

import pytest

from app.routing import guzergah, servis
from tests.test_api_plan import PAZARTESI
from tests.test_guzergah import LAT0, nokta
from tests.test_routing import HAFTA_ICI, ag  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import rayli_cizgi  # noqa: E402


def yol(*noktalar):
    """Overpass `out geom` biçiminde bir way üyesi: (doğu m, kuzey m) noktaları."""
    return {"type": "way", "geometry": [{"lat": nokta(k, d)[0], "lon": nokta(k, d)[1]} for d, k in noktalar]}


def overpass():
    # M2: üç yol; ikincisi TERS yönde kayıtlı; viraj tepeleri (2000,800) ve (3000,800)
    m2 = {"type": "relation", "id": 11, "tags": {"route": "subway", "ref": "M2", "name": "M2: Yenikapı - Hacıosman"},
          "members": [yol((0, 0), (1000, 0), (2000, 800)), yol((4000, 0), (3000, 800), (2000, 800)), yol((4000, 0), (5000, 0))]}
    # Marmaray: ref yok, adından tanınır; ikinci yol 500 m ötede (kopukluk) -> ikinci çizgi
    marmaray = {"type": "relation", "id": 12, "tags": {"route": "train", "name": "Marmaray: Halkalı - Gebze"},
                "members": [yol((0, 5000), (2000, 5000)), yol((2500, 5000), (4000, 5000))]}
    yht = {"type": "relation", "id": 13, "tags": {"route": "train", "ref": "YHT-1", "name": "Ankara YHT"}, "members": [yol((0, 0), (9000, 0))]}
    sef = {"type": "relation", "id": 14, "tags": {"route": "tram", "ref": "T1"}, "members": [{"type": "node"}, {"type": "way"}]}   # geometrisiz üyeler atlanır
    return {"elements": [m2, marmaray, yht, sef, {"type": "node", "id": 1}]}


def test_hat_adi_eslemesi():
    assert rayli_cizgi.hat_adi({"ref": "M 2"}) == "M2"
    assert rayli_cizgi.hat_adi({"ref": "m1b"}) == "M1B"
    assert rayli_cizgi.hat_adi({"ref": "TF1"}) == "TF1"
    assert rayli_cizgi.hat_adi({"name": "Marmaray: Halkalı - Gebze"}) == "Marmaray"
    assert rayli_cizgi.hat_adi({"ref": "YHT-1", "name": "Ankara YHT"}) is None
    assert rayli_cizgi.hat_adi({"ref": "B1"}) is None and rayli_cizgi.hat_adi({}) is None


def test_zincirleme_ters_yolu_cevirir_ve_kopuklukta_boler():
    gj, rapor = rayli_cizgi.geojson_kur(overpass())
    m2 = [f for f in gj["features"] if f["properties"]["HAT_KODU"] == "M2"]
    assert len(m2) == 1                                                       # üç yol tek kesintisiz çizgi
    lo = [c[0] for c in m2[0]["geometry"]["coordinates"]]
    assert lo == sorted(lo)                                                   # ters yazılmış ikinci yol çevrildi: doğuya doğru sıralı
    assert len(m2[0]["geometry"]["coordinates"]) == 3 + 2 + 1                 # birleşim noktaları iki kez eklenmez: 3 + (3-1) + (2-1) = 6
    marm = [f for f in gj["features"] if f["properties"]["HAT_KODU"] == "Marmaray"]
    assert len(marm) == 2                                                     # 500 m kopukluk: iki çizgi
    assert rapor["hatlar"]["Marmaray"][0] == 2 and rapor["hatlar"]["M2"][1] == pytest.approx(5.6, abs=0.2)
    assert any("YHT-1" in a for a in rapor["atlanan"])                        # tanınmayan ilişki raporlanır
    assert "T1" not in rapor["hatlar"]                                        # geometrisiz ilişki çizgi üretmez


def test_cikti_otobus_dizinleyicisiyle_okunur_ve_virajı_izler(tmp_path):
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    guz = guzergah.indeks_kur(str(p))
    assert set(guz.hatlar) == {"M2", "Marmaray"}
    kes = guz.dilimle("M2", nokta(20, 1000), nokta(20, 4500))
    assert kes is not None and max((la - LAT0) * 111_195.0 for la, lo in kes) > 700        # düz çizgi değil, viraj izlenir


def test_main_dosya_yazar_ve_bos_yanitta_hata(tmp_path, capsys):
    girdi, cikti = tmp_path / "o.json", tmp_path / "c.geojson"
    girdi.write_text(json.dumps(overpass()))
    assert rayli_cizgi.main(["--girdi", str(girdi), "--cikti", str(cikti)]) == 0
    assert json.loads(cikti.read_text())["features"] and "M2" in capsys.readouterr().out
    girdi.write_text(json.dumps({"elements": []}))
    assert rayli_cizgi.main(["--girdi", str(girdi), "--cikti", str(cikti)]) == 1


def test_api_metro_bacagi_resmi_cizgi_kullanir(client, ag, tmp_path):  # noqa: F811
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    rayli = guzergah.indeks_kur(str(p))
    ag.durak("A", 30, 1000)
    ag.durak("B", 30, 4000)
    ag.sefer("M2", "metro", [("A", "08:10"), ("B", "08:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a1")
    servis.graf_ayarla(ag.graf())
    try:
        body = {"origin": {"lat": nokta(30, 900)[0], "lng": nokta(30, 900)[1]}, "dest": {"lat": nokta(30, 4100)[0], "lng": nokta(30, 4100)[1]},
                "depart_at": f"{PAZARTESI}T08:00:00+03:00"}

        def bacak():
            return [e for e in client.post("/api/plan", json=body).json()["itineraries"][0]["legs"] if e["type"] == "transit"][0]

        servis.rayli_ayarla(None)
        assert bacak()["geometry"] == "durak" and len(bacak()["polyline"]) == 2          # çizgi dosyası yokken eski davranış
        servis.rayli_ayarla(rayli)
        b = bacak()
        assert b["geometry"] == "resmi" and len(b["polyline"]) > 2
        assert max((la - LAT0) * 111_195.0 for la, lo in b["polyline"]) > 700
        assert client.get("/api/plan/durum").json()["rayli_hat"] == 2
    finally:
        servis.rayli_ayarla(None)
        servis.graf_ayarla(None)


@pytest.mark.parametrize("mod", ["bus", "ferry"])
def test_raylı_olmayan_bacak_raylı_cizgi_kullanmaz(client, ag, tmp_path, mod):  # noqa: F811
    """Aynı hat adı otobüs ya da vapurda da olsa raylı çizgi yalnızca raylı modlarda uygulanır (hat adı çakışması)."""
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    ag.durak("A", 30, 1000)
    ag.durak("B", 30, 4000)
    ag.sefer("M2", mod, [("A", "08:10"), ("B", "08:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a1")
    servis.graf_ayarla(ag.graf())
    servis.rayli_ayarla(guzergah.indeks_kur(str(p)))
    try:
        body = {"origin": {"lat": nokta(30, 900)[0], "lng": nokta(30, 900)[1]}, "dest": {"lat": nokta(30, 4100)[0], "lng": nokta(30, 4100)[1]},
                "depart_at": f"{PAZARTESI}T08:00:00+03:00"}
        b = [e for e in client.post("/api/plan", json=body).json()["itineraries"][0]["legs"] if e["type"] == "transit"][0]
        assert b["geometry"] == "durak"
    finally:
        servis.rayli_ayarla(None)
        servis.graf_ayarla(None)


def test_kapsam_araci_basari_ve_hat_adi_uyusmazligi(ag, tmp_path):  # noqa: F811
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
    import rayli_kapsam
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    rayli = guzergah.indeks_kur(str(p))
    ag.durak("A", 30, 500)
    ag.durak("B", 30, 1000)
    ag.durak("C", 30, 4500)
    ag.sefer("M2", "metro", [("A", "08:10"), ("B", "08:15"), ("C", "08:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="a1")
    ag.sefer("T9", "tram", [("A", "08:10"), ("C", "08:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="b1")       # çizgi dosyasında yok
    ag.sefer("34", "bus", [("A", "08:10"), ("C", "08:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="c1")       # otobüs sayılmaz
    s = rayli_kapsam.kapsam(ag.graf(), rayli)
    assert set(s) == {"M2", "T9"}
    assert s["M2"]["kesit"] == 3 and s["M2"]["basarili"] == 3 and not s["M2"]["cizgi_yok"]
    assert s["T9"]["cizgi_yok"] and s["T9"]["basarili"] == 0


def test_zincirleme_uye_sirasindan_bagimsiz():
    # ardışık yollar (0-1000, 1000-2000, 2000-3000, 3000-4000) KARIŞIK sırada ve bazıları ters
    ham = [[(0, 0), (1000, 0)], [(3000, 0), (4000, 0)], [(2000, 0), (1000, 0)], [(2000, 0), (3000, 0)]]
    yollar = [[nokta(k, d) for d, k in y] for y in ham]
    z = rayli_cizgi.zincirle(yollar)
    assert len(z) == 1 and len(z[0]) == 5
    doguda = [p[1] for p in z[0]]
    assert doguda == sorted(doguda) or doguda == sorted(doguda, reverse=True)           # tek yönde, geri dönüşsüz


def test_zincirleme_en_yakin_uc_once_ve_uzak_kol_ayri():
    # B'nin başı A'nın sonuna 2 m, C'nin başına 40 m: ortak düğüm (A-B) önce birleşir; C 40 m kopuklukla sonra bağlanır; D 500 m uzakta ayrı kalır
    a, b = [nokta(0, 0), nokta(0, 1000)], [nokta(0, 1002), nokta(0, 2000)]
    c, d = [nokta(0, 2040), nokta(0, 3000)], [nokta(0, 3500), nokta(0, 4000)]
    z = rayli_cizgi.zincirle([a, b, c, d])
    assert len(z) == 2 and sorted(len(x) for x in z) == [2, 6]


def test_peron_ve_durak_uyeleri_cizgiyi_bozmaz():
    rel = {"type": "relation", "id": 21, "tags": {"route": "subway", "ref": "M7"},
           "members": [dict(yol((0, 0), (1000, 0)), role=""), dict(yol((3000, 300), (3100, 300)), role="platform"),
                       dict(yol((1000, 0), (2000, 0)), role="forward"), dict(yol((2000, 40), (2000, 80)), role="stop_entry_only")]}
    gj, rapor = rayli_cizgi.geojson_kur({"elements": [rel]})
    assert len(gj["features"]) == 1 and len(gj["features"][0]["geometry"]["coordinates"]) == 3        # peron/durak yolları atlandı
    assert rapor["hatlar"]["M7"][1] == pytest.approx(2.0, abs=0.05)


def test_takma_adlar_m2a_m3a(tmp_path):
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    guz = guzergah.takma_adlar_ekle(guzergah.indeks_kur(str(p)))
    assert "M2A" in guz.hatlar and guz.hatlar["M2A"] is guz.hatlar["M2"] and "M3A" not in guz.hatlar        # M3 yoksa eklenmez
    assert guz.dilimle("M2A", nokta(20, 1000), nokta(20, 4500)) is not None


def test_servis_rayli_oku_takma_adlari_uygular_ve_dosya_yoksa_none(tmp_path, monkeypatch):
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    monkeypatch.setattr(servis, "RAYLI_YOLU", str(p))
    guz = servis._rayli_oku()
    assert guz is not None and "M2A" in guz.hatlar and "M2" in guz.hatlar
    assert any(p.kod.endswith("#ters") for p in guz.hatlar["M2"])               # ters yönlü kopyalar eklendi
    monkeypatch.setattr(servis, "RAYLI_YOLU", str(tmp_path / "yok.geojson"))
    assert servis._rayli_oku() is None
    (tmp_path / "bozuk.geojson").write_text("{bozuk")
    monkeypatch.setattr(servis, "RAYLI_YOLU", str(tmp_path / "bozuk.geojson"))
    assert servis._rayli_oku() is None                                          # bozuk dosya sunucuyu düşürmez


def test_sorgu_yalnizca_sehir_ici_rayli_ve_marmaray_ister():
    s = rayli_cizgi.sorgu()
    assert "subway|tram|light_rail|funicular" in s and "Marmaray" in s
    assert '"train"]' in s and "|train" not in s                  # tüm trenler değil, yalnızca adı Marmaray olanlar
    assert "out geom" in s


def test_indir_yansilari_sirayla_dener_ve_hepsi_duserse_hata(monkeypatch):
    cagrilar = []

    class Yanit:
        def __init__(self, veri): self.veri = veri
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps(self.veri).encode()

    def urlopen(istek, timeout):
        cagrilar.append((istek.full_url, timeout))
        if len(cagrilar) < 3:
            raise OSError("502")
        return Yanit({"elements": [{"type": "relation"}]})

    monkeypatch.setattr(rayli_cizgi.urllib.request, "urlopen", urlopen)
    ham = rayli_cizgi.indir(log=lambda m: None, adresler=("https://a", "https://b", "https://c"), zaman_asimi=7, bekle=lambda s: None)
    assert ham["elements"] and [c[0] for c in cagrilar] == ["https://a", "https://b", "https://c"] and {c[1] for c in cagrilar} == {7}

    def hep_dus(istek, timeout):
        raise OSError("timeout")

    monkeypatch.setattr(rayli_cizgi.urllib.request, "urlopen", hep_dus)
    bekleme = []
    with pytest.raises(RuntimeError, match="ulaşılamadı"):
        rayli_cizgi.indir(log=lambda m: None, adresler=("https://a",), bekle=bekleme.append)
    assert bekleme == [15, 30]                                    # 3 tur, aralarında artan bekleme


def test_rapor_parcali_iliskiyi_ve_en_yakin_uc_mesafesini_yazar():
    # Marmaray ilişkisi: 500 m kopukluk -> 2 parça; rapor kopukluğu yaklaşık 500 m olarak göstermeli
    _, rapor = rayli_cizgi.geojson_kur(overpass())
    satir = [p for p in rapor["parcali"] if p.startswith("Marmaray")]
    assert len(satir) == 1 and "2 parça" in satir[0]
    assert 450 <= int(satir[0].split("en yakın iki uç ")[1].split(" m")[0]) <= 550
    assert not any(p.startswith("M2") for p in rapor["parcali"])                 # tek parça olan hat raporda yok


def test_kapsam_basarisiz_kesit_nedenleri(ag, tmp_path):  # noqa: F811
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
    import rayli_kapsam
    gj, _ = rayli_cizgi.geojson_kur(overpass())
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    rayli = guzergah.indeks_kur(str(p))
    bas, orta, uzak = nokta(30, 500), nokta(30, 1000), nokta(900, 1000)               # uzak: çizgiden ~900 m
    assert rayli_kapsam.neden(rayli, "YOK", bas, orta) == "hat adı çizgi dosyasında yok"
    assert "durak çizgiden uzak" in rayli_kapsam.neden(rayli, "M2", bas, uzak) and "eşik 200 m" in rayli_kapsam.neden(rayli, "M2", bas, uzak)
    # Marmaray iki ayrı parça (kuzey 5000 m, doğu 0-2000 ve 2500-4000): biri her parçada
    a, b = nokta(5030, 500), nokta(5030, 3500)
    assert "ayrı parçalarda" in rayli_kapsam.neden(rayli, "Marmaray", a, b)
    assert "aynı parçada" in rayli_kapsam.neden(rayli, "M2", orta, bas)                  # ters yön: iniş binişten geride
    ag.durak("A", 30, 500)
    ag.durak("B", 30, 1000)
    ag.sefer("T9", "tram", [("A", "08:10"), ("B", "08:20")], hizmet="hi", gunler=HAFTA_ICI, kimlik="b1")
    s = rayli_kapsam.kapsam(ag.graf(), rayli)
    assert s["T9"]["basarisiz"] and s["T9"]["basarisiz"][0][2] == "hat adı çizgi dosyasında yok"


def test_cift_yon_ters_yonlu_yolculugu_da_cizer(tmp_path):
    # tek yönlü çizgi (batı -> doğu); ters yönde (doğu -> batı) kesit yalnızca ters kopyayla çıkar
    gj = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"HAT_KODU": "M4"},
          "geometry": {"type": "LineString", "coordinates": [[nokta(0, d)[1], nokta(0, d)[0]] for d in range(0, 5001, 500)]}}]}
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    guz = guzergah.indeks_kur(str(p))
    bas, bit = nokta(20, 4000), nokta(20, 1000)
    assert guz.dilimle("M4", bas, bit) is None and guz.dilimle("M4", bit, bas) is not None
    guzergah.cift_yon_ekle(guz)
    ters = guz.dilimle("M4", bas, bit)
    assert ters is not None and ters[0] == bas and ters[-1] == bit
    assert len(guz.hatlar["M4"]) == 2
    guzergah.cift_yon_ekle(guz)
    assert len(guz.hatlar["M4"]) == 2                                          # ikinci çağrıda kopya eklenmez


def test_ayni_hattin_farkli_iliskileri_ortak_dugumden_birlesir_karsi_yon_birlesmez():
    def rel(i, *noktalar):
        return {"type": "relation", "id": i, "tags": {"route": "subway", "ref": "M7"}, "members": [yol(*noktalar)]}

    a = rel(1, (0, 0), (1000, 0))                  # Yıldız - Mecidiyeköy
    b = rel(2, (1000, 0), (2000, 0))               # Mecidiyeköy - Mahmutbey (aynı düğümden devam)
    c = rel(3, (2000, 10), (1000, 10), (0, 10))    # karşı yön rayı, 10 m yanda
    gj, rapor = rayli_cizgi.geojson_kur({"elements": [a, b, c]})
    m7 = [f for f in gj["features"] if f["properties"]["HAT_KODU"] == "M7"]
    assert len(m7) == 2 and sorted(len(f["geometry"]["coordinates"]) for f in m7) == [3, 3]       # (a+b) tek çizgi; c ayrı
    assert rapor["hatlar"]["M7"][0] == 2


def test_rayli_hazirla_dolambac_siniri_gevsetir(tmp_path):
    # çizgi kuzeye 2500 m, doğuya 1000 m, güneye 2500 m: yol 6 km, kuş uçuşu iki durak arası 1 km (otobüs sınırı 3 x 1 + 1,5 = 4,5 km)
    yol_ = [(0, 0), (0, 2500), (1000, 2500), (1000, 0)]                   # (doğu, kuzey) m
    gj = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"HAT_KODU": "M11"},
          "geometry": {"type": "LineString", "coordinates": [[nokta(k, d)[1], nokta(k, d)[0]] for d, k in yol_]}}]}
    p = tmp_path / "r.geojson"
    p.write_text(json.dumps(gj))
    bas, bit = nokta(20, 0), nokta(20, 1000)
    otobus = guzergah.indeks_kur(str(p))
    assert otobus.dolambac == guzergah.DOLAMBAC_OTOBUS and otobus.dilimle("M11", bas, bit) is None
    rayli = guzergah.rayli_hazirla(guzergah.indeks_kur(str(p)))
    assert rayli.dolambac == guzergah.DOLAMBAC_RAYLI and rayli.dilimle("M11", bas, bit) is not None
    import pickle
    assert pickle.loads(pickle.dumps(rayli)).dolambac == guzergah.DOLAMBAC_RAYLI           # pickle gidiş dönüşte korunur

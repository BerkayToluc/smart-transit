"""data/t5.json ve data/m5_uzatma.json (#80): Vikipedi istasyon sırası, toplam süre, sıklık; üretim betiğiyle tutarlılık; yükleme."""
import json
import os

from app.gtfs import manual
from scripts import rayli_olustur

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T5 = os.path.join(KOK, "data", "t5.json")
M5X = os.path.join(KOK, "data", "m5_uzatma.json")
M4X = os.path.join(KOK, "data", "m4_uzatma.json")


def test_t5_istasyon_sirasi_sure_ve_siklik():
    t = manual.tanim_oku(T5)
    ad = [s["ad"] for s in t["istasyonlar"]]
    assert len(ad) == 14 and ad[0] == "Eminönü" and ad[2] == "Cibali" and ad[-1] == "Alibeyköy Cep Otogarı"
    assert t["istasyonlar"][-1]["ofset_sn"] == 32 * 60                          # Vikipedi: yolculuk süresi 32 dk
    assert {a["aralik_dk"] for k in t["kaliplar"] for s in k["seferler"] for a in s["araliklar"]} == {10}
    assert t["hatlar"][0]["kisa_ad"] == "T5"


def test_m5_uzatma_sirasi_ve_baglanti_istasyonu():
    t = manual.tanim_oku(M5X)
    ad = [s["ad"] for s in t["istasyonlar"]]
    assert ad[0] == "Çekmeköy" and ad[-1] == "Sultanbeyli" and len(ad) == 9      # Çekmeköy bağlantı durağı + 8 yeni istasyon
    assert "Sancaktepe Şehir Hastanesi" in ad and "Samandıra Merkez" in ad
    assert t["hatlar"][0]["kisa_ad"] == "M5"
    assert 10 * 60 <= t["istasyonlar"][-1]["ofset_sn"] <= 20 * 60                # ~12 km, hat ortalaması 50 dk / 36,3 km


def test_m4_uzantisi_sabiha_gokcene_kadar():
    t = manual.tanim_oku(M4X)
    ad = [s["ad"] for s in t["istasyonlar"]]
    assert ad == ["Tavşantepe", "Fevzi Çakmak-Hastane", "Yayalar-Şeyhli", "Kurtköy", "Sabiha Gökçen Havalimanı"]     # Vikipedi: 4 yeni istasyon + bağlantı durağı
    assert t["hatlar"][0]["kisa_ad"] == "M4"
    assert 8 * 60 <= t["istasyonlar"][-1]["ofset_sn"] <= 14 * 60                       # 7,4 km, hat ortalaması 52 dk / 33,5 km
    assert {a["aralik_dk"] for k in t["kaliplar"] for s in k["seferler"] for a in s["araliklar"]} == {10}


def test_dosyalar_uretim_betigiyle_ayni():
    for ad, t in rayli_olustur.uret().items():
        with open(os.path.join(KOK, "data", ad), encoding="utf-8") as f:
            assert json.load(f) == t, f"{ad}: betiği yeniden çalıştırın (python scripts/rayli_olustur.py)"


def test_koordinatlar_gecerli_ve_komsu_aralik_makul():
    for yol, ust in ((T5, 2.2), (M5X, 3.5), (M4X, 3.0)):
        ist = manual.tanim_oku(yol)["istasyonlar"]
        for a, b in zip(ist, ist[1:]):
            km = rayli_olustur._km((0, 0, a["enlem"], a["boylam"]), (0, 0, b["enlem"], b["boylam"]))
            assert 0.3 < km < ust, f"{a['ad']} -> {b['ad']}: {km:.2f} km"


def test_dogrulanmadi_notu_var_ve_gtfs_uretimi(tmp_path):
    for yol, hat in ((T5, "t5"), (M5X, "m5x"), (M4X, "m4x")):
        t = manual.tanim_oku(yol)
        assert "dogrulanmadi" in t["besleme"]["kaynak"]                          # ilk/son sefer saatleri doğrulanana kadar uyarı kalır
        sayim = manual.gtfs_uret(t, str(tmp_path / hat))
        assert sayim["routes"] == 1 and sayim["stops"] == len(t["istasyonlar"]) and sayim["frequencies"] >= 2


def test_besleme_kayitlari_ve_modlar():
    from app.gtfs import build
    from app.gtfs.modes import classify_mode
    assert build.BESLEMELER["t5"].manuel.endswith("t5.json") and build.BESLEMELER["m5x"].manuel.endswith("m5_uzatma.json")
    assert build.BESLEMELER["m4x"].manuel.endswith("m4_uzatma.json")
    assert classify_mode(2, short_name="M4", rules=build.BESLEMELER["m4x"].config.mode_rules) == "metro"
    assert classify_mode(2, short_name="T5", rules=build.BESLEMELER["t5"].config.mode_rules) == "tram"   # route_type 2 (raylı) olsa da kısa ada göre
    assert classify_mode(2, short_name="M5", rules=build.BESLEMELER["m5x"].config.mode_rules) == "metro"

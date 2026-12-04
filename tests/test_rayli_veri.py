"""data/t5.json, m5_uzatma.json, m4_uzatma.json (#80, #92): Vikipedi istasyon sırası, toplam süre; Metro İstanbul tarifesi (sefer sayısı, ilk/son,
kaydırmalar); üretim betiğiyle tutarlılık; yükleme."""
import json
import os

from app.gtfs import manual
from scripts import rayli_olustur

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARIFE = os.path.join(KOK, "data", "metro_tarifeleri.json")
T5 = os.path.join(KOK, "data", "t5.json")
M5X = os.path.join(KOK, "data", "m5_uzatma.json")
M4X = os.path.join(KOK, "data", "m4_uzatma.json")


def test_t5_istasyon_sirasi_sure_ve_siklik():
    t = manual.tanim_oku(T5)
    ad = [s["ad"] for s in t["istasyonlar"]]
    assert len(ad) == 14 and ad[0] == "Eminönü" and ad[2] == "Cibali" and ad[-1] == "Alibeyköy Cep Otogarı"
    assert t["istasyonlar"][-1]["ofset_sn"] == 32 * 60                          # Vikipedi: yolculuk süresi 32 dk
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


def _saatler(t, kalip_son, hizmet):
    """Bir kalıbın bir hizmetinin kalkış saatleri (sn): tek tek saatler ve aralık kurallarından üretilir (manual.gtfs_uret ile aynı mantık)."""
    k = next(x for x in t["kaliplar"] if x["id"].endswith(kalip_son))
    sf = next(x for x in k["seferler"] if x["hizmet"] == hizmet)
    sn = [manual.parse_time(s) for s in sf.get("saatler", [])]
    for a in sf.get("araliklar", []):
        for bas, bit, ar in manual.kalkis_pencereleri(manual.parse_time(a["ilk"]), manual.parse_time(a["son"]), a["aralik_dk"] * 60):
            sn.extend(range(bas, bit, ar))
    return sorted(sn)


def _hm(sn):
    return f"{sn // 3600:02d}:{sn % 3600 // 60:02d}"


def test_ham_tarife_sayilari_ilk_son_ve_artan_saatler():
    ham = json.load(open(TARIFE, encoding="utf-8"))
    beklenen = {("T5", "alibeykoy"): 107, ("T5", "eminonu"): 107, ("M5", "sultanbeyli"): 172, ("M5", "uskudar"): 168, ("M4", "sabiha"): 193}
    for (hat, yon), sayi in beklenen.items():
        hi = ham["hatlar"][hat]["yonler"][yon]["hafta_ici"]
        assert len(hi["saatler"]) == hi["sefer"] == sayi                       # sitedeki "N sefer" ile birebir
        assert hi["saatler"][0] == hi["ilk"] and hi["saatler"][-1] == hi["son"]
        assert hi["saatler"] == sorted(hi["saatler"]) and len(set(hi["saatler"])) == sayi


def test_t5_hafta_ici_tek_tek_saatler_cuma_gecesi_hafta_sonu_sayisi():
    t = manual.tanim_oku(T5)
    ali = _saatler(t, "alibeykoy_cep_otogari", "pzt_per")
    assert len(ali) == 107 and _hm(ali[0]) == "06:13" and _hm(ali[-1]) == "23:49"
    assert "07:57" in map(_hm, ali) and "08:44" in map(_hm, ali)                # düzensiz aralıklar tarifedeki gibi korunur
    assert (len(_saatler(t, "alibeykoy_cep_otogari", "cuma")), _hm(_saatler(t, "alibeykoy_cep_otogari", "cuma")[-1])) == (108, "24:13")   # + yalnız Cuma gecesi 00:13
    assert abs(len(_saatler(t, "alibeykoy_cep_otogari", "cumartesi")) - 98) <= 2 and abs(len(_saatler(t, "alibeykoy_cep_otogari", "pazar")) - 97) <= 2


def test_m5_ve_m4_uzatma_saatleri_kaydirilmis_tam_hat_tarifesinden():
    ham = json.load(open(TARIFE, encoding="utf-8"))["hatlar"]
    m5 = manual.tanim_oku(M5X)
    cs = _saatler(m5, "sultanbeyli", "pzt_per")                                 # Çekmeköy -> Sultanbeyli: Üsküdar kalkışı + 36 dk
    assert len(cs) == 172 and _hm(cs[0]) == "06:51" and _hm(cs[-1]) == "24:28"
    sc = _saatler(m5, "cekmekoy", "pzt_per")                                    # Sultanbeyli -> Çekmeköy: Sultanbeyli kalkışı olduğu gibi
    assert len(sc) == 168 and _hm(sc[0]) == "06:27" and _hm(sc[-1]) == "23:56"
    assert len(_saatler(m5, "sultanbeyli", "cuma")) == 172 + 11                  # + 11 Gece Metrosu seferi (yalnız Cuma gecesi)
    m4 = manual.tanim_oku(M4X)
    ts = _saatler(m4, "sabiha_gokcen_havalimani", "pzt_per")                    # Tavşantepe -> Sabiha: Kadıköy kalkışı + 38 dk
    assert len(ts) == 193 and _hm(ts[0]) == "06:38"
    sd = _saatler(m4, "tavsantepe", "pzt_per")                                  # Sabiha -> Tavşantepe: + 38 + 10 (uzatma) + 4 (dönüş) dk
    assert len(sd) == 193 and _hm(sd[0]) == "06:52"
    assert ham["M4"]["yonler"]["sabiha"]["hafta_ici"]["saatler"][0] == "06:00"


def test_yaklasik_notu_var_ve_gtfs_uretimi(tmp_path):
    for yol, hat in ((T5, "t5"), (M5X, "m5x"), (M4X, "m4x")):
        t = manual.tanim_oku(yol)
        assert "yaklasik" in t["besleme"]["kaynak"] and "metro_tarifeleri.json" in t["besleme"]["kaynak"]     # hafta sonu/kaydırma yaklaşıktır
        sayim = manual.gtfs_uret(t, str(tmp_path / hat))
        assert sayim["routes"] == 1 and sayim["stops"] == len(t["istasyonlar"])
        assert sayim["trips"] == 8 and sayim["frequencies"] > 300                 # 2 yön x 4 hizmet; hafta içi her sefer ayrı pencere


def test_besleme_kayitlari_ve_modlar():
    from app.gtfs import build
    from app.gtfs.modes import classify_mode
    assert build.BESLEMELER["t5"].manuel.endswith("t5.json") and build.BESLEMELER["m5x"].manuel.endswith("m5_uzatma.json")
    assert build.BESLEMELER["m4x"].manuel.endswith("m4_uzatma.json")
    assert classify_mode(2, short_name="M4", rules=build.BESLEMELER["m4x"].config.mode_rules) == "metro"
    assert classify_mode(2, short_name="T5", rules=build.BESLEMELER["t5"].config.mode_rules) == "tram"   # route_type 2 (raylı) olsa da kısa ada göre
    assert classify_mode(2, short_name="M5", rules=build.BESLEMELER["m5x"].config.mode_rules) == "metro"

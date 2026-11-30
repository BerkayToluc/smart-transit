"""T5 ve M5 uzatması için elle tanımlı besleme dosyalarını (data/t5.json, data/m5_uzatma.json) üretir (#80).

Neden elle: İBB çok modlu beslemesi (2018-2023) T5'i (Eminönü - Alibeyköy) ve M5'in Çekmeköy sonrasını (Sultanbeyli'ye kadar)
içermiyor. İstasyon sırası ve konumları Vikipedi'den (tr.wikipedia.org: "T5 (İstanbul Tramvayı)", "M5 (İstanbul Metrosu)" ve istasyon
sayfalarının koordinatları, 2026-11-29). Süreler hat toplam süresinden (T5: 32 dk / 10,1 km; M5: 50 dk / 36,3 km) istasyonlar arası mesafeyle
orantılı dağıtılır; sıklık Vikipedi'deki değerlerdir. İLK/SON SEFER SAATLERİ resmî tarifeden DOĞRULANMADI (metro.istanbul bulut
ortamından açılmıyor): varsayım 06:00-24:00, `data/*.json` içinde "dogrulanmadi" notuyla işaretlidir; yerelde resmî saatle düzeltilmeli.

Kullanım:  python scripts/rayli_olustur.py
"""
import json
import math
import os

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERI_TARIHI = "2026-11-29"
KAYNAK_TR = "https://tr.wikipedia.org/wiki/"

# (kimlik, ad, enlem, boylam): Vikipedi istasyon sayfası koordinatları (5 hane)
T5 = [
    ("eminonu", "Eminönü", 41.01833, 28.97000),
    ("kucukpazar", "Küçükpazar", 41.02139, 28.96306),
    ("cibali", "Cibali", 41.02417, 28.96028),
    ("fener", "Fener", 41.02861, 28.95444),
    ("balat", "Balat", 41.03417, 28.94806),
    ("ayvansaray", "Ayvansaray", 41.03972, 28.94389),
    ("feshane", "Feshane", 41.04556, 28.93806),
    ("eyupsultan_teleferik", "Eyüpsultan Teleferik", 41.05056, 28.93528),
    ("eyupsultan_devlet_hastanesi", "Eyüpsultan Devlet Hastanesi", 41.05667, 28.94111),
    ("silahtaraga_mahallesi", "Silahtarağa Mahallesi", 41.06472, 28.94306),
    ("universite", "Üniversite", 41.06972, 28.94278),
    ("alibeykoy_merkez", "Alibeyköy Merkez", 41.07361, 28.94583),
    ("alibeykoy_metro", "Alibeyköy Metro", 41.07833, 28.94944),
    ("alibeykoy_cep_otogari", "Alibeyköy Cep Otogarı", 41.08694, 28.94389),
]
# M5: Çekmeköy (mevcut hattın son durağı, aktarma noktası) ve işletmedeki uzatma (Sultanbeyli'ye kadar)
M5_UZATMA = [
    ("cekmekoy", "Çekmeköy", 41.01444, 29.18917),
    ("meclis", "Meclis", 41.00972, 29.19889),
    ("sarigazi", "Sarıgazi", 41.01000, 29.21250),
    ("sancaktepe_sehir_hastanesi", "Sancaktepe Şehir Hastanesi", 41.00139, 29.21722),
    ("sancaktepe", "Sancaktepe", 40.99222, 29.22889),
    ("samandira_merkez", "Samandıra Merkez", 40.98361, 29.23139),
    ("veysel_karani", "Veysel Karani", 40.96917, 29.23972),
    ("hasanpasa", "Hasanpaşa", 40.96861, 29.25472),
    ("sultanbeyli", "Sultanbeyli", 40.96611, 29.27250),
]
# M4: İBB beslemesindeki M4 Tavşantepe'de bitiyor; Tavşantepe - Sabiha Gökçen Havalimanı uzantısı (2 Ekim 2022) yok. Tavşantepe bağlantı durağı.
M4_UZATMA = [
    ("tavsantepe", "Tavşantepe", 40.88222, 29.24889),
    ("fevzi_cakmak_hastane", "Fevzi Çakmak-Hastane", 40.88889, 29.26250),
    ("yayalar_seyhli", "Yayalar-Şeyhli", 40.90389, 29.27556),
    ("kurtkoy", "Kurtköy", 40.91000, 29.29667),
    ("sabiha_gokcen_havalimani", "Sabiha Gökçen Havalimanı", 40.90639, 29.31139),
]


def _km(a, b):
    r = 6371.0088
    p1, p2 = math.radians(a[2]), math.radians(b[2])
    dp, dl = p2 - p1, math.radians(b[3] - a[3])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def ofsetler(ist, saniye_km=None, toplam_sn=None, en_az_sn=60):
    """İstasyonlar arası mesafeyle orantılı ofset (sn). `toplam_sn` verilirse toplam süre tam o olur; yoksa `saniye_km` ile ölçeklenir."""
    ara = [_km(ist[i], ist[i + 1]) for i in range(len(ist) - 1)]
    olcek = toplam_sn / sum(ara) if toplam_sn else saniye_km
    o, t = [0], 0
    for km in ara:
        t += max(en_az_sn, round(km * olcek / 10) * 10)
        o.append(t)
    if toplam_sn:  # yuvarlama/en az süre sonrası toplamı tam hedefe getir (son aralığa)
        o[-1] += toplam_sn - o[-1]
    return o


def tanim(besleme, kurum, hat, ist, ofs, ilk, son, aralik_dk, uc_ad):
    a, b = ist[0], ist[-1]
    return {
        "besleme": besleme,
        "kurum": kurum,
        "istasyonlar": [{"id": i[0], "ad": i[1], "enlem": i[2], "boylam": i[3], "ofset_sn": o} for i, o in zip(ist, ofs)],
        "hizmetler": {"her_gun": {"gunler": [1, 1, 1, 1, 1, 1, 1], "aciklama": "Her gün"}},
        "hatlar": [hat],
        "kaliplar": [
            {"id": f"{a[0]}_{b[0]}", "hat": hat["id"], "yon": 0, "baslik": uc_ad[1], "nereden": a[0], "nereye": b[0],
             "seferler": [{"hizmet": "her_gun", "araliklar": [{"ilk": ilk, "son": son, "aralik_dk": aralik_dk}]}]},
            {"id": f"{b[0]}_{a[0]}", "hat": hat["id"], "yon": 1, "baslik": uc_ad[0], "nereden": b[0], "nereye": a[0],
             "seferler": [{"hizmet": "her_gun", "araliklar": [{"ilk": ilk, "son": son, "aralik_dk": aralik_dk}]}]},
        ],
    }


KURUM = {"id": "metro_istanbul", "ad": "Metro İstanbul", "url": "https://www.metro.istanbul"}
UYARI = ("İlk/son sefer saatleri (06:00-24:00) resmî tarifeden DOĞRULANMADI (dogrulanmadi); yerelde metro.istanbul ile "
         "karşılaştırılıp data dosyasında düzeltilmeli.")


def uret():
    t5 = tanim(
        {"id": "t5", "ad": "T5 Eminönü - Alibeyköy Cep Otogarı (Metro İstanbul, elle tanımlı)", "veri_tarihi": VERI_TARIHI,
         "kaynak": f"Vikipedi {KAYNAK_TR}T5_(İstanbul_Tramvayı) ve istasyon sayfaları: 14 istasyon, 10,1 km, yolculuk süresi 32 dk, sefer sıklığı 10 dk; "
                   f"süreler mesafeyle orantılı dağıtıldı. {UYARI}"},
        KURUM, {"id": "t5", "kisa_ad": "T5", "uzun_ad": "Eminönü - Alibeyköy Cep Otogarı"},
        T5, ofsetler(T5, toplam_sn=32 * 60, en_az_sn=60), "06:00", "23:50", 10, ("Eminönü", "Alibeyköy Cep Otogarı"))
    m5 = tanim(
        {"id": "m5x", "ad": "M5 Çekmeköy - Sultanbeyli uzatması (Metro İstanbul, elle tanımlı)", "veri_tarihi": VERI_TARIHI,
         "kaynak": f"Vikipedi {KAYNAK_TR}M5_(İstanbul_Metrosu): Çekmeköy - Samandıra Merkez 16.03.2024, Sancaktepe Şehir Hastanesi ve "
                   f"Samandıra Merkez - Sultanbeyli 22.05.2026; sıklık 6 dk (diğer saatler; pikte 4 dk 10 sn); süreler hat ortalamasından "
                   f"(36,3 km / 50 dk) mesafeyle ölçeklendi. Ana hat (Üsküdar - Çekmeköy) İBB beslemesinde; bu besleme Çekmeköy'de ona "
                   f"AKTARMAYLA bağlanır (kesintisiz sefer modellenmedi). {UYARI}"},
        KURUM, {"id": "m5x", "kisa_ad": "M5", "uzun_ad": "Çekmeköy - Sultanbeyli (uzatma)"},
        M5_UZATMA, ofsetler(M5_UZATMA, saniye_km=50 * 60 / 36.3, en_az_sn=90), "06:00", "23:45", 6, ("Çekmeköy", "Sultanbeyli"))
    m4 = tanim(
        {"id": "m4x", "ad": "M4 Tavşantepe - Sabiha Gökçen Havalimanı uzantısı (Metro İstanbul, elle tanımlı)", "veri_tarihi": VERI_TARIHI,
         "kaynak": f"Vikipedi {KAYNAK_TR}M4_(İstanbul_Metrosu): Tavşantepe - Sabiha Gökçen Hvl. 2 Ekim 2022, 4 istasyon, 7,4 km; sıklık pikte 5, "
                   f"diğer saatlerde 10 dk (10 dk alındı); süreler hat ortalamasından (33,5 km / 52 dk) mesafeyle ölçeklendi. Ana hat (Kadıköy - Tavşantepe) "
                   f"İBB beslemesinde; bu besleme Tavşantepe'de ona AKTARMAYLA bağlanır (kesintisiz sefer modellenmedi). {UYARI}"},
        KURUM, {"id": "m4x", "kisa_ad": "M4", "uzun_ad": "Tavşantepe - Sabiha Gökçen Havalimanı (uzantı)"},
        M4_UZATMA, ofsetler(M4_UZATMA, saniye_km=52 * 60 / 33.5, en_az_sn=90), "06:00", "23:45", 10, ("Tavşantepe", "Sabiha Gökçen Havalimanı"))
    return {"t5.json": t5, "m5_uzatma.json": m5, "m4_uzatma.json": m4}


if __name__ == "__main__":
    for ad, t in uret().items():
        yol = os.path.join(KOK, "data", ad)
        with open(yol, "w", encoding="utf-8", newline="\n") as f:
            json.dump(t, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(yol, len(t["istasyonlar"]), "istasyon; toplam", t["istasyonlar"][-1]["ofset_sn"] // 60, "dk")

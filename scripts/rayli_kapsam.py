"""Raylı hat çizgisi kapsamı (#15): her raylı örüntü için çizgi dosyası biniş→iniş kesiti verebiliyor mu?

`data/rayli_cizgiler.geojson` ile `gtfs_data/graf.pkl`'i karşılaştırır. Her raylı örüntüde ilk→son durak (en zor kesit) ile ilk→orta ve
orta→son kesitler denenir. Çizgi parçalıysa ya da hat adı uyuşmuyorsa o bacak haritada düz çizgiye düşer; bu araç nerede olduğunu gösterir.

Kullanım (proje kökünden):  python scripts/rayli_kapsam.py
"""
import os
import sys
from collections import defaultdict

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
RAYLI_MODLAR = ("metro", "tram", "rail", "funicular")


_KY = 111_000.0
_KX = 83_800.0


def _parca_uzaklik_m(parca, lat: float, lon: float) -> float:
    """Noktanın bir çizgi parçasına en kısa uzaklığı (m); aday eşiği (200 m) gözetilmeden, teşhis için."""
    la, lo = parca.lat, parca.lon
    en = 1e18
    for i in range(len(la) - 1):
        ax, ay = (lo[i] - lon) * _KX, (la[i] - lat) * _KY
        bx, by = (lo[i + 1] - lon) * _KX, (la[i + 1] - lat) * _KY
        dx, dy = bx - ax, by - ay
        u = dx * dx + dy * dy
        t = 0.0 if u < 1e-9 else max(0.0, min(1.0, -(ax * dx + ay * dy) / u))
        en = min(en, ((ax + dx * t) ** 2 + (ay + dy * t) ** 2) ** 0.5)
    return en


def neden(rayli, hat: str, bas: tuple, bit: tuple) -> str:
    """Kesit neden çizilemedi: durak çizgiden uzak mı, iki durak ayrı parçalarda mı, yoksa yön/uzunluk sorunu mu."""
    from app.routing import guzergah
    parcalar = rayli.hatlar.get(hat)
    if not parcalar:
        return "hat adı çizgi dosyasında yok"
    esik = guzergah.EN_COK_SAPMA_M
    d_b = [_parca_uzaklik_m(p, *bas) for p in parcalar]
    d_i = [_parca_uzaklik_m(p, *bit) for p in parcalar]
    if min(d_b) > esik or min(d_i) > esik:
        return f"durak çizgiden uzak: biniş {min(d_b):.0f} m, iniş {min(d_i):.0f} m (eşik {esik:.0f} m)"
    if not any(b <= esik and i <= esik for b, i in zip(d_b, d_i)):
        return f"iki durak ayrı parçalarda (çizgi kopuk): {len(parcalar)} parça"
    return (f"iki durak aynı parçada ama kesit reddedildi (iniş binişten geride, {guzergah.EN_AZ_ILERI_M:.0f} m'den kısa ya da düz mesafenin "
            f"{rayli.dolambac:g} katından uzun)")


def kapsam(g, rayli) -> dict:
    """{hat: {"mod", "ornek", "kesit", "basarili", "cizgi_yok", "basarisiz": [(biniş adı, iniş adı, neden)]}}
    (cizgi_yok: hat adı çizgi dosyasında hiç yok)."""
    sonuc = defaultdict(lambda: {"mod": "", "ornek": 0, "kesit": 0, "basarili": 0, "cizgi_yok": False, "basarisiz": []})
    for p in g.paternler:
        if p.mod not in RAYLI_MODLAR or len(p.duraklar) < 2:
            continue
        hat = g.hat_kisa[p.hat]
        s = sonuc[hat]
        s["mod"] = p.mod
        s["ornek"] += 1
        if hat not in rayli.hatlar:
            s["cizgi_yok"] = True
        d = p.duraklar
        orta = len(d) // 2
        for a, b in ((0, len(d) - 1), (0, orta), (orta, len(d) - 1)):
            if a == b:
                continue
            s["kesit"] += 1
            bas, bit = (g.durak_lat[d[a]], g.durak_lon[d[a]]), (g.durak_lat[d[b]], g.durak_lon[d[b]])
            kes = rayli.dilimle(hat, bas, bit)
            if kes:
                s["basarili"] += 1
            else:
                s["basarisiz"].append((g.durak_ad[d[a]], g.durak_ad[d[b]], neden(rayli, hat, bas, bit)))
    return dict(sonuc)


def main() -> int:
    from app.routing import graph, guzergah
    g = graph.oku(os.path.join(KOK, "gtfs_data", "graf.pkl"))
    if g is None:
        print("gtfs_data/graf.pkl okunamadı.")
        return 1
    rayli_yol = os.path.join(KOK, "data", "rayli_cizgiler.geojson")
    if not os.path.exists(rayli_yol):
        print("data/rayli_cizgiler.geojson yok: önce python scripts/rayli_cizgi.py")
        return 1
    rayli = guzergah.rayli_hazirla(guzergah.indeks_kur(rayli_yol))
    sonuc = kapsam(g, rayli)
    print(f"{'hat':10s} {'mod':9s} {'örüntü':>7s} {'kesit':>6s} {'çizgiyle':>9s}  not")
    for hat, s in sorted(sonuc.items()):
        oran = f"%{100 * s['basarili'] // max(s['kesit'], 1)}"
        durum = "ÇİZGİ DOSYASINDA HAT ADI YOK (ad uyuşmuyor)" if s["cizgi_yok"] else ("" if s["basarili"] == s["kesit"] else "kısmen: çizgi parçalı olabilir")
        print(f"{hat:10s} {s['mod']:9s} {s['ornek']:7d} {s['kesit']:6d} {oran:>9s}  {durum}")
    toplam, ok = sum(s["kesit"] for s in sonuc.values()), sum(s["basarili"] for s in sonuc.values())
    print(f"\nToplam: {ok}/{toplam} kesit çizgiyle çizilebiliyor (%{100 * ok // max(toplam, 1)})")
    print("\nBaşarısız kesitler ve nedenleri:")
    for hat, s in sorted(sonuc.items()):
        for bas, bit, n in s["basarisiz"]:
            print(f"  {hat}: {bas} -> {bit}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

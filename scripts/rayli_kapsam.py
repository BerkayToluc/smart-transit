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


def kapsam(g, rayli) -> dict:
    """{hat: {"mod", "ornek", "kesit", "basarili", "cizgi_yok"}} (cizgi_yok: hat adı çizgi dosyasında hiç yok)."""
    sonuc = defaultdict(lambda: {"mod": "", "ornek": 0, "kesit": 0, "basarili": 0, "cizgi_yok": False})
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
            kes = rayli.dilimle(hat, (g.durak_lat[d[a]], g.durak_lon[d[a]]), (g.durak_lat[d[b]], g.durak_lon[d[b]]))
            s["basarili"] += 1 if kes else 0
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
    rayli = guzergah.takma_adlar_ekle(guzergah.indeks_kur(rayli_yol))
    sonuc = kapsam(g, rayli)
    print(f"{'hat':10s} {'mod':9s} {'örüntü':>7s} {'kesit':>6s} {'çizgiyle':>9s}  not")
    for hat, s in sorted(sonuc.items()):
        oran = f"%{100 * s['basarili'] // max(s['kesit'], 1)}"
        durum = "ÇİZGİ DOSYASINDA HAT ADI YOK (ad uyuşmuyor)" if s["cizgi_yok"] else ("" if s["basarili"] == s["kesit"] else "kısmen: çizgi parçalı olabilir")
        print(f"{hat:10s} {s['mod']:9s} {s['ornek']:7d} {s['kesit']:6d} {oran:>9s}  {durum}")
    toplam, ok = sum(s["kesit"] for s in sonuc.values()), sum(s["basarili"] for s in sonuc.values())
    print(f"\nToplam: {ok}/{toplam} kesit çizgiyle çizilebiliyor (%{100 * ok // max(toplam, 1)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

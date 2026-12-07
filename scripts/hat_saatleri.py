"""Bir hattın bir seferinin durak durak süresini, durak aralarındaki mesafeyi ve hızı gösterir (zaman çizelgesi teşhisi).

İETT GTFS'inde bazı durakların saati boş olabilir; graf kurulurken boş saatler durak SIRASINA göre doğrusal doldurulur
(app/routing/graph.py `_saatleri_tamamla`). Durak aralıkları eşit değilse (seyrek ekspres bölüm + sık şehir içi duraklar) bu, bazı aralıklarda
imkânsız hızlar üretir. Bu araç, o tür aralıkları (varsayılan 80 km/s üstü) işaretler.

Kullanım (proje kökünden; gtfs_data/graf.pkl hazır olmalı):
    python scripts/hat_saatleri.py --hat 145T --saat 08:30
    python scripts/hat_saatleri.py --hat 145T 34BZ --saat 08:30 --esik 70
    python scripts/hat_saatleri.py --tara                    # tüm örüntüler: şüpheli aralık sayısı ve en kötü hatlar (düzeltme öncesi/sonrası karşılaştırma)
"""
import argparse
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
GRAF = os.path.join(KOK, "gtfs_data", "graf.pkl")


def _saat(s: str) -> int:
    sa, dk = (int(x) for x in s.split(":")[:2])
    return sa * 3600 + dk * 60


def sefer_sec(patern, saat_sn: int):
    """Örüntüde `saat_sn`den sonraki ilk seferin indeksi (yoksa ilk sefer; sefer yoksa None)."""
    n = len(patern.kalkis[0]) if patern.kalkis else 0
    adaylar = [(patern.kalkis[0][k], k) for k in range(n)]
    sonra = sorted(a for a in adaylar if a[0] >= saat_sn)
    return (sonra[0][1] if sonra else (min(adaylar)[1] if adaylar else None))


def satirlar(g, patern, sefer: int, esik_kmh: float = 80.0) -> list:
    """Her durak için {ad, saat_sn, dk, km, hiz_kmh, supheli}; km/hiz ilk durakta None."""
    from app.routing.graph import mesafe_m
    sonuc, onceki = [], None
    ilk = patern.kalkis[0][sefer]
    for sira, d in enumerate(patern.duraklar):
        t = patern.varis[sira][sefer] if sira else patern.kalkis[0][sefer]
        km = hiz = None
        supheli = False
        if onceki is not None:
            od, ot = onceki
            km = mesafe_m(g.durak_lat[od], g.durak_lon[od], g.durak_lat[d], g.durak_lon[d]) / 1000
            saat = (t - ot) / 3600
            hiz = (km / saat) if saat > 0 else None
            supheli = hiz is None and km > 0.3 or (hiz is not None and hiz > esik_kmh)
        sonuc.append({"ad": g.durak_ad[d], "saat_sn": t, "dk": round((t - ilk) / 60, 1), "km": km, "hiz_kmh": hiz, "supheli": supheli})
        onceki = (d, patern.kalkis[sira][sefer])
    return sonuc


def tara(g, esik_kmh: float, en_kotu: int) -> int:
    """Her örüntünün ilk seferinde `esik_kmh` üstü aralıkları sayar; özet ve en kötü hatları yazar."""
    n_patern = n_supheli_patern = n_aralik = n_toplam_aralik = 0
    hatlar = {}                      # hat kısa adı -> [şüpheli aralık sayısı, en yüksek hız, km, dk, nerede]
    for p in g.paternler:
        if not p.kalkis or not p.kalkis[0] or len(p.duraklar) < 2:
            continue
        n_patern += 1
        rows = satirlar(g, p, 0, esik_kmh)
        n_toplam_aralik += len(rows) - 1
        sup = [(i, r) for i, r in enumerate(rows) if r["supheli"]]
        if not sup:
            continue
        n_supheli_patern += 1
        n_aralik += len(sup)
        ad = g.hat_kisa[p.hat]
        i, r = max(sup, key=lambda x: (x[1]["hiz_kmh"] or 1e9))
        k = hatlar.setdefault(ad, [0, 0.0, 0.0, 0.0, ""])
        k[0] += len(sup)
        if (r["hiz_kmh"] or 1e9) > k[1]:
            dk = (r["saat_sn"] - rows[i - 1]["saat_sn"]) / 60
            k[1], k[2], k[3], k[4] = r["hiz_kmh"] or 1e9, r["km"] or 0.0, dk, f"{rows[i - 1]['ad']} -> {r['ad']}"
    print(f"{n_patern} örüntü tarandı ({n_toplam_aralik} durak aralığı, her örüntünün ilk seferi); eşik {esik_kmh:.0f} km/s")
    print(f"şüpheli aralığı olan örüntü: {n_supheli_patern} (%{100 * n_supheli_patern / max(n_patern, 1):.1f}); şüpheli aralık: {n_aralik} (%{100 * n_aralik / max(n_toplam_aralik, 1):.2f})")
    print(f"şüpheli aralığı olan hat sayısı: {len(hatlar)}")
    for ad, (n, hiz, km, dk, nerede) in sorted(hatlar.items(), key=lambda x: -x[1][1])[:en_kotu]:
        print(f"  {ad:8} {n:3} aralık, en kötü {hiz:7.0f} km/s ({km:5.2f} km, {dk:4.1f} dk): {nerede}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hat", nargs="+", help="hat kısa adları (örn. 145T 34BZ)")
    ap.add_argument("--tara", action="store_true", help="tüm örüntüleri tara (her örüntünün ilk seferi); şüpheli aralık özeti ve en kötü hatlar")
    ap.add_argument("--en-kotu", type=int, default=15, help="--tara: listelenecek en kötü hat sayısı")
    ap.add_argument("--saat", default="08:30", help="bu saatten sonraki ilk sefer (varsayılan 08:30)")
    ap.add_argument("--esik", type=float, default=80.0, help="bu hızın (km/s) üstündeki aralıklar işaretlenir")
    ap.add_argument("--graf", default=GRAF)
    a = ap.parse_args(argv)
    from app.routing import graph
    g = graph.oku(a.graf)
    if g is None:
        print(f"{a.graf} okunamadı.")
        return 1
    if a.tara:
        return tara(g, a.esik, a.en_kotu)
    if not a.hat:
        ap.error("--hat ya da --tara gerekli")
    for hat in a.hat:
        hatlar = [i for i, k in enumerate(g.hat_kisa) if k == hat]
        if not hatlar:
            print(f"{hat}: grafta yok")
            continue
        for p in g.paternler:
            if p.hat not in hatlar or not p.kalkis or not p.kalkis[0]:
                continue
            s = sefer_sec(p, _saat(a.saat))
            if s is None:
                continue
            rows = satirlar(g, p, s, a.esik)
            baslik = g.meta_baslik[p.meta[s]] if len(p.meta) > s else ""
            sup = [r for r in rows if r["supheli"]]
            print(f"\n== {hat} ({p.mod}) yön: {baslik} | {len(rows)} durak, toplam {rows[-1]['dk']:.0f} dk, ilk kalkış {rows[0]['saat_sn'] // 3600:02d}:{rows[0]['saat_sn'] % 3600 // 60:02d} | şüpheli aralık: {len(sup)}")
            for r in rows:
                km = f"{r['km']:5.2f} km" if r["km"] is not None else "        "
                hiz = f"{r['hiz_kmh']:5.0f} km/s" if r["hiz_kmh"] is not None else "          "
                print(f"  {r['dk']:6.1f} dk  {km}  {hiz}  {'<-- ŞÜPHELİ' if r['supheli'] else '          '}  {r['ad']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

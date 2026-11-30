"""Altın-sonuç kaydı (#15): bilinen çiftlerin bugünkü rota sonuçlarını tests/altin/ornek.json'a yazar.

Algoritma ya da veri değiştirdikten SONRA sonuçlar bilinçli olarak değiştiyse yeniden kaydedin. `tests/test_altin_rotalar.py` (yerelde,
gerçek veriyle) yeni sonucu kayıtla karşılaştırır: en hızlı seçeneğin süresi ±%15 içinde, kayıttaki en iyi hat dizisi hâlâ ilk 5 seçenekte.

Kullanım (proje kökünden):
    python scripts/altin_kaydet.py                                   # gtfs_data/gtfs.db varsa graf onunla GÜNCEL tutulur (eskiyse yeniden kurulur)
    python scripts/altin_kaydet.py --hedef sqlite:///gtfs_data/gtfs.db
Veritabanı yoksa yalnızca gtfs_data/graf.pkl okunur (eski olabilir: yeni besleme yükledikten sonra grafı yenilemeyi unutmayın).
"""
import argparse
import json
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
CIFTLER = os.path.join(KOK, "tests", "altin", "ciftler.json")
ORNEK = os.path.join(KOK, "tests", "altin", "ornek.json")
GRAF = os.path.join(KOK, "gtfs_data", "graf.pkl")
GTFS_DB = os.path.join(KOK, "gtfs_data", "gtfs.db")
TOLERANS = 0.15
EN_COK = 5


def ozet(g, secenekler) -> list:
    """Seçenekleri karşılaştırılabilir özete çevirir: hat dizisi (yalnızca araç etapları), süre (sn), aktarma."""
    return [{"hatlar": [g.hat_kisa[e.hat] for e in s.etaplar if e.tip == "arac"], "sure": s.sure, "aktarma": s.aktarma} for s in secenekler]


def farklar(kayit: list, simdi: list, tolerans: float = TOLERANS) -> list:
    """Kayıt ile yeni sonuç arasındaki uyumsuzluklar (boş liste: uyumlu)."""
    if not kayit:
        return []                                             # kayıtta rota yoktu (ör. veri eksikti): karşılaştırılacak bir şey yok
    if not simdi:
        return ["rota bulunamıyor (kayıtta vardı)"]
    sorunlar = []
    k0, s0 = kayit[0], simdi[0]
    if abs(s0["sure"] - k0["sure"]) > tolerans * k0["sure"]:
        sorunlar.append(f"en hızlı süre {k0['sure'] // 60} dk -> {s0['sure'] // 60} dk (±%{int(tolerans * 100)} dışında)")
    if k0["hatlar"] not in [s["hatlar"] for s in simdi[:EN_COK]]:
        sorunlar.append(f"kayıttaki en iyi hat dizisi {k0['hatlar']} artık ilk {EN_COK} seçenekte yok")
    return sorunlar


def planla_tum(g, tanim: dict) -> dict:
    from app.routing import plan
    sa, dk = (int(x) for x in tanim["saat"].split(":")[:2])
    sonuc = {}
    for c in tanim["ciftler"]:
        s = plan.planla(g, tuple(c["bas"]), tuple(c["bit"]), tanim["gun"], sa * 3600 + dk * 60, max_aktarma=3, max_yurume_m=800.0, en_cok=EN_COK)
        sonuc[c["ad"]] = ozet(g, s)
    return sonuc


def varsayilan_hedef(db_yolu: str = GTFS_DB):
    """Yerel GTFS veritabanı varsa adresi (proje kökünden göreli, diğer komutlarla aynı biçim), yoksa None."""
    return "sqlite:///gtfs_data/gtfs.db" if os.path.exists(db_yolu) else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hedef", help="GTFS veritabanı adresi (örn. sqlite:///gtfs_data/gtfs.db); yoksa gtfs_data/gtfs.db varsa o kullanılır")
    a = ap.parse_args(argv)
    hedef = a.hedef or varsayilan_hedef()
    if hedef:
        os.environ["DATABASE_URL"] = hedef                  # app.db içe aktarılmadan ÖNCE (build_gtfs.py ile aynı)
    from app.routing import graph
    if hedef:
        from app.db import SessionLocal
        with SessionLocal() as oturum:
            g = graph.yukle(oturum, GRAF, log=lambda m: print("  " + m))        # önbellek eskiyse yeniden kurulur
    else:
        g = graph.oku(GRAF)
        print("Uyarı: veritabanı yok; graf.pkl olduğu gibi okunuyor (eski olabilir).")
    if g is None:
        print(f"{GRAF} okunamadı; önce `python scripts/build_gtfs.py rota --nereden 40.99,29.02 --nereye 41.04,28.98 ...` ile grafı oluşturun.")
        return 1
    with open(CIFTLER, encoding="utf-8") as f:
        tanim = json.load(f)
    sonuc = planla_tum(g, tanim)
    with open(ORNEK, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"graf_parmak_izi": g.parmak_izi, "sonuclar": sonuc}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for ad, s in sonuc.items():
        print(f"{ad}: " + (f"{s[0]['sure'] // 60} dk, {s[0]['aktarma']} aktarma, {' > '.join(s[0]['hatlar'])}" if s else "ROTA YOK"))
    print(f"-> {ORNEK}  (kontrol edip commit'leyin)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

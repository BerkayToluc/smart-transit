"""Raylı hat çizgilerini (metro, tramvay, füniküler, Marmaray) OpenStreetMap'ten üretir: data/rayli_cizgiler.geojson (#15).

Neden: metro/tramvay/Marmaray bacakları haritada durak sırasındaki düz çizgilerle çiziliyordu (Marmaray'ın Boğaz tüneli düz görünür).
OSM'deki `route=subway|tram|light_rail|funicular|train` ilişkileri yolların (way) sıralı listesidir; yollar uç uca zincirlenip her hat
için kesintisiz çizgiler üretilir. Rota planlayıcı bacak için ilgili hattın çizgisini bulur ve biniş→iniş arasını keser
(app/routing/guzergah.py, otobüslerle aynı mantık).

Kullanım (İNTERNETLİ yerel makinede, proje kökünden):
    python scripts/rayli_cizgi.py                      # Overpass'ten indirir, data/rayli_cizgiler.geojson yazar
    python scripts/rayli_cizgi.py --girdi overpass.json   # daha önce kaydedilmiş Overpass yanıtından
    python scripts/rayli_cizgi.py --kaydet overpass.json  # ham yanıtı da sakla

HAT_KODU, rota planlayıcıdaki hat kısa adıyla (M2, T1, F1, Marmaray ...) aynı olmalıdır; eşleşemeyen OSM ilişkileri raporlanır.
OSM verisi ODbL lisanslıdır: © OpenStreetMap contributors (arayüzde atıf yazılır).
"""
import argparse
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from typing import Optional

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIKTI = os.path.join(KOK, "data", "rayli_cizgiler.geojson")
SINIR = (40.75, 28.3, 41.5, 29.9)                    # güney, batı, kuzey, doğu: İstanbul
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://lz4.overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
ZAMAN_ASIMI_SN = 90                                  # sunucu başına bekleme; takılırsa sıradaki yansıya geçilir
HAM_YOLU = os.path.join(KOK, "gtfs_data", "overpass_rayli.json")      # ham yanıt (git'te yok): `--girdi` ile tekrar indirmeden üretilir
UA = "SmartTransit/1.0 (open-source transit planner; one-off rail geometry build)"
YOL_TURLERI = "subway|tram|light_rail|funicular"
BOSLUK_M = 60.0                                      # uç noktaları bundan uzak yollar birleştirilmez (ayrı çizgi kalır)
ORTAK_NOKTA_M = 3.0                                  # önce ortak düğüm sayılan (3 m içi) uçlar, sonra BOSLUK_M içindeki kopukluklar birleşir
# Rota ilişkilerinde hat raylarının dışındaki üyeler (peron, durak, giriş/çıkış): çizgiyi bozar, atlanır
RAY_DISI_ROLLER = ("platform", "stop", "station", "entry", "exit", "stop_entry", "stop_exit", "alternate", "excursion")
HAT = re.compile(r"^(M\d{1,2}[AB]?|T\d|F\d|TF\d)$")
_KY = 111_195.0


def sorgu() -> str:
    s, w, n, e = SINIR
    # Şehir içi raylı türler + yalnızca adında Marmaray geçen trenler (YHT/bölgesel trenlerin geometrisi büyük ve kullanılmıyor)
    return (f'[out:json][timeout:120];(relation["route"~"^({YOL_TURLERI})$"]({s},{w},{n},{e});'
            f'relation["route"="train"]["name"~"Marmaray",i]({s},{w},{n},{e}););out geom;')


def hat_adi(etiket: dict) -> Optional[str]:
    """OSM etiketlerinden rota planlayıcıdaki hat kısa adı; tanınmıyorsa None (raporlanır)."""
    ref = re.sub(r"\s+", "", (etiket.get("ref") or "")).upper()
    if HAT.match(ref):
        return ref
    ad = ((etiket.get("name") or "") + " " + (etiket.get("ref") or "")).lower()
    if "marmaray" in ad:
        return "Marmaray"
    return None


def _m(a, b) -> float:
    return math.hypot((a[0] - b[0]) * _KY, (a[1] - b[1]) * _KY * math.cos(math.radians(a[0])))


def zincirle(yollar: list[list[tuple[float, float]]], bosluk_m: float = BOSLUK_M, ortak_m: float = ORTAK_NOKTA_M) -> list[list[tuple[float, float]]]:
    """Yolları (her biri [(enlem, boylam), ...]) uç noktalarına göre kesintisiz çizgilere birleştirir; üye SIRASINDAN bağımsızdır.

    OSM ilişkilerinde yollar her zaman hat boyunca sıralı değildir. Önce ortak düğüm sayılan (`ortak_m` içi) uçlar, sonra `bosluk_m`
    içindeki kopukluklar, her adımda en yakın uç çifti önce olmak üzere birleştirilir (gerekirse yol ters çevrilir). Birleşmeyenler
    ayrı çizgi kalır (kopukluk, ayrı kol). Bir yolun kendi iki ucu birbirine bağlanmaz."""
    parcalar = [list(y) for y in yollar if len(y) >= 2]
    for tol in (ortak_m, bosluk_m):
        while True:
            en = None
            for i in range(len(parcalar)):
                for j in range(i + 1, len(parcalar)):
                    for ui in (0, -1):
                        for uj in (0, -1):
                            d = _m(parcalar[i][ui], parcalar[j][uj])
                            if d <= tol and (en is None or d < en[0]):
                                en = (d, i, j, ui, uj)
            if en is None:
                break
            _, i, j, ui, uj = en
            a, b = parcalar[i], parcalar[j]
            if ui == 0:
                a = a[::-1]                    # a'nın SONU bağlanacak uç olsun
            if uj == -1:
                b = b[::-1]                    # b'nin BAŞI bağlanacak uç olsun
            parcalar[i] = a + (b[1:] if _m(a[-1], b[0]) < 1.0 else b)
            del parcalar[j]
    return parcalar


def geojson_kur(overpass: dict) -> tuple[dict, dict]:
    """Overpass yanıtından (GeoJSON, rapor). Rapor: {hat: [çizgi sayısı, km]} ve eşleşmeyen ilişkiler."""
    hat_parcalari: dict[str, list[list[tuple[float, float]]]] = {}
    rapor, atlanan, parcali = {}, [], []
    for el in overpass.get("elements", []):
        if el.get("type") != "relation":
            continue
        etiket = el.get("tags") or {}
        hat = hat_adi(etiket)
        if hat is None:
            atlanan.append(f"{etiket.get('ref') or etiket.get('name') or el.get('id')} ({etiket.get('route')})")
            continue
        yollar = [[(round(p["lat"], 5), round(p["lon"], 5)) for p in m["geometry"]]
                  for m in el.get("members", [])
                  if m.get("type") == "way" and m.get("geometry") and not (m.get("role") or "").startswith(RAY_DISI_ROLLER)]
        cizgiler = zincirle(yollar)
        if len(cizgiler) > 1:                                  # birleşemeyen parçalar: en yakın uçlar arası mesafe (kopukluğun gerçek mi, eşik mi olduğunu gösterir)
            uclar = [(i, p) for i, c in enumerate(cizgiler) for p in (c[0], c[-1])]
            en = min((_m(p, q) for k, (i, p) in enumerate(uclar) for j, q in uclar[k + 1:] if i != j), default=None)
            parcali.append(f"{hat} (ilişki {el['id']}): {len(cizgiler)} parça, en yakın iki uç {en:.0f} m" if en is not None else hat)
        hat_parcalari.setdefault(hat, []).extend(cizgiler)
    # Aynı hattın FARKLI ilişkileri (ör. M7: Yıldız-Mecidiyeköy ve Mecidiyeköy-Mahmutbey ayrı ilişkiler) ortak düğümden (3 m) birleştirilir;
    # karşı yön rayı (genelde birkaç m ötede) birleştirilmez. Uzak kopukluklar (60 m) yalnızca ilişki içinde birleşir.
    ozellikler = []
    for hat, parcalar in hat_parcalari.items():
        for i, c in enumerate(zincirle(parcalar, bosluk_m=ORTAK_NOKTA_M)):
            km = sum(_m(c[k], c[k + 1]) for k in range(len(c) - 1)) / 1000
            ozellikler.append({"type": "Feature", "properties": {"HAT_KODU": hat, "GUZERGAH_KODU": f"{hat}_{i}"},
                               "geometry": {"type": "LineString", "coordinates": [[lo, la] for la, lo in c]}})
            r = rapor.setdefault(hat, [0, 0.0])
            r[0] += 1
            r[1] += km
    return {"type": "FeatureCollection", "features": ozellikler}, {"hatlar": rapor, "atlanan": sorted(set(atlanan)), "parcali": parcali}


def indir(log=print, adresler=OVERPASS, zaman_asimi=ZAMAN_ASIMI_SN, bekle=time.sleep) -> dict:
    """Overpass yansılarını sırayla dener (sunucu başına `zaman_asimi` sn); hepsi başarısızsa bekleyip 3 tur tekrarlar."""
    veri = urllib.parse.urlencode({"data": sorgu()}).encode()
    son = None
    for tur in range(3):
        for adres in adresler:
            t0 = time.time()
            try:
                log(f"  Overpass: {adres} (en çok {zaman_asimi} sn)")
                istek = urllib.request.Request(adres, data=veri, headers={"User-Agent": UA})
                with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
                    ham = json.loads(y.read().decode())
                log(f"  alındı ({time.time() - t0:.0f} sn, {len(ham.get('elements', []))} ilişki)")
                return ham
            except Exception as e:  # noqa: BLE001  (sunucu yoğun ya da takılı olabilir: sıradaki yansıya geç)
                son = e
                log(f"  başarısız ({time.time() - t0:.0f} sn): {type(e).__name__}: {e}")
        if tur < 2:
            log(f"  tüm sunucular başarısız; {15 * (tur + 1)} sn sonra tekrar ({tur + 2}/3)")
            bekle(15 * (tur + 1))
    raise RuntimeError(f"Overpass'e ulaşılamadı: {son}. Birkaç dakika sonra yeniden deneyin.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--girdi", help="kaydedilmiş Overpass JSON yanıtı (indirme yapılmaz)")
    ap.add_argument("--kaydet", help="ham Overpass yanıtını bu dosyaya da yaz")
    ap.add_argument("--cikti", default=CIKTI)
    a = ap.parse_args(argv)
    if a.girdi:
        with open(a.girdi, encoding="utf-8") as f:
            ham = json.load(f)
    else:
        print("== OSM raylı hat ilişkileri indiriliyor (Ctrl+C ile durdurabilirsiniz; ham yanıt saklanır)")
        try:
            ham = indir()
        except (RuntimeError, KeyboardInterrupt) as e:
            print("İndirme tamamlanamadı:", e if isinstance(e, RuntimeError) else "kullanıcı durdurdu")
            return 1
        for yol in {a.kaydet or HAM_YOLU}:
            os.makedirs(os.path.dirname(os.path.abspath(yol)), exist_ok=True)
            with open(yol, "w", encoding="utf-8") as f:
                json.dump(ham, f)
            print(f"  ham yanıt saklandı: {yol} (yeniden indirmeden: --girdi {yol})")
    gj, rapor = geojson_kur(ham)
    if not gj["features"]:
        print("Hiç çizgi üretilemedi (Overpass yanıtı boş olabilir).")
        return 1
    with open(a.cikti, "w", encoding="utf-8", newline="\n") as f:
        json.dump(gj, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{a.cikti}: {len(gj['features'])} çizgi, {os.path.getsize(a.cikti) / 1024:.0f} KB")
    for hat, (n, km) in sorted(rapor["hatlar"].items()):
        print(f"  {hat:9s} {n:3d} çizgi {km:7.1f} km")
    if rapor["parcali"]:
        print("Birleşemeyen (parçalı) ilişkiler:")
        for p in rapor["parcali"]:
            print("  " + p)
    if rapor["atlanan"]:
        print("Eşleşmeyen ilişkiler (hat adı tanınmadı, atlandı): " + ", ".join(rapor["atlanan"][:20]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

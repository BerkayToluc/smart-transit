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
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
            "https://lz4.overpass-api.de/api/interpreter")
UA = "SmartTransit/1.0 (open-source transit planner; one-off rail geometry build)"
YOL_TURLERI = "subway|tram|light_rail|funicular|train"
BOSLUK_M = 60.0                                      # ardışık yollar arasında bundan büyük kopukluk yeni çizgi başlatır
HAT = re.compile(r"^(M\d{1,2}[AB]?|T\d|F\d|TF\d)$")
_KY = 111_195.0


def sorgu() -> str:
    s, w, n, e = SINIR
    return (f'[out:json][timeout:180];relation["route"~"^({YOL_TURLERI})$"]({s},{w},{n},{e});out geom;')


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


def zincirle(yollar: list[list[tuple[float, float]]], bosluk_m: float = BOSLUK_M) -> list[list[tuple[float, float]]]:
    """Sıralı yolları (her biri [(enlem, boylam), ...]) uç uca bağlayıp kesintisiz çizgilere çevirir.

    OSM rota ilişkilerinde yollar hat boyunca sıralıdır; her yol, mevcut çizginin ucuna yakın ucundan bağlanacak şekilde gerekirse
    ters çevrilir. Uç `bosluk_m`'den uzaksa (kopukluk, ayrı kol) yeni çizgi başlar."""
    sonuc: list[list[tuple[float, float]]] = []
    for y in yollar:
        if len(y) < 2:
            continue
        if not sonuc:
            sonuc.append(list(y))
            continue
        son = sonuc[-1][-1]
        d_bas, d_son = _m(son, y[0]), _m(son, y[-1])
        if min(d_bas, d_son) > bosluk_m:
            sonuc.append(list(y))
            continue
        ekle = y if d_bas <= d_son else y[::-1]
        sonuc[-1].extend(ekle[1:] if _m(son, ekle[0]) < 1.0 else ekle)
    return [c for c in sonuc if len(c) >= 2]


def geojson_kur(overpass: dict) -> tuple[dict, dict]:
    """Overpass yanıtından (GeoJSON, rapor). Rapor: {hat: [çizgi sayısı, km]} ve eşleşmeyen ilişkiler."""
    ozellikler, rapor, atlanan = [], {}, []
    for el in overpass.get("elements", []):
        if el.get("type") != "relation":
            continue
        etiket = el.get("tags") or {}
        hat = hat_adi(etiket)
        if hat is None:
            atlanan.append(f"{etiket.get('ref') or etiket.get('name') or el.get('id')} ({etiket.get('route')})")
            continue
        yollar = [[(round(p["lat"], 5), round(p["lon"], 5)) for p in m["geometry"]]
                  for m in el.get("members", []) if m.get("type") == "way" and m.get("geometry")]
        cizgiler = zincirle(yollar)
        for i, c in enumerate(cizgiler):
            km = sum(_m(c[k], c[k + 1]) for k in range(len(c) - 1)) / 1000
            ozellikler.append({"type": "Feature",
                               "properties": {"HAT_KODU": hat, "GUZERGAH_KODU": f"{hat}_{el['id']}_{i}", "ad": etiket.get("name", "")},
                               "geometry": {"type": "LineString", "coordinates": [[lo, la] for la, lo in c]}})
            r = rapor.setdefault(hat, [0, 0.0])
            r[0] += 1
            r[1] += km
    return {"type": "FeatureCollection", "features": ozellikler}, {"hatlar": rapor, "atlanan": sorted(set(atlanan))}


def indir(log=print) -> dict:
    veri = urllib.parse.urlencode({"data": sorgu()}).encode()
    son = None
    for tur in range(3):
        for adres in OVERPASS:
            try:
                log(f"  Overpass: {adres}")
                istek = urllib.request.Request(adres, data=veri, headers={"User-Agent": UA})
                with urllib.request.urlopen(istek, timeout=240) as y:
                    return json.loads(y.read().decode())
            except Exception as e:  # noqa: BLE001  (sunucu yoğun olabilir: sıradaki yansıya geç)
                son = e
                log(f"  başarısız: {e}")
        time.sleep(15 * (tur + 1))
    raise RuntimeError(f"Overpass'e ulaşılamadı: {son}")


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
        print("== OSM raylı hat ilişkileri indiriliyor")
        ham = indir()
        if a.kaydet:
            with open(a.kaydet, "w", encoding="utf-8") as f:
                json.dump(ham, f)
    gj, rapor = geojson_kur(ham)
    if not gj["features"]:
        print("Hiç çizgi üretilemedi (Overpass yanıtı boş olabilir).")
        return 1
    with open(a.cikti, "w", encoding="utf-8", newline="\n") as f:
        json.dump(gj, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{a.cikti}: {len(gj['features'])} çizgi, {os.path.getsize(a.cikti) / 1024:.0f} KB")
    for hat, (n, km) in sorted(rapor["hatlar"].items()):
        print(f"  {hat:9s} {n:3d} çizgi {km:7.1f} km")
    if rapor["atlanan"]:
        print("Eşleşmeyen ilişkiler (hat adı tanınmadı, atlandı): " + ", ".join(rapor["atlanan"][:20]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Rota grafının süreç genelinde tek örneği (API tarafından kullanılır).

Veri kaynağı: `GTFS_DATABASE_URL` (örn. sqlite:///gtfs_data/gtfs.db); yoksa `DATABASE_URL`. Böylece canlı otobüs takibi
Neon'da kalırken rota yerel/ayrı bir veritabanından beslenebilir.

Graf büyüktür (İETT'li veride kurulumu ~1 dk): API açılırken arka plan iş parçacığında yüklenir
(önbellek varsa birkaç sn); hazır olana dek /api/plan 503 döner. Testler `graf_ayarla` ile kendi grafını koyar.
"""
import os
import threading
from typing import Optional

from app.routing.graph import Graf

ONBELLEK_YOLU = os.getenv("ROTA_GRAF_ONBELLEK", os.path.join("gtfs_data", "graf.pkl"))
GUZERGAH_YOLU = os.getenv("ROTA_GUZERGAH_ONBELLEK", os.path.join("gtfs_data", "guzergah.pkl"))
RAYLI_YOLU = os.getenv("ROTA_RAYLI_CIZGILER", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "rayli_cizgiler.geojson"))
_durum = {"graf": None, "hata": None, "yukleniyor": False, "guzergah": None, "rayli": None, "surum": 0}
_kilit = threading.Lock()


def surum() -> int:
    """Graf her değiştiğinde artar (plan önbelleği anahtarı)."""
    return _durum["surum"]


def graf_al() -> Optional[Graf]:
    return _durum["graf"]


def graf_ayarla(g: Optional[Graf]) -> None:
    with _kilit:
        _durum["graf"], _durum["hata"], _durum["yukleniyor"] = g, None, False
        _durum["surum"] += 1


def guzergah_al():
    """Resmî hat güzergah çizgileri (yoksa None: çizgiler durak sırasından / Google'dan çizilir)."""
    return _durum["guzergah"]


def guzergah_ayarla(guz) -> None:
    with _kilit:
        _durum["guzergah"] = guz
        _durum["surum"] += 1


def rayli_al():
    """Raylı hat çizgileri (metro, tramvay, Marmaray ...; `scripts/rayli_cizgi.py`); yoksa None: durak sırasından çizilir."""
    return _durum["rayli"]


def rayli_ayarla(guz) -> None:
    with _kilit:
        _durum["rayli"] = guz
        _durum["surum"] += 1


def _rayli_oku():
    """data/rayli_cizgiler.geojson küçüktür (birkaç yüz KB); açılışta doğrudan dizinlenir. Yoksa ya da bozuksa None."""
    if not os.path.exists(RAYLI_YOLU):
        return None
    try:
        from app.routing import guzergah as guz_modul
        guz = guz_modul.cift_yon_ekle(guz_modul.takma_adlar_ekle(guz_modul.indeks_kur(RAYLI_YOLU)))
        return guz if guz.hatlar else None
    except Exception:  # noqa: BLE001  (çizgi dosyası olmadan da rota çalışır)
        return None


def durum() -> dict:
    g = _durum["graf"]
    guz = _durum["guzergah"]
    rayli = _durum["rayli"]
    return {"hazir": g is not None and g.durak_sayisi > 0, "yukleniyor": _durum["yukleniyor"], "hata": _durum["hata"],
            "durak": g.durak_sayisi if g else 0, "ornek": len(g.paternler) if g else 0,
            "sefer": g.sefer_sayisi() if g else 0, "guzergah_hat": len(guz.hatlar) if guz else 0,
            "rayli_hat": len(rayli.hatlar) if rayli else 0}


def yukle() -> None:
    """Grafı (önbellekten ya da veritabanından) kurar; hata olursa durumda saklar."""
    from app.routing import graph
    with _kilit:
        if _durum["yukleniyor"]:
            return
        _durum["yukleniyor"], _durum["hata"] = True, None
    try:
        if os.getenv("ROTA_GRAF_SADECE_ONBELLEK") == "1":
            # Yayın (konteyner) modu: GTFS veritabanı yok; graf yalnızca hazır önbellekten (gtfs_data/graf.pkl) okunur.
            g = graph.oku(ONBELLEK_YOLU)
            if g is None:
                raise RuntimeError(f"graf önbelleği okunamadı ya da sürümü uyuşmuyor: {ONBELLEK_YOLU}")
        else:
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker

            from app.db import SessionLocal, normalize_database_url
            # GTFS verisi (rota) canlı takip veritabanından (Neon) ayrı olabilir: tam İETT verisi 500+ MB'dır.
            gtfs_url = os.getenv("GTFS_DATABASE_URL")
            oturum_fabrikasi = sessionmaker(bind=create_engine(normalize_database_url(gtfs_url))) if gtfs_url else SessionLocal
            with oturum_fabrikasi() as oturum:
                g = graph.yukle(oturum, ONBELLEK_YOLU)
        from app.routing import guzergah as guz_modul
        guz = guz_modul.oku(GUZERGAH_YOLU)     # yoksa None: resmî çizgisiz de çalışır
        rayli = _rayli_oku()
        with _kilit:
            _durum["graf"] = g
            _durum["surum"] += 1
            _durum["guzergah"] = guz
            _durum["rayli"] = rayli
    except Exception as e:  # noqa: BLE001  (API ayakta kalmalı; hata /api/plan/durum'da görünür)
        with _kilit:
            _durum["hata"] = f"{type(e).__name__}: {e}"
    finally:
        with _kilit:
            _durum["yukleniyor"] = False


def arka_planda_yukle() -> threading.Thread:
    t = threading.Thread(target=yukle, name="rota-graf", daemon=True)
    t.start()
    return t

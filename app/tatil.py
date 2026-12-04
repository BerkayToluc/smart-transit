"""Resmî tatil günleri (#47): tarifenin hangi gün tipine göre seçileceği.

Planlayıcı ve durak sayfası, tarife gününü yalnızca haftanın gününden (Pzt=0 ... Paz=6) alırsa bayram ve resmî tatillerde yanlış tarife uygular
(İETT, Metro, Şehir Hatları tatil günlerinde PAZAR tarifesi işletir; Şehir Hatları kitapçığı "Pazar ve resmî tatil" der). `servis_gunu` bu yüzden
hafta içi (Pzt-Cuma) bir resmî tatilde 6 (Pazar) döndürür. Cumartesi tatili Cumartesi tarifesinde kalır (ayrı bir Cumartesi tarifesi vardır);
Pazar zaten 6'dır. Arife (yarım gün) uygulanmaz.

Veri: `data/tatiller.json` (yıl bazlı liste, kaynak ve doğrulama notu içinde). Dosya yoksa ya da bozuksa tatil bilinmez (hafta günü kullanılır);
yeni yılın tatilleri eklenmezse o yıl tatiller yok sayılır: `yil_kapsami()` bunu izlemek içindir (/health).
"""
import json
import logging
import os
from datetime import date, datetime
from functools import lru_cache
from typing import FrozenSet, Tuple, Union

logger = logging.getLogger(__name__)
YOL = os.getenv("TATIL_DOSYASI", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "tatiller.json"))


@lru_cache(maxsize=1)
def _gunler(yol: str = None) -> FrozenSet[str]:
    yol = yol or YOL
    try:
        with open(yol, encoding="utf-8") as f:
            veri = json.load(f)
        return frozenset(str(t["tarih"]) for t in veri["tatiller"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        logger.warning("tatil takvimi okunamadı (%s): %r; hafta günü kullanılacak", yol, e)
        return frozenset()


def yenile() -> None:
    """Önbelleği temizler (test ve dosya güncellemesi için)."""
    _gunler.cache_clear()


def tatil_mi(t: Union[date, datetime]) -> bool:
    return (t.date() if isinstance(t, datetime) else t).isoformat() in _gunler()


def servis_gunu(t: Union[date, datetime]) -> int:
    """Tarifenin uygulanacağı gün tipi: 0=Pazartesi ... 6=Pazar. Hafta içi (Pzt-Cuma) resmî tatil -> 6 (Pazar tarifesi)."""
    d = t.date() if isinstance(t, datetime) else t
    gun = d.weekday()
    return 6 if gun < 5 and d.isoformat() in _gunler() else gun


def yil_kapsami() -> Tuple[int, ...]:
    """Takvimde tatili olan yıllar (izleme: bugünün yılı yoksa tatiller uygulanmıyor demektir)."""
    return tuple(sorted({int(g[:4]) for g in _gunler()}))

"""İETT Duyurular servisini dener (#28): hatlara ait anlık duyurular (arıza, sefer iptali, güzergah değişikliği ...).

Servis (İETT Web Servis Kullanım Dokümanı v1.5, 5.1): https://api.ibb.gov.tr/iett/UlasimDinamikVeri/Duyurular.asmx,
`GetDuyurular_json` (parametresiz). Dönen alanlar (gerçek yanıt): HATKODU (hat kodu), HAT (hat adı), TIP ('Günlük' güzergah değişikliği, 'Sefer' tek sefer iptali), GUNCELLEME_SAATI
("Kayit Saati: 16:07", yalnız saat), MESAJ. Rozet için app/duyurular.py kullanılır.
Bulut IP'lerinden erişim engellenmiş olabilir: yerel makinede çalıştırın.

Kullanım:
    python scripts/iett_duyurular.py
Yanıtın tamamı gtfs_data/iett_duyurular.json dosyasına yazılır; ekrana sayılar, tip dağılımı, hat kodları ve ilk örnekler basılır.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iett_planli_saat as servis  # noqa: E402  (aynı SOAP istemcisi)

KOK = servis.KOK
URL = "https://api.ibb.gov.tr/iett/UlasimDinamikVeri/Duyurular.asmx"
ISLEM = "GetDuyurular_json"


def ozet(veri) -> str:
    """Yanıtın şekli: satır sayısı, alan adları, tip dağılımı, hat sayısı ve ilk 5 duyuru (mesaj 160 karaktere kısaltılır)."""
    if not isinstance(veri, list):
        return f"liste değil: {type(veri).__name__}: {str(veri)[:300]}"
    if not veri:
        return "0 duyuru (boş liste: şu an aktif duyuru yok ya da servis boş döndü)"
    alanlar = list(veri[0]) if isinstance(veri[0], dict) else []
    tipler = Counter(str(d.get("TIP", "?")) for d in veri if isinstance(d, dict))
    hatlar = sorted({str(d.get("HATKODU", "")).strip() for d in veri if isinstance(d, dict) and d.get("HATKODU")})
    satirlar = []
    for d in veri[:5]:
        kisa = {k: (str(v)[:160] + ("..." if len(str(v)) > 160 else "")) for k, v in d.items()}
        satirlar.append("  " + json.dumps(kisa, ensure_ascii=False))
    return (f"{len(veri)} duyuru; alanlar: {', '.join(alanlar)}\n"
            f"tip dağılımı: {dict(tipler)}\n"
            f"{len(hatlar)} farklı hat kodu: {', '.join(hatlar[:40])}{' ...' if len(hatlar) > 40 else ''}\n" + "\n".join(satirlar))


def main(argv=None) -> int:
    print(f"== {ISLEM}()")
    try:
        veri = servis.cagir(ISLEM, url=URL)
    except servis.ServisHatasi as e:
        print("HATA:", e)
        return 1
    print(ozet(veri))
    yol = os.path.join(KOK, "gtfs_data", "iett_duyurular.json")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    print(f"-> {yol}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

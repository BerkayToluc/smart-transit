"""Resmî tatil takvimi (#47): data/tatiller.json, app/tatil.py ve planlayıcı/durak sayfasında Pazar tarifesinin uygulanması."""
import json
from datetime import date, datetime

import pytest

from app import durak_api, tatil
from app.routing import servis
from tests.test_routing import HAFTA_ICI, ag  # noqa: F401  (ag: fixture)

PAZAR = [0, 0, 0, 0, 0, 0, 1]
BAYRAM_SALI = "2027-03-09"            # Ramazan Bayramı 1. gün (Salı)
SALI = "2027-03-16"                   # sıradan Salı


def test_servis_gunu_hafta_ici_tatil_pazar_olur_cumartesi_tatili_cumartesi_kalir():
    assert date(2027, 3, 9).weekday() == 1 and tatil.servis_gunu(date(2027, 3, 9)) == 6          # Salı bayram -> Pazar tarifesi
    assert tatil.servis_gunu(datetime(2027, 3, 9, 8, 30)) == 6                                    # datetime de kabul edilir
    assert tatil.servis_gunu(date(2027, 3, 16)) == 1                                             # sıradan Salı
    assert date(2027, 5, 1).weekday() == 5 and tatil.servis_gunu(date(2027, 5, 1)) == 5          # 1 Mayıs Cumartesi: Cumartesi tarifesi
    assert tatil.servis_gunu(date(2027, 5, 16)) == 6                                             # Kurban Bayramı 1. gün Pazar
    assert tatil.servis_gunu(date(2026, 10, 29)) == 6 and date(2026, 10, 29).weekday() == 3      # Cumhuriyet Bayramı Perşembe
    assert tatil.tatil_mi(date(2027, 1, 1)) and not tatil.tatil_mi(date(2027, 1, 4))


def test_tatil_dosyasi_gecerli_ve_beklenen_bayramlar_tam():
    veri = json.load(open(tatil.YOL, encoding="utf-8"))
    tarihler = [t["tarih"] for t in veri["tatiller"]]
    assert tarihler == sorted(tarihler) and len(set(tarihler)) == len(tarihler)
    assert all(date.fromisoformat(x["tarih"]) and x["ad"].strip() for x in veri["tatiller"])
    assert tatil.yil_kapsami() == (2026, 2027)
    for yil in (2026, 2027):
        for md in ("01-01", "04-23", "05-01", "05-19", "07-15", "08-30", "10-29"):         # sabit ulusal tatiller
            assert f"{yil}-{md}" in tarihler, f"{yil}-{md}"
    assert [a for a in tarihler if a.startswith("2027-03-")] == ["2027-03-09", "2027-03-10", "2027-03-11"]                     # Ramazan Bayramı 3 gün
    assert [a for a in tarihler if "2027-05-16" <= a <= "2027-05-19"] == ["2027-05-16", "2027-05-17", "2027-05-18", "2027-05-19"]  # Kurban 4 gün
    assert [a for a in tarihler if "2026-05-27" <= a <= "2026-05-30"] == ["2026-05-27", "2026-05-28", "2026-05-29", "2026-05-30"]
    assert [a for a in tarihler if a.startswith("2026-03-2")] == ["2026-03-20", "2026-03-21", "2026-03-22"]
    assert not any(a in tarihler for a in veri["arifeler_uygulanmaz"])                       # arifeler tatil sayılmaz


def test_dosya_yoksa_ya_da_bozuksa_tatil_bilinmez_hafta_gunu_kullanilir(tmp_path, monkeypatch):
    monkeypatch.setattr(tatil, "YOL", str(tmp_path / "yok.json"))
    tatil.yenile()
    try:
        assert tatil.servis_gunu(date(2027, 3, 9)) == 1 and tatil.yil_kapsami() == ()
        (tmp_path / "bozuk.json").write_text("{bozuk")
        monkeypatch.setattr(tatil, "YOL", str(tmp_path / "bozuk.json"))
        tatil.yenile()
        assert tatil.servis_gunu(date(2027, 3, 9)) == 1
    finally:
        monkeypatch.undo()
        tatil.yenile()


def _iki_hat(ag):  # noqa: F811
    ag.durak("A", 0, 0)
    ag.durak("B", 3000, 0)
    ag.sefer("HI", "bus", [("A", "08:10"), ("B", "08:25")], hizmet="hi", gunler=HAFTA_ICI, kimlik="hi1")
    ag.sefer("PZ", "bus", [("A", "08:15"), ("B", "08:30")], hizmet="pz", gunler=PAZAR, kimlik="pz1")
    servis.graf_ayarla(ag.graf())


def _hatlar(client, **govde):
    cevap = client.post("/api/plan", json=govde)
    assert cevap.status_code == 200, cevap.text
    return {e["route_short_name"] for y in cevap.json()["itineraries"] for e in y["legs"] if e["type"] == "transit"}


def test_plan_bayram_gununde_pazar_tarifesi_sali_gununde_hafta_ici(client, ag):  # noqa: F811
    from tests.test_routing import yer
    _iki_hat(ag)
    try:
        o, d = yer(0, 0), yer(3000, 0)
        govde = {"origin": {"lat": o[0], "lng": o[1]}, "dest": {"lat": d[0], "lng": d[1]}}
        assert _hatlar(client, **govde, depart_at=f"{BAYRAM_SALI}T08:00:00+03:00") == {"PZ"}          # bayram: yalnız Pazar seferi
        assert _hatlar(client, **govde, depart_at=f"{SALI}T08:00:00+03:00") == {"HI"}                  # sıradan Salı: hafta içi seferi
        assert _hatlar(client, **govde, arrive_by=f"{BAYRAM_SALI}T09:00:00+03:00") == {"PZ"}           # varışa göre aramada da
    finally:
        servis.graf_ayarla(None)


def test_durak_sayfasi_bayram_gununde_pazar_seferlerini_listeler(client, ag, monkeypatch):  # noqa: F811
    _iki_hat(ag)
    try:
        monkeypatch.setattr(durak_api, "_simdi", lambda: datetime(2027, 3, 9, 7, 0, tzinfo=durak_api.TR))
        hatlar = [x["hat"] for x in client.get("/api/stops/t:A/departures").json()["departures"]]
        assert hatlar == ["PZ"]
        monkeypatch.setattr(durak_api, "_simdi", lambda: datetime(2027, 3, 16, 7, 0, tzinfo=durak_api.TR))
        assert [x["hat"] for x in client.get("/api/stops/t:A/departures").json()["departures"]] == ["HI"]
    finally:
        servis.graf_ayarla(None)


def test_health_tatil_takvimi_yil_kapsamini_gosterir(client, monkeypatch):
    from app import saglik
    d = client.get("/health").json()["bilesenler"]["tatil_takvimi"]
    assert d["yillar"] == [2026, 2027] and d["durum"] in ("ok", "eski")
    monkeypatch.setattr(saglik.time, "gmtime", lambda: type("T", (), {"tm_year": 2027})())
    assert saglik._tatil_takvimi() == {"durum": "ok", "yillar": [2026, 2027]}
    monkeypatch.setattr(saglik.time, "gmtime", lambda: type("T", (), {"tm_year": 2028})())
    assert saglik._tatil_takvimi()["durum"] == "eski"                        # 2028'in tatilleri eklenmemiş: uyarı

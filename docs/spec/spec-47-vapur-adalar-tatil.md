# Spec #47: Vapur Tuzla–Pendik–Büyükada (İDO) ve resmî tatil takvimi

> **Durum (04.12.2026):** P0 uygulandı: Tuzla–Pendik–Büyükada (`TZL-BYA`, hafta sonu/tatil; iskele koordinatları Google Haritalar pin konumları) ve resmî tatil takvimi (`app/tatil.py`: hafta içi tatil → Pazar tarifesi, `/health` yıl kapsamı). Yapılmayanlar: Küçüksu–İstinye (20 dk), Üsküdar–Aşiyan (30 dk), İstinye–Çubuklu (15 dk) varsayılan sürelerinin doğrulanması ve Kadıköy Eski/Yeni iskelelerinin ayrılması (veri yok / düşük değer); `data/tatiller.json` dinî bayram tarihlerinin resmî karar ile doğrulanması.

## Problem
Vapur verisi Şehir Hatları kitapçığından (29 hat, 42 iskele) üretildi; Tuzla–Pendik–Büyükada hatları ve turistik turlar dışarıda. Ayrıca takvim yalnızca hafta günü
bitmaskesine dayanır: bayram/resmî tatil günlerinde tarife (pazar tarifesi) uygulanmaz, o günlerde planlar yanlış olur.

## Hedefler
- Tuzla–Pendik–Büyükada hatları rotalanabilir olsun.
- Resmî tatil günlerinde pazar (ya da tatil) tarifesi kullanılsın.

## Hedef dışı
- Turistik Boğaz turları. Hava koşuluna bağlı iptaller (#28).

## Gereksinimler
**P0**
- Tuzla–Pendik–Büyükada seferleri `data/vapur.json`'a (kural ya da açık sefer); iskele koordinatları doğrulanmış.
  - Kabul: Pendik → Büyükada `rota` komutunda vapur bacağı; sefer saatleri kaynakla birebir.
- Tatil takvimi: `data/tatiller.json` (yıl bazlı resmî tatil/bayram günleri); planlayıcı `gun` yerine takvim günü tipini (hafta içi/cumartesi/pazar/tatil) kullanır.
  - Kabul: bayram günü sorgusunda pazar tarifesi seçilir; test (bir bayram günü; tarih resmî takvimden doğrulanacak).
**P1**
- Yıllık tatil verisini güncelleme betiği ve belgesi; kış/yaz tarife dönemi.
**P2**
- Tatil günü için hat bazlı özel tarife.

## Başarı ölçütleri
- Tatil günü planlarında pazar tarifesi %100; Adalar çiftlerinde rota bulunma %100.

## Açık sorular
- (Veri, engelleyici) İDO/Şehir Hatları güncel Adalar tarifesi ve iskele konumları (kaynak ve lisans).
- (Mühendislik) Mevcut `gtfs_calendar` hafta bitmaskesi tatil günlerini ifade edemez: bit maskesi + istisna günleri tablosu şeması (`docs/schema.md`'ye yazılmalı).

## Zamanlama
**Şimdi** (#42 ile birlikte). Tatil takvimi altyapısı küçük (1–2 gün), Adalar verisi 2–3 gün.

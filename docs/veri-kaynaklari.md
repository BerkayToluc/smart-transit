# Veri kaynakları ve bulgular (Faz 1)

Aktarmalı rota planlayıcının kullanacağı verilerin kaynakları, durumları ve veriyle ilgili
kurallar. Bu belge **Faz 1 araştırmasının sonucudur**; veri yükleme (#6–#11) buna göre yapılacak.

> Araştırma tarihi: 18 Kasım 2026. Portal sayfalarının içeriği, repo sahibinin kendi bilgisayarından
> aldığı çıktılara dayanır (aşağıda "Erişim notu"). Doğrulanmayanlar ayrıca işaretlidir.

## Erişim notu
- **İBB Açık Veri Portalı (`data.ibb.gov.tr`) bulut sunucularından açılmıyor.** Bağlantı kurulup
  yaklaşık 11 sn sonra karşı taraftan kesiliyor. Bu yüzden indirme ve derleme betikleri
  (`scripts/build_gtfs.py`, #7) **yerel makinede** çalıştırılacak. Testler küçük sahte veriyle çalışır,
  bundan etkilenmez.
- Veri dosyaları `gtfs_data/` altına indirilir (`.gitignore`'da, repoya girmez).

## Kaynak özeti

| Mod | Kaynak | Güncellik | Durum |
|---|---|---|---|
| Otobüs, metrobüs | `iett-gtfs-verisi` | Nisan 2026 | **Ana kaynak.** `stop_times` dahil tam GTFS |
| Metro, tramvay, füniküler, teleferik | `public-transport-gtfs-data` (Metro İstanbul) | **Temmuz 2020** | Eski; M11 ve T5 yok |
| Marmaray | TCDD resmi tarife (bu belgenin sonu) | **5 Mayıs 2026** | Çizelge elle tanımlanacak |
| Vapur, deniz otobüsü | `public-transport-gtfs-data` (Şehir Hatları, İDO, Turyol, Dentur) | **2019** | Güvenilmez; **yüklenmez**. Yerine Şehir Hatları 2026-27 kış tarifesi (`data/vapur.json`) |
| Vapur hat/iskele konumu | `deniz-ulasim-hatlari-vektor-verisi`, `deniz-ulasim-istasyonlari-vektor-verisi` | Kasım 2026 | Konum var, sefer saati yok |
| İETT hat çizgileri | `iett-hat-guzergahlari` (GeoJSON) | Mart 2026 | Mevcut kodda kullanılıyor |

Portaldaki "son güncelleme" tarihi her zaman verinin tarihi değildir. `public-transport-gtfs-data`
kaydı Mart 2025'te güncellenmiş görünse de açıklaması içindeki verilerin 2018–2020 tarihli olduğunu
ve **bir daha güncellenmeyeceğini** söylüyor.

### `iett-gtfs-verisi` (otobüs + metrobüs)
- Dosyalar: `agency`, `calendar`, `routes` (~0,8 MB), `stops` (~1,5 MB), `trips` (~5,8 MB),
  `stop_times` (CSV ~26 MB ve ayrıca **ZIP ~22,7 MB**). `shapes` ve `frequencies` **yok**.
- **`stop_times.csv` portalda KIRPILMIŞ:** yerel çalıştırmada dosya **tam 1.048.575 veri satırı** çıktı
  (Excel'in bir sayfaya sığdırdığı sınır). İETT'nin ~135 bin seferi var; her sefer onlarca durak içerdiğinden
  eksiksiz dosya milyonlarca satırdır, kırpılmış CSV ise yalnızca küçük bir kısmını kapsar. Yükleyici bu
  durumu (tam sınırda satır sayısı) reddeder. **ZIP sürümü tercih edilir** (`scripts/build_gtfs.py indir`
  ZIP'i indirip içinden CSV'yi açar); ZIP'in tam dosya olduğu, boyutundan (sıkıştırma oranından) çıkarılan
  bir tahmindi ve **doğrulandı**: ZIP'ten açılan dosya **6.143.249 durak saati** içeriyor (kırpılmış CSV 1.048.575);
  45 satır aynı (sefer, sıra) çiftini tekrarlıyor (yükleyici bunları atlar).
- Repodaki `routes/stops/trips.csv` bu verinin **eski bir sürümü** (boyutlar daha küçük).
- Bozulma: `;` ayraçlı, isimlerde UTF-8 çift kodlama bozulması (`KADIKÃ–Y`), koordinatlarda
  nokta bozulması (`410.191.700.005.564`). Düzeltme yardımcıları `app/gtfs_admin.py` içinde.
- Hatların hepsi `route_type=3`. Metrobüs ayrı tipte değil, **hat kısa adıyla** ayrılır: repodaki gerçek veride
  `34` ile başlayan tüm hatlar metrobüstür (**34, 34A, 34AS, 34B, 34BZ, 34C, 34G, 34T, 34U, 34Z**) ve bu
  kalıba uyan başka hat yoktur (kural: `^34[A-Z]*$`, `app/gtfs/feeds.py`). Adında "METROBÜS" geçen yüzlerce
  hat ise metrobüse **bağlanan normal otobüslerdir** ve `bus` kalır. Bir hattın yön/varyantları ayrı
  `route_id` satırlarıdır (ör. `34` için 20 satır).
- Gerçek veride görülen kusurlar (hepsi `app/gtfs/` tarafından ele alınır):
  - **Bozuk karakterler iki türlü:** Windows-1252 okuması (`Åž` = Ş) ve Latin-1 okuması (`Å\x9e` = Ş;
    0x9E/0x9F kontrol karakteri olarak kalmış). Düzeltme tablosu ikisini de kapsar; partneri kaybolmuş
    yetim `Å` -> Ş, `Ä` -> Ğ olur. Düzeltmeden sonra routes/stops/trips'te beklenmeyen karakter kalmadı.
  - **Kaymış sütunlu bozuk satırlar:** 18 hat satırında `route_type` boş (5'inde `route_id` de boş);
    bunlar yüklenmez. 3 durak satırının enlem alanında metin (`direction: GİDİŞ`) ve boylamında Excel
    bilimsel gösterimi (`4,12E+14`) var; bilimsel gösterim koordinat sayılmaz, bu duraklar atlanır
    (`stop_invalid_coordinates`).
  - `route_desc`/`route_code` alanlarında hat açıklamaları var (ör. kampüs ring hatları).

### `public-transport-gtfs-data` (çok modlu)
- Dosyalar: `agency`, `calendar`, `frequencies`, `routes`, `shapes`, `stop_times`, `stops`, `trips`.
- Standart GTFS başlıkları, **virgül ayraçlı**.
- **Kodlama UTF-8 değil** (4 dosyada doğrulandı), büyük olasılıkla Windows-1254. İçe aktarıcı önce
  UTF-8, olmazsa `cp1254` denemeli.
- Ajanslar: Şehir Hatları, TCDD, Metro İstanbul, Minibus, Taksi Dolmuş, IDO, Turyol, Dentur Avrasya.
- `route_type` standart değil: 4 (vapur) 100, 1 (metro/Marmaray) 15, 7 (füniküler) 3, 6 (teleferik) 2,
  0 (tramvay) 3, **9 (minibüs) 317, 10 (taksi dolmuş) 58**, boş 1. **Hat tipine güvenilmeyecek;**
  mod, `agency` ve hat koduyla eşlenecek.
- Veri tarihleri (kaynağın kendi açıklamasından): Minibüs 02.2018, Taksi Dolmuş 01.2018,
  Şehir Hatları 09.2019, Metro İstanbul 07.2020, TCDD 10.2019, İDO 10.2019, Turyol 10.2019,
  Dentur 10.2019.

#### Takvim (`calendar.csv`) kuralları
- Hizmetlerin çoğu **31.12.2024'te** bitiyor. Bugünün tarihiyle filtrelenirse hiçbir sefer kalmaz.
  **Tarih aralığı yok sayılacak**, yalnızca haftanın günleri kullanılacak.
- Hiçbir günü işaretli olmayan hizmetler (ör. `308`, `309`; 2019 Ramazan gece seferleri) **atlanacak**.

#### Aralıklı seferler (`frequencies.csv`)
- Sütunlar: `trip_id, start_time, end_time, headway_secs, exact_times` (`exact_times=0`: saatler yaklaşık).
- Aralıklı seferler yolculuk planlamasından önce **gerçek seferlere açılacak** (`pencere ÷ aralık`,
  yukarı yuvarlanır). Aralık pencereye eşit/büyükse (ör. 08:30–19:00 için 37800 sn) pencere başında
  tek sefer demektir.

#### Hatlar (sefer sayıları)
| Grup | Hatlar | Sefer |
|---|---|---|
| Tam tarifeli | M1A, M1B, M2, M2A, M3, M3A, M4, M5, M6, T1, T3, T4, F1 | 219 – 1368 |
| Yalnızca aralıklı | M8, M9, F3, TF1, TF2, F2 | 2 – 6 |
| Az sefer | M7 | 20 |
| Marmaray (portal verisi) | `Marmaray`, `Marmaray1`, `Marmaray2` | 2 – 4 (**kullanılmayacak**, aşağıya bakın) |

- **Eksik hatlar:** M11, T5, M5'in sonraki uzatmaları (Sultanbeyli) ve sonradan açılan diğer uzatmalar.
  Kaynak adayları: `metro-istanbul-sefer-tarifeleri-listesi-web-servisi` (REST `.../MetroMobile/V2/GetTimeTable`,
  güncelliği doğrulanmadı), `metro-istanbul-istasyon-bilgi-listesi` (Şubat 2026), T5 için KMZ/XLSX (sefer saati yok),
  M11 için TCDD sitesindeki "Gayrettepe-Halkalı" tarife sayfası. Marmaray'da olduğu gibi **kurallarla elle tanımlama**
  da bir seçenektir (`app/gtfs/manual.py`). Takip: ayrı issue.


#### Doğrulama (#8): gerçek yükleme çıktısı (19 Kasım 2026)
Beslemenin yerelde yüklenmesi (`hepsi ibb`) ve `hatlar` raporu sonucu: 92 hat, 13.232 sefer, 272 durak,
168.812 durak saati, 245 aralıklı tanım, 49 hizmet. Elenen 407 hat: minibüs, taksi dolmuş, tipsiz, turistik vapur
ve eski TCDD hatları. İsim kontrolünde bozuk karakter şüphesi yok.

| Hat | Güzergah | Durak | Süre (veride) |
|---|---|---|---|
| M1A | Yenikapı → Atatürk Havalimanı | 18 | 32,5 dk |
| M1B | Yenikapı → Kirazlı | 13 | 22,1 dk |
| M2 | Yenikapı → Hacıosman | 15 | 29,1 dk |
| M3 | Kirazlı → Başakşehir-Metrokent | 9 | 17,2 dk |
| M4 | Kadıköy → Tavşantepe | 19 | 38,1 dk |
| M5 | Üsküdar → Çekmeköy | 16 | 26,6 dk |
| M7 | Yıldız → Mahmutbey | 17 | 26,7 dk |
| M8 | Bostancı → Parseller | 13 | 21,8 dk |
| T1 | Bağcılar → Kabataş | 31 | 68,1 dk |
| T4 | Topkapı → Mescid-i Selam | 22 | 52,8 dk |
| F1 / F2 | Taksim–Kabataş / Karaköy–Beyoğlu | 2 | 2,0 / 1,6 dk |
| TF1 / TF2 | Maçka–Taşkışla / Eyüp–Piyerloti | 2 | 3,2 / 2,5 dk |

Durak sayıları ve süreler bilinen hat bilgileriyle uyumlu görünüyor (resmi kaynakla satır satır karşılaştırılmadı).
**Önemli bulgu:** Metro İstanbul bölümü, portal açıklamasındaki "Temmuz 2020" tarihinden **daha yeni**: **M8**
(Bostancı–Parseller, Ocak 2023'te açıldı) verisi içeriyor ve takvimi 31.12.2022'den başlıyor; yani büyük olasılıkla
Aralık 2022 – Ocak 2023 tarihli. M11 (TCDD işletiyor) ve T5 yok.
Uyarılar: 5 hizmetin günü işaretli değil (2019 Ramazan gece seferleri vb., planlamada çalışmaz); 7 seferin durak saati
yok (`rapor` artık hangi hatlar olduğunu gösterir).

#### Vapur
- 100 hat tipi 4, gördüğümüz hepsi Şehir Hatları. İDO/Turyol/Dentur hatları çıktı kesildiği için
  doğrulanmadı.
- **Turistik/özel seferler planlamadan çıkarılacak** (ad filtresi): "BOĞAZA GİDİŞ", "BOĞAZDAN GELİŞ",
  "... TURU", "LALE FESTİVALİ" vb.
- Seferlerin 2019 tarifesi bugünkü mevsimlik tarifeyle uyuşmayabilir; sabit aralıklı elle tanım
  gerekebilir (#10).
- **Gerçek yükleme gözlemleri (19 Kasım 2026, #8 çıktısı):** turistik hatlar elendikten sonra **72 vapur hattı** kaldı
  (Şehir Hatları "ŞH.", İDO, Turyol, Dentur, Feribot). Aynı güzergâh birden çok işletmeciyle ve varyantla yinelenir
  (ör. Kadıköy–Eminönü: ŞH, Turyol, `EMN_KDK`, `EMN_KDK2`; Üsküdar–Eminönü). Hatların çoğu 2 seferlik, bir kısmı
  yüzlerce seferli (Turyol/ŞH ana hatlar). **Şüpheli süreler (doğrulanmalı):** `KDK-EMN` (Yeni Kadıköy → Eminönü Camlı
  İskele) 13,4 dk görünüyor (Turyol aynı hat 25,9 dk); `USK_K.KOY_EMN` 3 durakta 119,8 dk; `AVC-ADA`, `ADA-EMN` gibi
  adalar hatları 100-120 dk. Yani vapur verisi metro/tramvay kadar güvenilir değil. **Karar (#10): 2019 vapur
  verisi hiç yüklenmez** (`ibb` beslemesinde `exclude_modes` içinde `ferry`; Turyol/Dentur/İDO da dahil);
  vapur, Şehir Hatları'nın resmi kış tarifesinden elle tanımlanır (aşağıda "Vapur: resmi tarife").

#### Minibüs / dolmuş
375 hat, standart olmayan tiplerle (9, 10). İlk aşamada **dışarıda** bırakılacak.

### Diğer kurallar
- **Farklı beslemelerde `stop_id` çakışabilir.** Birleştirirken kaynak öneki kullanılacak
  (`iett:`, `ibb:`, `marmaray:` ...).
- `stops.csv` içinde `parent_station` ve `wheelchair_boarding`, `trips.csv` içinde
  `wheelchair_accessible` sütunları var; dolu olup olmadıkları doğrulanmadı (#11, #25).

## Marmaray: resmi tarife (TCDD, 5 Mayıs 2026)

Kaynak: TCDD Taşımacılık "Marmaray Günlük Tren Saatleri" sayfası; görüntü
[`docs/kaynaklar/tcdd-marmaray-tarife-2026-05-05.webp`](kaynaklar/tcdd-marmaray-tarife-2026-05-05.webp).
Portaldaki 2019 TCDD verisi (`Marmaray`, `Marmaray1`, `Marmaray2`) bugünkü hizmetle uyuşmuyor
(ör. "Halkalı–Bahçeşehir" ve "Söğütlüçeşme–Zeytinburnu" kalıpları yok, Ataköy–Pendik kalıbı yok),
bu yüzden **çizelge elle tanımlanacak**; istasyon listesi, koordinatlar ve istasyonlar arası süreler
portal verisinden alınabilir (43 istasyon, Halkalı→Gebze 111,5 dk).

### Kalıp 1: Halkalı ↔ Gebze (43 istasyon)
| | Halkalı → Gebze | Gebze → Halkalı |
|---|---|---|
| İlk tren | 05:58 | 06:05 |
| Son tren (normal) | 23:28 | 23:20 |
| Son tren (Cuma→Cmt ve Cmt→Paz geceleri) | 01:28 | 01:20 |

- Sıklık **15 dakika**. Zamanlar 15 dakikalık ızgaraya tam oturuyor: Halkalı'dan 05:58 ... 22:58,
  Gebze'den 06:05 ... 22:50'ye kadar 15 dakikada bir; ardından 30 dakika sonra son tren (23:28 / 23:20).
- Cuma→Cumartesi ve Cumartesi→Pazar geceleri 22:50'den sonra **30 dakika** aralıkla 01:28 / 01:20'ye kadar
  (tablodaki "haftasonu son tren" sütunu ve alt not).

### Kalıp 2: Ataköy ↔ Pendik (25 istasyon)
| | Ataköy → Pendik | Pendik → Ataköy |
|---|---|---|
| İlk tren | 06:09 | 06:09 |
| Son tren | 21:54 | 20:39 |

- Sıklık **8 dakika**.
- **Pendik'ten 20:50'den sonra kalkan trenler Zeytinburnu'na kadar** gider; Pendik'ten son tren 22:39
  (Zeytinburnu'na 23:33). Bu akşam kalıbının sıklığı tabloda yok; 8 dk varsayılıp işaretlenecek.
- Resmi tabloda **yoğun saatte 5–6 dk** yazmıyor (bazı üçüncü taraf sitelerde yazıyordu); düz 8 dk kullanılacak.

### Bilinen sınırlama
Tabloda her istasyon için ayrı "ilk tren" saati var ve bazı seferler hat ortasından çıkıyor
(ör. Kartal 06:00, Küçükyalı 06:00). İlk aşamada bu **yok sayılıp** her kalıp terminalinden
başlatılacak; sabah ilk saatlerde ortadan binenler için birkaç dakikalık fark olabilir.

### Aktarma (#11'e girdi)
Marmaray istasyonları ile diğer hat durakları farklı kurumların verisinde, ortak kimlik yok.
Yürüme süresi kuş uçuşu mesafeyle tutmaz (Yenikapı, Üsküdar gibi derin istasyonlar). Otomatik
≤150 m kuralı yerine, Marmaray için **elle tutulan küçük bir aktarma tablosu** kullanılacak
(istasyon çifti + dakika). Her Marmaray istasyonu için yakın durak adayları koordinatla
listelenip onaylanacak.

### Uygulama (#9)
- Çizelge **elle tanımlı**: kurallar `data/marmaray.json` dosyasındadır ("Halkalı → Gebze, 05:58'den 22:58'e
  her 15 dakikada bir" gibi). `app/gtfs/manual.py` bunları GTFS dosyalarına çevirir, aynı yükleyici
  (`scripts/build_gtfs.py yukle marmaray`) veritabanına alır. İndirme gerekmez.
- **Kalıplar:** Halkalı→Gebze, Gebze→Halkalı (43 istasyon), Ataköy→Pendik, Pendik→Ataköy (25 istasyon),
  Pendik→Zeytinburnu (22 istasyon, akşam). Hizmetler: `her_gun` ve `cuma_cumartesi_gecesi` (gece yarısından
  sonraki seferler, ör. 25:28 = ertesi gün 01:28).
- **İstasyon konumları ve süreleri** 2019 TCDD GTFS'inden alındı (Halkalı→Gebze 111,5 dk). **Doğrulama:** üretilen
  istasyon süreleri, TCDD'nin 2026 tarifesindeki her istasyon saatiyle karşılaştırıldı (4 kalıp, 58 istasyon saati):
  ortalama fark 1 dakikadan az, en kötü fark ~3 dakika (resmi saatler dakikaya yuvarlanmış). Test olarak kayıtlıdır.
- **Ters yönde** aynı süreler kullanılır (simetrik varsayım).
- **Son sefer sorunu:** gerçek tarifeler aralık ızgarasına oturmaz (ör. 06:09'dan her 8 dk, son tren 21:54; ızgara
  21:53'e denk gelir). İlk ve son sefer **tam** korunur; ızgaranın son noktası son seferden `aralık/2`'den yakınsa
  son seferle değiştirilir (art arda iki tren çıkmasın), uzaksa son sefer ayrıca eklenir.
- **Varsayımlar (doğrulanmadı):** Pendik→Zeytinburnu akşam kalıbının sıklığı tabloda yok, 8 dk alındı ve
  `20:50` ilk sefer sayıldı ("20:50'den sonra kalkan trenler"); `exact_times=0` (saatler yaklaşık).
- **Portaldaki 2019 TCDD hatları (`ibb` beslemesinde agency 4) artık YÜKLENMEZ** (`exclude_agencies`), yeni
  tanımla çakışmasınlar.
- **Güncelleme:** TCDD tarifeyi değiştirirse `data/marmaray.json` içindeki `ilk`/`son`/`aralik_dk` değerleri ve
  `besleme.veri_tarihi` güncellenir; `python scripts/build_gtfs.py yukle marmaray` yeniden çalıştırılır.

## Vapur: resmi tarife (Şehir Hatları 2026-2027 Kış Tarifesi, 7 Eylül 2026 - 27 Haziran 2027)

Neden elle tanımlı: vapurun güncel, makinece okunabilir (GTFS/API) tarifesi yok; resmi kaynak, kurumun
kitapçığıdır ve **her iskelenin her kalkış saatini tek tek** verir. Marmaray'daki gibi "her X dakikada bir"
kuralı yazmak yerine saatler olduğu gibi `data/vapur.json`'da tutulur (düzensiz seferler tarifedeki gibi kalır).
Moovit/Google de vapur saatlerini işletmecinin tarifesinden alır; İBB'nin 2019 GTFS'i bugünkü tarifeyle uyuşmaz.

### Kitapçığın okunuşu
- Sütunlar **iskele bazlıdır** ve satırlar sefer değildir (ör. Kadıköy 07:00, Karaköy 07:20, Eminönü 07:30 aynı
  satırda ama bağımsız listelerdir). Sefer zincirleri saatlerin eşleştirilmesiyle çıkarılmıştır: bir iskelenin
  kalkışı, bir önceki iskelenin kalkışından 15-30 dk (hat ve dilime göre) sonraya denk gelir. **Doğrulama:**
  eşleştirme `*`/`**` dipnotlarıyla çelişmedi (aynı zincirdeki tüm duraklar aynı dipnotu taşıyor), Üsküdar–Eminönü'nde
  Üsküdar'ın 46 ve Eminönü'nün 46 saati hiç artık kalmadan eşleşti, Kadıköy–Karaköy–Eminönü'nde tüm 53/53/42 saat
  eşleşti; Karaköy 20:55 (`***` "yolcu almaz") Kadıköy 20:30 → Karaköy 20:55 → Eminönü 21:05 zincirinin ortasıdır.
- **Dipnotlar → hizmet:** işaretsiz = her gün; `*` = Cumartesi/Pazar/tatil yapılmaz → `hafta_ici` (Pzt-Cum);
  `**` = Pazar/tatil yapılmaz → `pzt_cmt`. Gün sütunlu sayfalar (Kabataş): `hafta_ici`, `cumartesi`, `pazar_tatil`;
  Ortaköy hatları: `hafta_ici` ve `hafta_sonu`. Gece seferleri: Cuma ve Cumartesi geceleri (`gece`, 24:00 sonrası
  saatler 24-29 olarak yazılır).
- Kadıköy (Eski) ve (Yeni) iskeleleri tek durak (`kadikoy`) olarak alındı (yaklaşık 150 m; ayrı durak gerekirse #11).
- **Resmî tatiller:** takvim yalnız hafta günü bilir; tatil gününe denk gelen hafta içi günü hafta içi tarifesiyle
  çalışır (tatil tarifesi için `calendar_dates` desteği ileri bir iş).

### Adalar ve Bostancı hatları (sayfa 12-18)
Bu sayfalarda tablolar **satır = sefer** biçimindedir (başlık sütunları: iskeleler, "-" = o iskeleye uğramaz), yani
eşleştirme gerekmez; süreler kitapçıktaki saatlerin kendisidir. Hatlar: Kabataş–Adalar (Eminönü/Kadıköy/Kınalıada/
Burgazada/Heybeliada/Büyükada/Bostancı), Adalar–Beşiktaş, Maltepe–Adalar (`*` = Pazar/tatil yapılmaz → `pzt_cmt`),
Bostancı–Adalar ring (Bostancı iki kez geçer), Bostancı–Moda–Karaköy–Kabataş ve Büyükada–Sedef Adası.
Parantezli saatler (Bostancı–Kabataş hattı) durak sırasının tersine denk gelir (ör. Kabataş (19:20) sonra Karaköy
(19:35)); duraklar saate göre sıralanır. 24:00'ı aşan seferler 24-26 olarak yazılır. Sayfa 12-13'te gece tarifesi
notu: 00:30-05:30 arası iki kat ücret (planlayıcıda ücret hesabı #26).

### Varsayımlar (kitapçıkta yok, doğrulanmadı)
- **Yolculuk süreleri:** Kitapçıkta kalkış saati var, süre yok. Eşleşen zincirlerde süreler saatlerin kendisinden
  gelir (Kadıköy→Karaköy 20-30, Karaköy→Eminönü ~10 dk). Eşleşmeyen dönüş seferlerinde varsayım: Eminönü→Kadıköy 25,
  Üsküdar→Eminönü 20 (Eminönü→Üsküdar 20), Karaköy→Kadıköy 25, Karaköy→Üsküdar 15, Kadıköy↔Beşiktaş 25,
  Kadıköy↔Kabataş 25, gece Beşiktaş→Kadıköy 30.
- **Dönüş zinciri:** Kadıköy–Karaköy–Eminönü ve Üsküdar–Karaköy–Eminönü'nde Eminönü kalkışları, geldiği yerin
  tersine (Kadıköy / Üsküdar) dönüş seferi sayıldı; Karaköy'de Eminönü'ne devam etmeyen kalkışlar Kadıköy'e mekik
  sayıldı (akşam 21:00'dan sonra Kadıköy↔Karaköy 30 dk'lık iki yönlü mekik gibi görünüyor).
- **İskele konumları:** kullanıcının sağladığı Şehir Hatları iskeleleri KML dosyasından (56 iskele; ilk tahminler 100-350 m
  sapıyordu). Kadıköy için iki iskelenin (KADIKÖY-1/-2) ortası, Eminönü için EMİNÖNÜ-3 alındı. Kalan iskeleler sonraki
  hatlarda kullanılacak.

### Boğaz, Haliç ve diğer hatlar (sayfa 20-37)
- **Satır = sefer** olan hatlar: Rumeli Kavağı–Eminönü, Ortaköy–Beşiktaş–Eminönü (kırmızı `*` = yalnız Cumartesi/Pazar/tatil),
  Anadolu Kavağı–Rumeli Kavağı–Sarıyer (`*` Pazar/tatil yok, `**` yalnız Pazar/tatil), Anadolu Kavağı–Üsküdar,
  Üsküdar–Haliç, Beşiktaş–Haliç, Kadıköy–Haliç, Çengelköy–Kuzguncuk–Beşiktaş–Kabataş, Bebek–Emirgan (yalnız Pazar/tatil),
  Çengelköy–İstinye ring ve Aşiyan–Anadolu Hisarı–Küçüksu ring (`(V)` = sefer Anadolu Hisarı'nda biter).
  Haliç hatlarında `*` → `pzt_cmt`, `**` → `pazar_tatil`; Çengelköy–İstinye ringinde `*` Cumartesi yapılmaz → `hafta_ici`.
- **Boğaz Hattı (s.20-21):** iki sayfaya yayılan tek matris. Satır = sefer; sol yarı sayfa 20, sağ yarı sayfa 21'dedir
  (aynı satır sırası). Gün tipi satır arka plan renginden okundu (turuncu/beyaz = hafta içi, gri = Cumartesi, kırmızı = Pazar
  ve tatil; piksel ölçümüyle doğrulandı). Boğaza gidiş: 12 hafta içi + 2 Cumartesi + 1 Pazar; Boğazdan geliş: 12 + 3 + 1.
  Duraklar saate göre sıralanır; `(K)` kalkış, `(V)` varış.
- **Bağımsız kalkış listeleri (satırlar eşleşmiyor):** Küçüksu–İstinye, Üsküdar–Aşiyan, İstinye–Çubuklu (araba vapuru
  iskeleleri, `*_arabali` kayıtları). Her iskelenin kalkışları ayrı sefer sayıldı; **süreler varsayım:** Küçüksu–İstinye
  20, Üsküdar–Aşiyan 30, İstinye–Çubuklu 15 dk. Küçüksu–Beşiktaş–Kabataş'ın dört seferi elle eşleştirildi (08:35 Küçüksu seferinin
  Beşiktaş 09:00 / Kabataş 09:05 varışları varsayım).
- **Tuzla–Pendik–Büyükada (kitapçık s.18, #47):** `TZL-BYA`, yalnız `hafta_sonu` hizmeti (Cumartesi, Pazar ve resmî tatil): Tuzla 10:35 → Pendik 11:30 → Büyükada 12:15;
  Büyükada 18:20 → Pendik 19:05 → Tuzla 20:00. Tuzla ve Pendik iskeleleri İDO iskeleleri (Şehir Hatları KML'sinde yok): koordinatlar **Google Haritalar'daki
  "Pendik İDO İskelesi" (40.875068, 29.2345641) ve "Tuzla İskelesi" (40.846719, 29.2910152) pin konumları (04.12.2026)**; Pendik, İBB GTFS'indeki `Pendik` durağına ~40 m. Büyükada,
  mevcut Şehir Hatları iskelesi. Pendik iskelesi Marmaray Pendik istasyonuna ~0,6 km: farklı beslemelerin istasyon türü durakları arası aktarma (≤900 m) ile bağlanır.
- **Resmî tatiller (#47):** kitapçıktaki "Pazar ve resmî tatil" hizmetleri tatil günlerinde çalışsın diye planlayıcı hafta içi resmî tatilde Pazar tarifesini uygular (`app/tatil.py`,
  `data/tatiller.json`); bkz. aşağıdaki "Resmî tatil takvimi". Cumartesiye denk gelen tatil Cumartesi tarifesinde kalır.
- **Kapsam dışı:** Uzun/Kısa Boğaz Turu (sayfa 35, turistik; planlamaya girmez). Turyol/Dentur/İDO kitapçıkta yok ve kapsam dışı.

### Kapsam
Kitapçığın tüm düzenli hatları: Kadıköy/Üsküdar/Karaköy/Eminönü/Beşiktaş/Kabataş/Ortaköy (s.4-9), Adalar ve Bostancı
(s.12-18), Boğaz (s.20-28), Haliç ve diğerleri (s.29-34, 37). Toplam **1148 sefer, 29 hat**.

### Uygulama (#10)
`app/gtfs/vapur.py` dosyayı doğrular ve GTFS'e çevirir (`route_type=4`, her sefer ayrı GTFS seferi, frekans yok,
`binis_yok` → `pickup_type=1`). Yeni besleme adı `vapur`:

```
python scripts/build_gtfs.py hepsi vapur --hedef sqlite:///gtfs_data/gtfs.db
python scripts/build_gtfs.py saatler vapur --hedef sqlite:///gtfs_data/gtfs.db
```

Güncelleme: kurum yeni tarife yayımlarsa `data/vapur.json` ve `besleme.veri_tarihi` güncellenir.

## Aktarma noktaları (#11)

`python scripts/build_gtfs.py aktarma --hedef sqlite:///gtfs_data/gtfs.db` (`app/gtfs/transfers.py`) yüklü tüm
beslemelerin duraklarından:
- **Yürüme kenarları** (`gtfs_transfer`, `source=auto`, `transfer_type=2`): ≤150 m çiftler (tüm durak türleri) ve
  **farklı beslemelerin istasyon türü durakları için ≤900 m**. Süre = mesafe × 1.3 / 4.8 km/s (yukarı yuvarlanır).
  Geniş yarıçap **gerçek veri ölçümünden** geldi: Marmaray Üsküdar ↔ iskele 236 m, Bostancı 262 m, Sirkeci ↔ Eminönü
  542 m, Maltepe 504 m; yalnız 150 m kuralı bu aktarmaları kaçırırdı. Aynı beslemede yalnız **ortak hattı olmayan**
  istasyonlar bağlanır (M2 Taksim ↔ F1 Taksim); aynı hattın ardışık durakları ve otobüs durakları geniş yarıçapa girmez.
- **İstasyon ↔ otobüs durağı:** istasyon türü durak (metrobüs, metro ...) ile yakındaki OTOBÜS durakları için ≤300 m
  (`--istasyon-cevre-yaricap`): metrobüs istasyonları E-5/D-100 ortasında, otobüs durakları servis yollarında olduğundan
  (ör. Tüyap otobüs durağı ↔ metrobüs istasyonu) çoğu kez 150 m'den uzaktır; bu bağlantı olmadan otobüsten metrobüse aktarma
  kurulamaz. Otobüs ↔ otobüs 150 m'de kalır.
- **İstasyon kümeleri:** metro, tramvay, füniküler, teleferik, Marmaray, metrobüs ve vapur durakları ≤120 m ise tek
  üst istasyon altında toplanır (`gtfs_stop`, `location_type=1`, besleme `kume`, kimlik `kume:ad-xxxxxx`; üyelerin
  `parent_station` alanı dolar). Küme çapı ≤300 m (zincirleme birleşme yok). Otobüs durakları kümelenmez.
- **Aynı isim hiçbir zaman birleştirme nedeni değildir** (yalnız mesafe); isim yalnız küme etiketi seçer.
- **Küme içi aktarma** en az 120 sn; bilinen büyük noktalar için süreler `data/aktarma.json`'dan (**varsayım**,
  doğrulanmadı): Yenikapı 8, Mecidiyeköy 8, Ayrılık Çeşmesi 6, Üsküdar/Kadıköy/Taksim/Sirkeci/Zincirlikuyu 5,
  Karaköy/Kabataş 4 dk.
- **Yeniden üretim:** her çalışmada önceki otomatik kayıtlar silinip yeniden hesaplanır (idempotent). Bir besleme
  yeniden yüklenirse (`_beslemeyi_sil` o beslemenin duraklarına bağlı otomatik kenarları da siler) `aktarma`
  komutu yeniden çalıştırılmalıdır.
- **Rapor:** komut kenar/küme sayısını, besleme çiftlerine göre kenarları ve `data/aktarma.json`'daki 10 büyük
  noktayı (Yenikapı, Üsküdar, Kadıköy, Mecidiyeköy, Zincirlikuyu, Taksim, Sirkeci-Eminönü, Karaköy, Kabataş, Ayrılık
  Çeşmesi) için bulunan durakları/modları ve kaç bağlı gruba bölündüklerini basar (`OK` = beklenen tüm modlar var ve
  tek grup).

## Hat güzergah çizgileri (resmî)

İETT'nin GTFS'inde `shapes` yoktur. Haritada otobüs/metrobüs çizgilerinin yolu/şeridi tam izlemesi için İBB portalındaki
`iett-hat-guzergahlari` GeoJSON'u kullanılır (`properties.HAT_KODU`, `GUZERGAH_KODU`; her hat için yön/varyant çizgileri;
metrobüs hatları dahil). Seyrek duraklı metrobüsü Google Directions'a oturtmak başarısız oluyordu (düz çizgi); resmî
çizgi bunu kökten çözer ve Google kotası harcamaz.

- `python scripts/build_gtfs.py guzergah`: dosya `gtfs_data/iett-hat-guzergahlari.geojson` yoksa portaldan indirir (portal bulut
  sunucularından açılmaz; yerel makinede çalıştırın), dizinler ve `gtfs_data/guzergah.pkl` yazar. `--dosya` ile başka yol
  verilebilir (eski `gtfs_aktar` akışında bu dosya zaten kullanılıyordu).
- `/api/plan`, her otobüs/metrobüs bacağı için hattın çizgilerinden **biniş ve iniş duraklarını çizgiye izdüşürüp** aradaki
  parçayı keser (`geometry: "resmi"`). Yön: durağın ≤200 m yakınında olan ve iniş binişten çizgi boyunca ileride olan
  çizgi. Çizgi bir durağın yakınından birden çok kez geçebildiğinden (gidiş-dönüş, U dönüşü) her durak için birkaç aday
  izdüşüm denenir ve **en kısa kesit** seçilir (puan: kesit + 4 × uzaklıklar; kesit düz mesafenin 3 katından + 1,5 km'den uzunsa
  reddedilir; durak çizgiden >120 m uzaksa kesite durak konumu eklenmez). Teşhis: `guzergah --hat 34G --nereden .. --nereye ..`.
  Bulunamazsa `geometry: "durak"` ve arayüz Google'a düşer.
- Metro, tramvay, Marmaray ve vapur için resmî çizgi henüz yok: ray bacakları Google toplu taşıma çizgisine oturtulur,
  vapur durak sırasıyla çizilir (ayrı iş: İBB rayli sistem / deniz hatları GeoJSON'ları).

## Karara bağlanmış / ertelenmiş konular
- Marmaray için **ayrı mod/rozet**: şimdilik **yok** (normal raylı hat gibi davranır), sonra bakılacak.
- Arayüzde **veri tarihi gösterimi**: şimdilik **yok**, sonra bakılacak.
- Metro/vapur verisinin tazelenmesi (canlı Metro İstanbul API, 2026 GeoJSON'lar): temel akış
  çalıştıktan sonra.


## M11 (Gayrettepe - İstanbul Havalimanı - Halkalı), elle tanımlı (#42)

- **Kaynak:** TCDD Taşımacılık, "Gayrettepe - İstanbul Havalimanı - Halkalı Metro Hattı İlk ve Son Tren Saatleri" tablosu
  (tcddtasimacilik.gov.tr/marmaray/tr/gayrettepetrensaatleri). 15 istasyon; Gayrettepe 05:58-23:58 (Halkalı yönü), Halkalı 06:03-23:48
  (Gayrettepe yönü); son trenle uçtan uca 64 dk.
- **Üretim:** `python scripts/m11_olustur.py --aralik-dk <dakika>` -> `data/m11.json`. İstasyon konumları `data/m11_koordinat.csv`'den (Vikipedi M11 istasyon listesi; Gayrettepe, İhsaniye, İstanbul Havalimanı ve Arnavutköy Hastane Google Maps ile
  karşılaştırıldı; betik OpenStreetMap'ten de alabilir), tablo süreleriyle hız denetimi yapılır; belirsizlikte `--koordinat` CSV'si ile elle düzeltilir. Sıklık tabloda yoktur; TCDD sayfasındaki değer
  verilir: **15 dk** ("trafiğin durumuna göre değişebilir"). Doğrulama: 05:58-23:58 (73 sefer) + 06:03-23:48 (72 sefer) = 145,
  TCDD'nin günlük sefer sayısıyla (145) birebir uyuşur; işletmede 9 tren, 4 vagonluk setler.
- **Varsayımlar:** seferler uçtan uca kabul edilir (TCDD: ara istasyonlardan da tren başlar ve son istasyona kadar gider; bu kısmi seferler modellenmedi);
  iki yönde aynı istasyonlar arası süreler (son tren sütunundaki farklar) kullanılır; her gün aynı tarife.
- **Yükleme:** `build_gtfs.py hepsi m11` ve `aktarma` (Gayrettepe M2 ile bağlanır).


## T5 ve M5 Çekmeköy–Sultanbeyli uzatması, elle tanımlı (#80)

- **Kaynak:** Vikipedi (tr.wikipedia.org, 29.11.2026): "T5 (İstanbul Tramvayı)" ve "M5 (İstanbul Metrosu)" sayfalarının istasyon sırası, durum ve
  açılış tarihleri; istasyon sayfalarının koordinatları (5 hane). **T5:** 14 istasyon, 10,1 km, yolculuk süresi 32 dk, sefer sıklığı 10 dk
  (Cibali–Alibeyköy 01.01.2021, Eminönü–Cibali 30.08.2023). **M5:** Çekmeköy–Samandıra Merkez 16.03.2024, Sancaktepe Şehir Hastanesi ve
  Samandıra Merkez–Sultanbeyli 22.05.2026; sıklık pikte 4 dk 10 sn, diğer saatlerde 6 dk; tüm hat 36,3 km / 50 dk.
- **Üretim:** `python scripts/rayli_olustur.py` -> `data/t5.json`, `data/m5_uzatma.json`, `data/m4_uzatma.json` (saatler `data/metro_tarifeleri.json`'dan). Süreler istasyonlar arası mesafeyle orantılı dağıtılır
  (T5 toplam 32 dk'ya tamamlanır; M5 hat ortalamasıyla). `tests/test_rayli_veri.py` dosyaların betikle aynı olduğunu denetler.
- **Sefer saatleri (#92):** `data/metro_tarifeleri.json`: Metro İstanbul sitesindeki hat sayfaları (proje sahibi 4 Aralık 2026 akşamı yapıştırdı). **Hafta içi (Pzt-Cum) kalkış saatleri tek tek** (T5 Alibeyköy/Eminönü yönü 107+107, M5 Sultanbeyli/Üsküdar yönü 172+168, M4 Sabiha Gökçen yönü 193 sefer; sitedeki sayılarla birebir, testle korunur), **Cuma gecesi** seferleri (T5 00:13/00:20; M5 ve M4 Gece Metrosu) Cuma hizmetine eklenir. **Cumartesi/Pazar** için sitede yalnızca sefer sayısı, ilk ve son sefer vardı: eşit aralıklı kural üretilir (aralık = (son - ilk) / (sefer - 1) yuvarlanır; sefer sayısı ±birkaç tutar: **YAKLAŞIK**). Varsayım: sayfa her yönün BAŞLANGIÇ istasyonundaki kalkışları gösterir (T5: 06:13 Eminönü, 06:20 Alibeyköy). Cumartesi gecesi seferleri (yalnız Cuma gecesi yazıyordu) modellenmedi.
- **Uzatma saatleri kaydırılır (yaklaşık):** M5: Çekmeköy -> Sultanbeyli kalkışı = Üsküdar kalkışı + 36 dk (tüm hat 50 dk, uzatma ~14 dk); Sultanbeyli -> Çekmeköy = Sultanbeyli kalkışı. M4: Tavşantepe -> Sabiha Gökçen = Kadıköy kalkışı + 38 dk (İBB beslemesindeki M4: 18 durak, 38 dk); dönüş tarifesi sitede yoktu: Sabiha kalkışı = Kadıköy kalkışı + 38 + 10 + 4 dk.
- **Biçim:** `data/*.json` içindeki `seferler` öğesi `araliklar` (kural) ya da `saatler` (tek tek kalkış, gece yarısından sonrası `24:13`) alır; ikisi bir arada da olabilir (`app/gtfs/manual.py`).
- **M5 uzatması aktarmayla bağlanır:** ana hat (Üsküdar–Çekmeköy) İBB beslemesinde kalır, uzatma ayrı besleme (`m5x`) olarak Çekmeköy'de
  ona yakın durak aktarmasıyla bağlanır. Gerçekte seferler kesintisizdir; planlayıcı bunu bir aktarma sayar (bekleme + aktarma cezası). Kesintisiz modelleme,
  M5'in tamamını tek elle tanımlı hat olarak yazıp İBB'nin M5'ini dışlamayı gerektirir (ayrı karar).
- **M4 Sabiha Gökçen uzantısı (`m4x`):** İBB beslemesindeki M4 Tavşantepe'de bitiyor (yerel `rayli_kapsam` çıktısı: M4 ilk-son durağı Kadıköy ↔ Tavşantepe; Sabiha Gökçen'e `SG-1` otobüsü + M4 çıkıyordu, 81 dk). Vikipedi'ye göre Tavşantepe–Sabiha Gökçen Havalimanı 2 Ekim 2022'de açıldı (Fevzi Çakmak-Hastane, Yayalar-Şeyhli, Kurtköy, Sabiha Gökçen); `data/m4_uzatma.json` (`scripts/rayli_olustur.py`) T5 ve M5 uzatması gibi elle tanımlı besleme olarak eklenir, Tavşantepe'de aktarmayla bağlanır (kesintisiz sefer modellenmedi). Sıklık 10 dk, süreler hat ortalamasından (33,5 km / 52 dk); ilk/son sefer saatleri doğrulanmadı.
- **Yükleme:** `build_gtfs.py hepsi t5 m5x m4x` ve `aktarma` (T5 Eminönü ve Küçükpazar–Haliç, Eyüpsultan Teleferik gibi yakın duraklarla bağlanır).


## Raylı hat çizgileri (OpenStreetMap), #15

- **Neden:** metro, tramvay, füniküler ve Marmaray bacakları haritada durak sırasındaki düz çizgilerle (ya da Google yola oturtmasıyla) çiziliyordu; Marmaray'ın Boğaz tüneli düz görünüyordu. Otobüs/metrobüs için resmî İETT çizgisi zaten kullanılıyor.
- **Kaynak:** OpenStreetMap `route=subway|tram|light_rail|funicular|train` ilişkileri (Overpass API). Lisans ODbL: arayüzde "© OpenStreetMap contributors" atfı, resmî çizgili bir raylı bacak seçiliyken gösterilir.
- **Üretim (internetli yerel makine):** `python scripts/rayli_cizgi.py` -> `data/rayli_cizgiler.geojson` (birkaç yüz KB; **commit'lenir**, sunucu açılışta okur). Yollar uç uca zincirlenir, 60 m'den büyük kopukluk ayrı çizgi olur. Rapor, hat başına çizgi sayısı ve km'yi, tanınmayan ilişkileri listeler. Ham yanıtı saklamak için `--kaydet overpass.json`, saklanandan üretmek için `--girdi overpass.json`. Sunucuda `ROTA_RAYLI_CIZGILER` ile dosya yolu değiştirilebilir.
- **İndirme:** sorgu yalnızca şehir içi raylı türleri (`subway|tram|light_rail|funicular`) ve adında Marmaray geçen trenleri ister (YHT/bölgesel trenler çıkarıldı: ağır ve kullanılmıyor). Overpass yansıları sırayla denenir (sunucu başına 90 sn, 3 tur); ham yanıt `gtfs_data/overpass_rayli.json`'a saklanır, `python scripts/rayli_cizgi.py --girdi gtfs_data/overpass_rayli.json` ile yeniden indirmeden üretilir. 502/zaman aşımı normaldir (ortak sunucu): bir süre sonra tekrar deneyin.
- **Zincirleme:** ilişkideki yollar üye sırasından bağımsız, uç noktalarına göre birleştirilir (önce 3 m içindeki ortak düğümler, sonra 60 m içindeki kopukluklar, en yakın uç önce). Peron/durak/giriş-çıkış rolündeki üyeler (`platform`, `stop` ...) atlanır. Birleşemeyen kollar ayrı çizgi kalır.
- **Hattın farklı ilişkileri** (ör. M7: Yıldız–Mecidiyeköy ve Mecidiyeköy–Mahmutbey ayrı ilişkiler) ortak düğümden (3 m içi) tek çizgiye birleşir; karşı yön rayı (birkaç m yanda) birleşmez. Her çizginin **ters yönlü kopyası** da yüklenir (`cift_yon_ekle`): birleştirmede yön rastgele kalabilir, `dilimle` yalnızca ileri yönde kesit verir.
- **Dolambaç sınırı:** kesit, düz mesafenin 3 katı + 1,5 km'den uzunsa reddedilir (otobüste hatalı döngüleri önler); raylı hatlarda 5 kat (M11 Gayrettepe–Halkalı 69 km, kuş uçuşu 20 km). `rayli_hazirla` takma adları, ters kopyaları ve bu sınırı birlikte uygular.
- **Takma adlar:** feed'de M2A ve M3A var, OSM'de hattın tamamı M2 ve M3 altında; `app/routing/guzergah.py` `TAKMA_ADLAR` bunları bağlar (sunucu ve kapsam aracı).
- **Eşleme:** `ref` (M1A, M2, T1, T5, F1, TF1 ...) hat kısa adıyla birebir; adında "Marmaray" geçen ilişki "Marmaray". Hat adı planlayıcıdaki `route_short_name` ile aynı olmalı; eşleşmeyenler raporlanır.
- **Kullanım:** `app/routing/servis.py` dosyayı açılışta okur (`rayli_al()`); `app/plan_api.py` yalnızca raylı modlarda (metro, tram, rail, funicular) biniş→iniş kesitini `geometry: "resmi"` ile döndürür. Dosya yoksa davranış eskisi gibidir. `/api/plan/durum` `rayli_hat` sayısını gösterir.
- **Altın testler:** `tests/altin/ciftler.json` (12 çift, hafta içi 08:30). `python scripts/altin_kaydet.py` yerel grafla sonuçları `tests/altin/ornek.json`'a yazar; `pytest -m gercek_veri` yeni sonucu kayıtla karşılaştırır (en hızlı süre ±%15, kayıttaki en iyi hat dizisi ilk 5'te). Veri ya da algoritma bilinçli değiştiyse yeniden kaydedilir. Gerçek veri yoksa test atlanır, CI'da yalnızca karşılaştırma mantığı sınanır.
- **Kapsam ölçümü:** `python scripts/rayli_kapsam.py` her raylı örüntü için (ilk→son, ilk→orta, orta→son) çizgi dosyasının kesit verip vermediğini ve hat adı uyuşmazlığını hat bazında listeler. Parçalı çizgiler (T4, T5, M4, M5, T6 gibi çok parçalı çıkanlar) ve adı uyuşmayan hatlar burada görünür; bunlar haritada eski düz çizgiye düşer (güvenli). Başarısız her kesit için nedeni yazar: durak çizgiden uzak (200 m eşiği), iki durak ayrı parçalarda (çizgi kopuk) ya da yön/uzunluk reddi. `rayli_cizgi.py` ayrıca birleşemeyen ilişkileri ve parçalar arası en yakın uç mesafesini raporlar (gerçek kopukluk mu, eşik mi görmek için).
- **Bilinen eksik:** M3A'nın üç durağı (İkitelli Sanayi, Ziya Gökalp Mah., Olimpiyat) feed'de OSM M3 çizgisinden 1–2,5 km uzak (veri uyuşmazlığı); bu kesitler düz çizgi kalır. Yerel ölçüm: kapsam %93 (110/118), M3A ve M11 tam hat dışında hepsi %100.
- **Vapur çizgileri (P1)** bu iş kapsamında değil: iskeleler arası deniz çizgisi için OSM `route=ferry` ilişkileri güvenilir değil; düz çizgi kalır.

## Resmî tatil takvimi (#47)
- `data/tatiller.json`: yıl bazlı resmî tatil günleri (şu an 2026 ve 2027), kaynak ve doğrulama notu dosyanın içinde. Sabit tatiller 2429 sayılı kanundan; Ramazan Bayramı 2026-03-20 ve 2027-03-09
  (tr.wikipedia.org "Ramazan Bayramı"), Kurban Bayramı 2026-05-27 ve 2027-05-16 (Hicri takvim dönüşümü, 10 Zilhicce; aynı yöntem Ramazan 2026/2027 ve Kurban 2026'yı doğru verdi).
  **Dinî bayram tarihleri Diyanet takvimi/Cumhurbaşkanlığı kararı kesinleşince doğrulanmalı**; idari izin ve köprü günleri (9 günlük tatil kararları) ve arife (yarım gün) dahil değil.
- **Uygulama:** `app/tatil.py` `servis_gunu(tarih)`: hafta içi (Pzt-Cuma) bir resmî tatil 6 (Pazar) döner; Cumartesi tatili Cumartesi, Pazar Pazar kalır. Planlayıcı (`/api/plan`, kalkışa ve varışa göre), durak sayfası ve
  "yaklaşan" bunu kullanır; yani tatil günlerinde İETT, Metro, Marmaray, vapur dahil tüm tarifeler Pazar tarifesine döner.
- **Yıllık bakım:** yeni yılın tatilleri `tatiller.json`'a eklenmezse o yıl tatiller sessizce yok sayılır; `/health` `tatil_takvimi` bugünün yılı kapsam dışıysa `eski` der (Aralık'ta bir sonraki yılı ekleyin).

## İETT ara durak saatlerinin doldurulması (#115)
`stop_times`'ta saati boş duraklar graf kurulurken (`app/routing/graph.py`, `_saatleri_tamamla`) doldurulur. Eski kural durak SIRASINA göre eşit
aralıktı; durak aralıkları eşit olmayan hatlarda (uzun ekspres kesim + sık şehir içi duraklar) imkânsız hızlar üretiyordu (ör. 145T SİTELER → TOPKAPI
20,65 km, 2,9 dk). Yeni kural: bilinen iki saat arasındaki duraklar, yol boyu (ardışık kuş uçuşu toplamı) mesafe oranıyla doldurulur; mesafe sıfırsa
eski kural. Bilinen saatler değişmez. Sınır: araç aralıkta sabit hızlı sayılır (duraklama ve trafik bilinmez). Graf `SURUM` 2'ye çıktı: eski `graf.pkl` kullanılmaz,
yeniden üretilmelidir (`scripts/build_gtfs.py rota ...`).

Etkiyi ölçmek için: `python scripts/hat_saatleri.py --tara` (tüm örüntülerin ilk seferinde 80 km/s üstü aralıkları sayar, en kötü hatları listeler).

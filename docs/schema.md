# Çok modlu toplu taşıma şeması (`gtfs_*` tabloları)

Aktarmalı rota planlayıcının (Faz 2) kullanacağı veri modeli. GTFS'e dayanır, ama bu projenin
veri sorunlarına (docs/veri-kaynaklari.md) göre uyarlanmıştır. Kod: `app/gtfs/`.

**Mevcut canlı takip tabloları (`hatlar`, `duraklar`, `otobusler`, `guzergah_noktalari`) AYNEN
kalır**; yeni tablolar yanlarına eklenir (`gtfs_` öneki) ve uygulama açılırken oluşur.

## Temel kararlar
1. **Kaynak önekli kimlikler.** Her kimliğin başına besleme kimliği eklenir: `iett:292235`,
   `ibb:292235`. Farklı kurumların beslemelerinde aynı ham kimlik çakışabildiği için.
2. **Besleme (`feed_id`) her tabloda.** Bir besleme tekrar yüklenirse yalnızca o beslemenin kayıtları
   silinip yeniden eklenir; diğerleri etkilenmez.
3. **Saatler saniye olarak** (gece yarısından beri): `25:20:00` = 91200. 24 saati aşabilir; gece
   yarısından sonraki seferler bir önceki günün hizmeti sayılır.
4. **Mod hesaplanır.** `route_type` kaynakta güvenilmez (Marmaray `1`, minibüs `9`), bu yüzden
   `gtfs_route.mode` ayrıca hesaplanır; ham değer `route_type`'ta korunur.
5. **Takvim tarihleri yok sayılır.** Çoğu hizmetin `end_date`'i 31.12.2024. Planlama yalnızca haftanın
   günlerine bakar. Hiçbir günü işaretli olmayan hizmetler hiç çalışmaz.
6. **Aralıklı seferler ham saklanır** (`gtfs_frequency`); gerçek seferlere açma planlama aşamasında
   yapılır (`app/gtfs/rules.py`).

## Tablolar
| Tablo | Anahtar | Önemli sütunlar |
|---|---|---|
| `gtfs_feed` | `id` | `name`, `data_date` (verinin kendi tarihi), `source_note`, `imported_at` |
| `gtfs_agency` | `id` | `feed_id`, `name`, `url`, `timezone` |
| `gtfs_stop` | `id` | `feed_id`, `code`, `name`, `lat`, `lon`, `location_type` (0 durak, 1 istasyon), `parent_station`, `wheelchair_boarding` |
| `gtfs_route` | `id` | `feed_id`, `agency_id`, `short_name`, `long_name`, `route_type` (ham), **`mode`** |
| `gtfs_calendar` | `service_id` | `monday`…`sunday` (bool), `start_date`, `end_date` (ham) |
| `gtfs_calendar_date` | `service_id`, `date` | `exception_type` (1 eklendi, 2 kaldırıldı); mevcut beslemelerde boş |
| `gtfs_trip` | `id` | `feed_id`, `route_id`, `service_id`, `headsign`, `direction_id`, `shape_id`, `wheelchair_accessible` |
| `gtfs_stop_time` | `trip_id`, `stop_sequence` | `stop_id`, `arrival_secs`, `departure_secs`, `pickup_type`, `drop_off_type` |
| `gtfs_frequency` | `id` | `trip_id`, `start_secs`, `end_secs`, `headway_secs`, `exact_times` |
| `gtfs_transfer` | `id` | `from_stop_id`, `to_stop_id`, `transfer_type`, `min_transfer_secs`, `source` (feed/manual/auto) |

İlişkiler: `route → agency`, `trip → route`, `stop_time → trip, stop`, `frequency → trip`,
`transfer → stop`. `trip.service_id` bilerek yabancı anahtar DEĞİL (bazı beslemelerde takvimde
olmayan hizmet kimlikleri var).

**Büyüklük uyarısı:** `gtfs_stop_time` en büyük tablodur (İETT için yaklaşık bir milyon satır,
indeksleriyle yüzlerce MB olabilir). Neon ücretsiz planında yer sınırı var; #7'de İETT
`stop_times`'ın veritabanına mı yoksa yalnızca derlenmiş graf dosyasına mı yükleneceği
ölçülerek karar verilecek.

## Modlar (`gtfs_route.mode`)
`bus`, `metrobus`, `minibus`, `taxi`, `metro`, `tram`, `funicular`, `cable_car`, `rail`, `ferry`, `other`.

Belirleme sırası (`app/gtfs/modes.py`): hat adı kuralları (ör. metrobüs hat kodları) → kurum kuralları
(ör. TCDD → `rail`) → `route_type` (standart + genişletilmiş GTFS numaraları ve 9 = minibüs, 10 = taksi
dolmuş).

## Besleme ayarları (`app/gtfs/feeds.py`)
`FeedConfig`: besleme kimliği, bozuk kodlama düzeltmesi, mod kuralları, dışarıda bırakılacak modlar ve
hatlar. Hazır ayarlar: `IETT` (otobüs + metrobüs) ve `IBB_MULTIMODAL` (metro, tramvay, füniküler,
vapur, Marmaray portal verisi; minibüs/taksi/tipsiz hatlar ve turistik vapurlar elenir).

## Okuma ve yükleme
```python
from app.db import SessionLocal
from app.gtfs.feeds import IBB_MULTIMODAL
from app.gtfs.loader import load_feed

with SessionLocal() as oturum:
    ozet = load_feed(oturum, "gtfs_data/multimodal", IBB_MULTIMODAL)   # sayım özeti döner
```
- Okuyucu (`app/gtfs/reader.py`) kodlamayı (UTF-8 / Windows-1254) ve ayracı (`,` / `;`) kendisi algılar;
  bozuk koordinatları ve 24 saati aşan saatleri çözer.
- Zorunlu dosyalar: `routes`, `trips`, `stops`, `stop_times`. İsteğe bağlı: `agency`, `calendar`,
  `calendar_dates`, `frequencies`, `transfers`.
- Yalnızca yüklenen seferlerin kullandığı duraklar (ve üst istasyonları) yüklenir. Geçersiz
  koordinatlı duraklar ve onlara ait saat satırları atlanır; sayıları özette görünür.
- Tüm yükleme tek işlemde yapılır; hata olursa hiçbir şey değişmez.

## Derleme betiği (`scripts/build_gtfs.py`)
Portal bulut sunucularından açılmadığı için **yerel makinede**, proje kök klasöründen çalıştırılır:
```bash
python scripts/build_gtfs.py indir iett ibb                                  # gtfs_data/ altına indir
python scripts/build_gtfs.py yukle iett ibb --hedef sqlite:///gtfs_data/gtfs.db
python scripts/build_gtfs.py rapor iett ibb --hedef sqlite:///gtfs_data/gtfs.db
python scripts/build_gtfs.py hepsi iett ibb --hedef sqlite:///gtfs_data/gtfs.db   # üçü birden
```
- Beslemeler: `iett` (otobüs + metrobüs, `gtfs_data/iett`), `ibb` (çok modlu: metro, tramvay, füniküler; 2019 vapurları yüklenmez;
  `gtfs_data/multimodal`), `marmaray` (elle tanımlı, aşağıya bakın), `vapur` (Şehir Hatları kış tarifesi, elle
  tanımlı: `data/vapur.json`, `app/gtfs/vapur.py`).
- İndirme, portalın CKAN API'siyle (`package_show`) dosya adreslerini bulur; adresler koda yazılı değildir.
  Aynı dosya hem CSV hem ZIP ise **ZIP tercih edilir** ve içinden CSV açılır (İETT `stop_times.csv` kırpılmış).
  Boyutu portalla aynı olan dosyalar atlanır; kesilen indirmeler tekrar denenir.
- **`--hedef` verilmezse** `.env`'deki `DATABASE_URL` (Neon) kullanılır ve **`--evet`** istenir.
  İETT durak saatleri çok büyüktür; önce yerel SQLite dosyasına yükleyip `rapor`daki `Boyut:` satırına bakın.
- Yükleme, besleme başına bir sayım özeti basar: `route`, `route_excluded`, `trip`, `stop`,
  `stop_invalid_coordinates` (koordinatı bozuk), `stop_not_found` (`stops`'ta olmayan), `stop_time`,
  `stop_time_duplicate` (aynı sefer/sıra tekrarı, atlanır), `stop_time_unknown_stop`, `frequency`.
- `stop_times.csv` tam olarak 1.048.575 veri satırıysa (Excel sınırı) dosya kırpılmış sayılır ve yükleme reddedilir.
- `rapor`: mod bazında hat/sefer sayıları, günsüz hizmetler, durak saati olmayan seferler, **isim kalitesi
  kontrolü** (düzeltilmemiş bozuk kodlama izi taşıyan durak/hat adları: `Å Ã Ä Â`, C1 kontrol karakterleri, `U+FFFD`)
  ve (Postgres'te tablo bazında, SQLite'ta dosya) boyut.
- **Çıktı biçimi kararı:** ayrı bir `graph.pkl` yerine veritabanı (SQLite dosyası ya da Neon) kullanılır;
  rota motoru (#12) bellek içi yapıları açılışta bu tablolardan kurar.

**Ölçek denemesi** (gerçek İETT `routes/stops/trips` dosyalarının eski sürümü + sentetik `stop_times`):
9261 hat, 135.144 sefer, 15.387 durak, 405.432 durak saati yaklaşık **10 sn** ve **60 MB** SQLite dosyası
(durak saati başına kabaca 100 bayt).

**Gerçek ölçüm** (tam İETT verisi, `stop_times.zip`'ten, 18 Kasım 2026, yerel SQLite):
| | |
|---|---|
| Hat / sefer / durak | 9.261 / 135.144 / 14.021 |
| **Durak saati** | **6.143.249** (45 tekrarlı satır atlandı) |
| Atlanan | 13 hat (route_type boş, bozuk satırlar); bozuk koordinat 0; `stops`'ta olmayan durak 0 |
| Modlar (hat) | bus 9.148, metrobus 113 (10 hat adı, yön/varyantlarıyla); sefer: bus 120.224, metrobus 14.920 |
| **Dosya boyutu** | **568,6 MB** (durak saati başına ~93 bayt) |

**Sonuç:** Tam İETT `stop_times` **Neon ücretsiz planının 0,5 GB sınırına sığmaz** (yalnızca bu tablo bile
sınırın üstünde). Bu yüzden:
- Yükleme yerel SQLite dosyasına yapılır (`--hedef sqlite:///gtfs_data/gtfs.db`); dosya repoya girmez (`gtfs_data/`).
- Rota motoru (#12) verileri açılışta **belleğe** kurar; veritabanı yalnızca kaynaktır. Bellek için 6,1 milyon
  satır Python nesneleri yerine **sıkı diziler** (`array`/`numpy`) olarak tutulmalıdır (nesne olarak yüzlerce MB).
- Canlı sunucuya taşıma (barındırma) için seçenekler (#31): veriyi salt-okunur dosya olarak sunucuya koymak,
  durak saatlerini sefer başına sıkıştırılmış satırlarda saklamak ya da ücretli veritabanı planı.

## Elle tanımlı beslemeler (`app/gtfs/manual.py`, `data/marmaray.json`)
Veri portalda yoksa ya da eskiyse (Marmaray) çizelge **kurallardan** üretilir; seferler tek tek yazılmaz:
```json
{"id": "halkali_gebze", "hat": "ana", "yon": 0, "baslik": "Gebze", "nereden": "halkali", "nereye": "gebze",
 "seferler": [{"hizmet": "her_gun",
               "araliklar": [{"ilk": "05:58", "son": "22:58", "aralik_dk": 15},
                             {"ilk": "23:28", "son": "23:28", "aralik_dk": 30}]}]}
```
- `istasyonlar`: sıralı liste (`id`, `ad`, `enlem`, `boylam`, `ofset_sn` = ilk istasyondan itibaren saniye).
  Bir kalıp `nereden`–`nereye` arasındaki istasyonları kullanır; ters yönde süreler simetriktir.
- `hizmetler`: haftanın günleri (Pazartesi..Pazar için 0/1). 24:00 sonrası saatler (`25:28`) yazılabilir.
- `araliklar`: "ilk ... son ... her X dakikada bir". İlk ve son sefer tam korunur (bkz. `kalkis_pencereleri`).
- `saatler`: tek tek kalkış saatleri (`["06:13", "06:25", ..., "24:13"]`, artan; gece yarısından sonrası 24+). `araliklar` ile birlikte kullanılabilir; tarifesi düzensiz hatlar (T5, M5, M4) için.
- Üretim her kalıp × hizmet için **şablon sefer** (saatleri 00:00:00'dan başlar) ve `frequencies` satırları yazar;
  gerçek seferlere açma planlama aşamasında yapılır. Tanım yüklenmeden önce doğrulanır (tüm hatalar birlikte bildirilir).
- Komut: `python scripts/build_gtfs.py yukle marmaray --hedef sqlite:///gtfs_data/gtfs.db` (dosyalar `gtfs_data/marmaray/`
  altına üretilir, indirme yoktur).

## Hat özeti (`scripts/build_gtfs.py hatlar`)
```bash
python scripts/build_gtfs.py hatlar ibb marmaray --hedef sqlite:///gtfs_data/gtfs.db
python scripts/build_gtfs.py hatlar ibb --modlar metro tram --hedef sqlite:///gtfs_data/gtfs.db
```
Her hat için ilk durak → son durak, durak sayısı, yolculuk süresi (dk) ve sefer sayısı yazar; durak sırasını ve
süreleri gerçek hayatla (örn. M2 Yenikapı–Hacıosman) karşılaştırmak için kullanılır. Temsilci sefer, hattın en çok
durağı olan seferidir (eşitlikte gidiş yönü).

## Sefer saatleri analizi (`scripts/build_gtfs.py saatler`)
```bash
python scripts/build_gtfs.py saatler vapur --hedef sqlite:///gtfs_data/gtfs.db                            # vapur (varsayılan mod)
python scripts/build_gtfs.py saatler ibb --hat KDK-EMN KRK-KDK --hedef sqlite:///gtfs_data/gtfs.db   # seçili hatlar
```
Her hat için, **yön ve gün tipine göre** (Pzt-Cum, Cts-Paz, ...) sefer sayısı, ilk/son kalkış, en sık aralık
(ve payı) ve yolculuk süresi (ortanca, en az–en çok) yazar. Aralıklı (`frequencies`) tanımlar gerçek seferlere
açılarak sayılır. Elle tanım (Marmaray gibi) yazmadan önce mevcut tarifeyi görmek ve şüpheli süreleri bulmak içindir.

## Planlama kuralları (`app/gtfs/rules.py`)
- `expand_frequency_starts(start, end, headway)`: `[start, end)` penceresindeki sefer başlangıçları.
  Aralık pencereden uzunsa yalnızca pencere başında tek sefer çıkar.
- `expand_frequency_trips(şablon, pencereler)`: şablon seferi kaydırarak gerçek seferleri üretir;
  pencere uçlarında çift sefer olmaz.
- `service_runs_on_weekday(takvim, gün)`: haftanın günü (0=Pazartesi); tarih aralıkları yok sayılır.

## Henüz yapılmayanlar (sonraki issue'lar)
- Gerçek İETT/çok modlu verinin yüklenmesi ve derleme betiği: #7.
- Metro, tramvay, Marmaray, vapur verilerinin tamamlanması: #8, #9, #10.
- Aktarma noktaları ve elle aktarma tablosu: #11.
- `shapes` (güzergah çizgisi) tablosu: #15.

## Rota motoru (#12): `app/routing/`
- `graph.py`: veritabanından bellek-içi sefer grafı kurar (saf Python + `array('i')`; yeni bağımlılık yok).
  *Örüntü* = hat + durak dizisi + biniş/iniş kuralları; saatler sütun-majör dizilerde, `bisect` ile aranır.
  Seferler gün maskesiyle (bit 0 = Pazartesi) tutulur, sorgu günü sorgu anında uygulanır. Aralıklı (frequency)
  seferler yüklemede somut seferlere açılır. Günü olmayan hizmetler dışlanır. Boş ara saatler enterpole edilir.
  `graph.yukle(session, "gtfs_data/graf.pkl")`: pickle önbelleği; parmak izi (besleme yüklenme zamanları + aktarma
  kenarı sayısı) değişince yeniden kurar. İETT'li gerçek veride ilk kurulum dakikalar sürebilir, sonrası hızlıdır.
- `raptor.py`: RAPTOR; tur k = en çok k araç. Pareto sonuç (erken varış × aktarma). Yürüme aktarmaları (`gtfs_transfer`),
  araca binişte 60 sn pay (ilk biniş hariç), `izinli_modlar`, `max_aktarma`, biniş/iniş yasakları. Gece yarısını aşan
  seferler (25:20) ertesi günün sabahında -24 sa kaymasıyla yakalanır.
- `plan.py`: koordinattan koordinata (en erken varış bazen uzak bir durağa yürütür; bu yüzden yalnızca en yakın 3 durakla ikinci bir arama da yapılıp sonuçlar birleştirilir) (başlangıç/varışa ≤800 m erişim yürümesi, doğrudan yürüyüş seçeneği, tercih:
  `hizli` | `az_aktarma` | `az_yuruyus`).
- Bilinen sınırlar: yalnız ileri yönde (kalkış saatine göre) arama (`arrive_by` sonra); sorgu günü ile önceki günün
  gece seferleri dikkate alınır, ertesi günün sabah seferleri değil; resmî tatiller yok (#47); örüntü içinde "geçme"
  (overtaking) yoksayılır; canlı konum bilgisi yok (Faz 4).
- Deneme: `python scripts/build_gtfs.py rota --hedef sqlite:///gtfs_data/gtfs.db --nereden 40.9905,29.0200
  --nereye 41.0190,28.9790 --saat 08:00 --gun 0` (graf süresi ve sorgu süresi basılır).

### Seçenek sıralaması ve çeşitlilik (`app/routing/plan.py`)

- **Maliyet** (OpenTripPlanner yaklaşımı): `(varış − sorgu anı) + 480 sn × aktarma + 0,5 × yürüme sn`.
  `hizli` bu maliyete göre, `az_aktarma` (aktarma, maliyet), `az_yuruyus` (yürüme m, maliyet) sırasına göre dizilir.
- **Anlamsız aktarma elemesi:** fazladan aktarma varışı en az 300 sn öne almıyorsa seçenek elenir.
- **Yinelenen eleme:** aynı hat dizisine sahip seçeneklerden yalnızca en düşük maliyetlisi kalır.
- **Çeşitlilik:** en iyi seçeneğin ilk 2 hattı yasaklanarak (`raptor.ara(yasak_hatlar=…)`) ve +20 dk sonraki kalkışla
  ek koşular yapılır; ayrıca en yakın 3 durak ayrı denenir. `arrive_by` ikili aramasında çeşitlilik kapalıdır,
  yalnızca son koşuda açılır.

## `POST /api/plan` (#13)
Aktarmalı, çok modlu rota. Açılışta rota grafı **arka planda** yüklenir (`ROTA_GRAF_ONBELLEK`, varsayılan
`gtfs_data/graf.pkl`; `ROTA_GRAF_ARKA_PLAN=0` ile kapatılır); hazır olana dek 503 döner. `GET /api/plan/durum` hazır olup
olmadığını (durak/örüntü/sefer sayılarıyla) gösterir.

İstek (JSON):
```json
{"origin": {"lat": 40.9905, "lng": 29.02, "name": "Kadıköy"}, "dest": {"lat": 41.037, "lng": 28.985},
 "depart_at": "2026-11-23T08:30:00+03:00", "modes": ["metro", "ferry"], "max_transfers": 3, "max_walk_m": 800,
 "preference": "fastest", "max_results": 3}
```
- `lat/lng` İstanbul sınırları içinde olmalı (40.7-41.7 / 27.8-30.0), aksi halde 422.
- `depart_at`: ISO 8601; saat dilimi yoksa İstanbul saati (UTC+3); boşsa şimdi. `arrive_by`: bu saatte ya da öncesinde
  varan, EN GEÇ kalkışlı rotalar (kalkış ikili aramayla 1 dk çözünürlükle bulunur; en çok 4 saat öncesine bakar; yetişen yoksa
  `neden: yetismiyor`). İkisi birlikte verilemez (422).
- `modes`: `bus, metrobus, metro, tram, funicular, cable_car, rail, ferry` (boşsa hepsi). `preference`: `fastest` |
  `fewest_transfers` | `least_walking`. `max_transfers` 0-5, `max_walk_m` 100-2000, `max_results` 1-5.

Yanıt: `itineraries[]` → `departure_time`, `arrival_time`, `total_duration` (sn), `transfers`, `walk_distance` (m),
`legs[]`. Etap: `type` (`walk`|`transit`), `mode`, `from`/`to` (`name`, `lat`, `lng`, `stop_id`, `time`),
`duration` (sn), `polyline` (`[[enlem, boylam], ...]`: yürüme için düz çizgi, araç için resmî güzergâhtan kesit (otobüs/metrobüs: İETT; metro/tramvay/füniküler/Marmaray: OSM `data/rayli_cizgiler.geojson`) ya da durak dizisi), transit için `geometry` (`resmi` | `durak`), transit (otobüs/metrobüs) için isteğe bağlı `alerts[]` (İETT duyuruları, #28: `kind` `line`|`trip`, `message`, `recorded_at`, `stop`, `time`, `trip_match`; duyuru yoksa alan yok), transit için ek
olarak `route_short_name`, `route_long_name`, `route_id`, `trip_id`, `headsign`, `num_stops`; yürüme için `distance_m`.
Rota bulunamazsa 200 ve `itineraries: []` + `neden` (`baslangicta_durak_yok` | `varista_durak_yok` | `baglanti_yok`)
ve Türkçe `mesaj`. Mevcut `/api/en-yakin-durak` ve `/api/moovit` değişmedi.

## Canlı bilgi (`live`, #22)

"Şimdi" sorgularında (`depart_at` ve `arrive_by` yok) her yolculuğun **ilk otobüs bacağı** için `/api/plan` yanıtına `live` eklenir (`app/canli_plan.py`;
ilk bacak metro/vapur ise ya da zamanlı sorguda alan yoktur). Planlı sonuç 30 sn önbelleklenir, canlı bilgi her istekte güncel eklenir.

- `source`: `canli` (yetişilebilecek canlı araç bulundu) ya da `tarife` (canlı araç yok: `no_vehicle`; İETT yanıt vermedi: `service_down`).
- `canli`: `gate` (kapı no), `arrives_in_min` (araç durağa şimdiden kaç dk sonra gelir), `wait_min` (durağa vardıktan sonra bekleme),
  `delay_min` (tarifeye göre sapma, + geç). Yetişilemeyen (siz durağa varmadan geçecek) araçlar atlanır. Gecikme varsa `adjusted_arrival_time` (güncel varış).
- `better_option` / `better_gain_min`: gecikme ≥ 5 dk ya da bekleme ≥ 10 dk ise ve başka seçenek güncel varışla ≥ 5 dk erkense onun indeksi.
- **Sıralama canlıya göre değişmez** (sonuç "zıplamasın"). İETT aramaları paralel ve tek denemeli, toplam 4 sn bütçeli: servis yavaşsa plan beklemez, `tarife`ye döner.

## `GET /api/stops/search` ve `GET /api/stops/nearby` (#14)

Rota grafı bellekten; veritabanına gitmez. Aynı fiziksel istasyonun durakları (aynı Türkçe karakterden bağımsız ad, ≤400 m) tek satırda gruplanır.

- `search?q=&limit=`: `q` en az 3 harf; önek/sözcük başı eşleşmeleri önde; istasyon türleri (metro, tramvay, vapur, Marmaray, metrobüs) önde,
  yalnızca otobüs durakları en çok 5 satır. Satır: `name, lat, lng, stop_id, stop_ids[], modes[], routes[]` (en çok 12 hat, raylı/vapur önde).
- `nearby?lat=&lng=&radius_m=500&limit=20`: İstanbul sınırları içinde; `distance_m` ile mesafeye göre sıralı.
- Graf hazır değilse 503; hız sınırı dakikada 120 (#29).

## `GET /api/yaklasan` (canlı yaklaşan otobüsler)
`?bas=<biniş durağı kimliği>&bit=<iniş durağı kimliği>[&hatlar=401,345][&oncelik=401]`. Bu iki durak arasında (aynı örüntüde,
biniş önce) giden otobüs/metrobüs hatlarını ve her hat için İETT canlı araçlarının biniş durağına varış tahminini döner
(eski `/api/moovit` mantığı: rotaya izdüşüm, yön ayrımı, gerçek zamanlı hız). Yanıt: `binis`, `inis`, `hat_adlari` (tüm
hatlar), `hatlar[]` → `hat`, `mod`, `yon`, `sure_dk` (tarifede biniş-iniş), `araclar[]` (`kapi_no`, `dakika`, `mesafe_km`,
`hiz_kmh`, `yon`, `enlem`, `boylam`; yaklaşanlar, dakikaya göre), `tum_araclar[]` (hattın tüm canlı araçları, harita için),
`planli[]` (sıradaki planlı kalkışlar). `hatlar` verilmezse en çok 12 hat gelir. Rota grafı yoksa 503, durak yoksa 404.


# Arayüz (Faz 3)

`frontend/` Next.js 16 + React 19 + Tailwind 4. Tek sayfa, tek harita: **Rota planla** (`components/rota/`). Eski "Hat takibi"
ekranı kaldırıldı; canlı otobüs özelliği rota planlamanın içine ("Otobüsleri gör") taşındı.

## Çalıştırma
```
uvicorn main:app --reload --port 8000        # kök klasörde; rota grafı için gtfs_data/graf.pkl (build_gtfs.py rota ile üretilir)
cd frontend && npm run dev                   # http://localhost:3000
```
İki veritabanı: canlı otobüs takibi (eski hat/durak tabloları) `.env` içindeki `DATABASE_URL`'e (Neon) bakar; rota planlayıcının GTFS verisi
ise `GTFS_DATABASE_URL=sqlite:///gtfs_data/gtfs.db` ile ayrı bir yerden okunur (tam veri Neon'a sığmaz). Birini diğeriyle
DEĞİŞTİRMEYİN.

`frontend/.env.local`: `NEXT_PUBLIC_API_URL` (varsayılan http://localhost:8000) ve `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY`.
Google anahtarı geçersizse/Places kapalıysa yer arama kutuları düz girişe düşer (enlem,boylam yazılabilir) ve harita
yerine açıklayıcı bir mesaj görünür; rota listesi çalışmaya devam eder.

## Tasarım
- **Akılda kalan öğe: zaman şeridi.** Her seçenek, süresine orantılı renkli bir şerit (yürüme noktalı, hatlar kendi
  renginde); çubuğun toplam uzunluğu en uzun seçeneğe göredir. Detayda tren içindeki istasyon şeritleri gibi dikey hat şeması.
- **Renkler** (`app/globals.css`): Sis (zemin), Mürekkep (metin), Boğaz (vurgu), İskele (`#F59F0F`, Şehir Hatları
  tarife kitapçığından ölçülen turuncu; yalnız "şimdi/seçili"). Gündüz teması "Sis", gece teması "Liman".

  **Tema seçimi (#59):** başlıktaki açık / sistem / koyu seçici (`TemaSecici`, radyo grubu, ok tuşlarıyla gezilir). Seçim
  `localStorage` (`smarttransit-tema`) ve `<html data-theme="light|dark">` ile tutulur; "sistem"de öznitelik yoktur ve CSS
  `prefers-color-scheme`'i izler. `app/layout.tsx` içindeki satır içi betik öznitelik sayfa boyanmadan önce koyar (parlama
  olmaz), depolama erişilemezse sistem teması kalır. `lib/tema.ts` (`useTema`) seçimi, gerçekten uygulanan temayı ve
  `theme-color` meta etiketlerini yönetir. Harita stilleri `lib/haritaStili.ts` (`GUNDUZ_STILI` / `GECE_STILI`), temaya göre
  değişir. Rozet yazıları `--mod-*-on` belirteçleriyle her temada AA kontrastlıdır (metin çiftleri ≥4,5:1).
- **Yazı:** Bricolage Grotesque (başlık, süreler, marka) + Instrument Sans (arayüz), `latin-ext` ile Türkçe karakterler.
- Metro/tramvay hat renkleri yaklaşık işletme renkleridir (`lib/modes.ts`); eşleşmeyen hatlar mod rengini alır.
- Masaüstünde 26 rem sol panel, telefonda üç duruşlu sürüklenebilir alt çekmece (`Cekmece.tsx`).
- Erişilebilirlik: görünür klavye odağı, `radiogroup`/`aria-pressed`/`aria-expanded`, `aria-live` sonuç alanı,
  azaltılmış hareket desteği.

## Dosyalar
`lib/plan.ts` (API istemcisi, Türkçe hata çevirisi), `lib/modes.ts` (mod/hat renkleri), `lib/google.ts` (tek harita
yükleyici), `components/rota/*` (RotaPlanla, YerAlani, Kontroller, SecenekListesi, AdimAdim, RotaHaritasi, Cekmece).

## Harita çizimi
- Çizgiler ve işaretçiler `components/rota/RotaHaritasi.tsx` içinde **doğrudan Google Maps API'siyle** oluşturulur ve her
  değişiklikte (seçim, giriş, tema) temizlenir; yalnızca seçili seçeneğin rotası görünür.
- **Raylı bacaklar (#15):** `data/rayli_cizgiler.geojson` varsa metro/tramvay/füniküler/Marmaray bacakları da `geometry: "resmi"` ile OSM çizgisinden kesilir (Google yola oturtması atlanır); resmî raylı çizgi varken panel altında OSM atfı görünür. Ayrıntı: `docs/veri-kaynaklari.md`.
- **Otobüs/metrobüs bacakları için önce resmî güzergâh çizgisi:** backend `geometry: "resmi"` döndürürse (İETT GeoJSON'u,
  `python scripts/build_gtfs.py guzergah`) çizgi olduğu gibi çizilir. Yoksa:
- **Otobüs ve metrobüs bacakları yollara oturtulur (yedek):** durak sırası boyunca Google Directions (araç yolu). Uzun bacak (özellikle
  seyrek duraklı metrobüs) 8'er aralıklı parçalara bölünür; çok sapan ya da başarısız parça düz çizgi kalır, diğerleri yolu
  izler; sonuçlar bellekte önbelleklenir. Metro, tramvay,
  Marmaray ve vapur durak sırasıyla çizilir (ray/deniz yolunu yaklaşık izler).
- **Metro, tramvay, Marmaray ve füniküler** bacakları ray hattına oturtulur: Google toplu taşıma güzergâhının adım çizgileri
  (`TRANSIT`, uygun modlar) kullanılır; uçlar istasyondan 500 m'den uzaksa ya da çizgi çok uzunsa düz çizgi kalır. Vapur durak
  sırasıyla çizilir.
- Kalıcı çözüm GTFS `shapes` verisini yüklemektir (#15): Google kotası harcamaz ve resmî güzergâhı verir.

## Yer arama
Listeden seçmeden Enter'a basılırsa ya da alandan çıkılırsa yazılan metin Google'ın ilk önerisiyle çözülür
(`AutocompleteService` + `PlacesService`, Türkiye ve İstanbul öncelikli). `enlem, boylam` yazmak da çalışır.

## Otobüsleri gör (canlı yaklaşan otobüsler)
Seçili rotanın hemen üstünde **"Canlı otobüsler"** bölümü vardır (önceki "Hemen deneyin" örneklerinin yerine); rotadaki her
**İETT otobüsü bacağı** (metrobüs hariç) için bir satır ve "Otobüsleri gör" düğmesi içerir. Adım listesindeki bacak da aynı düğmeyi taşır ve
aynı paneli açar/kapar. Açılınca o bacağın biniş durağından iniş
durağına giden tüm hatlar çip olarak listelenir (**çoklu seçim** ve **Hepsi**); seçili hatların canlı araçları kapı
numarası ve biniş durağına kalan dakikayla sıralanır (10 sn'de bir yenilenir), tüm araçları haritada görünür (biniş durağına
yaklaşanlar turuncu halkalı). Aktarmalı rotada her otobüs bacağı kendi durağı için ayrı çalışır. Canlı araç yoksa planlı
kalkışlar gösterilir. Uç nokta: `GET /api/yaklasan` (docs/schema.md).

## Zaman ve filtre
- Zaman: **Şimdi**, **Kalkış** (şu saatte yola çıkmak istiyorum) ya da **Varış** (en geç şu saatte varmak istiyorum;
  `arrive_by`, en geç uygun kalkışı 1 dk çözünürlükle bulur).
- **Ulaşım türleri** açılır bölümü: rotada kullanmak istemediğiniz türlerin işaretini kaldırırsınız; kapalı türler hiç
  önerilmez.


## Kayıtlı yerler: Eve / İşe / favoriler / son aramalar (#24)

- Yalnızca kullanıcının cihazında (`localStorage`, anahtar `smarttransit-yerler`); hesap ve sunucu kaydı yok. Depolama yazılamıyorsa
  (gizli pencere, engelli çerez) kaydetme düğmeleri gizlenir, uygulama aynen çalışır.
- Yer alanı **boşken** odaklanınca liste açılır (Eve, İşe, favoriler, son aramalar); bir satıra dokunmak alanı doldurur. Her kayıtta
  silme düğmesi, "Son aramalar"da "Temizle", altta "Kayıtlı yerleri sil" ve "Yalnızca bu cihazda saklanır" notu var. Yazmaya başlayınca
  Google önerileri devreye girer, liste kapanır.
- Bir yer seçilince alanın yanındaki yer imi düğmesi menü açar: Eve / İşe olarak kaydet, favorilere ekle ya da çıkar (klavye: ok
  tuşları, Esc).
- Rota bulununca iki uç nokta son aramalara eklenir (en çok 5, aynı yer tekilleşir; "Konumum" eklenmez). Favoriler en çok 20.
- "Eve git" / "İşe git" kısayolları (kayıt varsa): varışı doldurur; başlangıç boşsa konumunuzu alır.
- Mantık `lib/yerlerMantik.ts` (saf, depolamasız) ve testi `lib/yerlerMantik.test.ts` (`npm test`, Node'un yerleşik test koşucusu); React
  bağlayıcısı `lib/yerler.ts`. Bozuk ya da İstanbul dışı kayıtlar okunurken atılır.


## Paylaşılabilir rota bağlantısı ve PWA (#27)

- **Bağlantı:** tamamlanmış arama (iki yer seçili) adres çubuğuna yazılır: `/?from=41.03700,28.98500&fn=Taksim&to=...&tn=...&t=k&d=2026-11-24T10:00&tercih=az_aktarma&modlar=metro,bus&yurume=1200`.
  Varsayılan değerler yazılmaz; "Şimdi" ise zaman parametresi yoktur. Yeni nereden/nereye geçmişe yeni kayıt ekler (geri/ileri tuşu önceki
  aramaya döner), seçenek değişiklikleri aynı kaydı günceller. Geçersiz/İstanbul dışı parametreler sessizce yok sayılır. Mantık: `lib/baglanti.ts`
  (saf, `lib/baglanti.test.ts`).
- **Konum gizliliği:** başlangıç "Konumum" ise bağlantıya yazılmaz; paylaşım sonrası "Konumunuz eklenmedi" notu gösterilir.
- **"Rotayı paylaş" düğmesi** (sonuç başlığında): Web Share API varsa sistem paylaşım menüsü, yoksa bağlantı panoya kopyalanır.
- **PWA:** `app/manifest.ts` (standalone, simgeler `public/icon-*.png`, maskable simge, `app/apple-icon.png`, `app/icon.svg`). Simge, uygulamadaki
  başlangıç (halka) ve varış (turuncu kare) işaretçisinin devamıdır. Servis çalışanı `public/sw.js` yalnızca üretim sürümünde kaydedilir
  (`PwaKayit`): uygulama kabuğu ve `_next/static` önbelleği, ağ yoksa kabuk ya da `public/cevrimdisi.html`. **API istekleri asla
  önbelleğe alınmaz** (rota ve canlı veri sunucuda; bayat veri gösterilmesin). `next.config.ts` `sw.js` için önbelleksiz başlık verir.
- Yayın adresi (A2) belli olunca `start_url`/`scope` ve (isteğe bağlı) paylaşım önizlemesi (OG görseli, P2) ayarlanır.


## Durak sayfası ve "Yakınımdaki duraklar" (#23)

- **Sayfa:** `/durak/<stop_id>` (kimlik adres çubuğunda kodlu). Başlık (durak adı, ulaşım türleri), favori yıldızı (#24), "Buradan git" / "Buraya git"
  (plan formunu doldurur), duraktan kalkan hatlar: rozet, yön ("X yönü"), büyük sayı = canlı kalan dakika (otobüs, "canlı" noktasıyla) ya da
  sıradaki planlı kalkış; altta sonraki tarife saatleri. 15 sn'de bir yenilenir (görünür sekmede). İETT erişilemiyorsa not düşer ve
  planlı kalkışlar gösterilir. "N hat daha göster" ile liste 12'den 30'a kadar genişler.
- **Arka uç:** `GET /api/stops/{stop_id}/departures?limit=` (`app/durak_api.py`). Aynı istasyonun kardeş durakları (aynı ad, ≤400 m) birleşir; (hat, yön)
  başına en çok seferli örüntü; bugünkü seferi bitmiş hatlar listelenmez; sıralama canlı ya da planlı kalan dakikaya göre. Canlı veri yalnızca
  otobüste ve kalkışı en yakın ilk 6 hat için aranır (İETT SOAP çağrı sayısı sınırlı; 15 sn önbellek). Hız sınırı dakikada 30.
- **Yakınımdaki duraklar:** ana ekranda (rota yokken) düğme; konum yalnızca düğmeye basınca istenir. `GET /api/stops/nearby` (varsayılan **600 m**,
  seçenekler 300 m / 600 m / 1 km, en çok 12 durak). **Haritada** (`YakinKatman`): konumunuz Google Haritalar'daki gibi beyaz halkalı mavi nokta
  (konum doğruluğu 25-400 m ise açık mavi doğruluk çemberiyle), arama yarıçapı kesikli daire (kapsama alanı), duraklar ulaşım türü renginde
  noktalar ve adlarıyla (22 karakterden uzun adlar kısaltılır; etiket `.harita-etiket`, zemin rengiyle halkalı). Listeden bir durağı ya da haritada
  işaretçisini seçince konumunuzdan o durağa **noktalı yürüyüş yolu** çizilir (Google yürüyüş rotası; alınamazsa düz noktalı çizgi), durak
  turuncu halkayla vurgulanır, satır açılır: "Kalkışlar ve canlı otobüsler" (durak sayfası) ve "Buraya git". Satırlarda mesafe ve yaklaşık yürüyüş süresi
  (kuş uçuşu × 1,3 / 4,8 km/s). "Haritadan kaldır" katmanı temizler; rota arayınca katman gizlenir.


## Yürüyüş yollarının sokaklara oturtulması
- Planlayıcı yürüyüş etaplarını düz çizgiyle verir (kuş uçuşu × 1,3 ile süre/mesafe tahmini); düz çizgi binaların içinden geçer. Haritada **yürüyüş
  etapları** (başlangıç→durak, aktarma, durak→varış) ve **"Yakınımdaki duraklar"daki yürüyüş yolu** Google Haritalar yürüyüş rotasıyla
  (`DirectionsService`, `WALKING`) sokak/kaldırım üzerine oturtulur (`lib/yurume.ts`); noktalı çizgi stili aynı kalır. Alınamazsa düz çizgi kalır.
- Güvenlik süzgeci (`lib/yurumeMantik.ts`, node testli): 40 m'den kısa yürüyüşler (istasyon içi aktarma) için yol aranmaz; Google yolu kuş uçuşundan
  kısa (<%80) ya da 3 katı + 300 m'den uzunsa güvenilmez sayılır ve uygulanmaz. Sonuç (uç noktaya göre) önbelleklenir, hata da önbelleklenir (kota).
- Adım listesinde yürüyüş etabının altında "Sokaklardan yaklaşık 300 m, 4 dk" görünür; gerçek süre planlananın %30 ve 1 dk'dan fazla üstündeyse kırmızı ve
  "(planlanandan uzun, erken çıkın)" uyarısı. **Bu yalnızca bilgidir**: rota hesabı ve saatler sunucuda hâlâ kuş uçuşu × 1,3 varsayımıyla yapılır. Planlayıcının
  gerçek yaya ağını kullanması (OpenStreetMap + yaya yönlendirme motoru) ayrı, büyük bir iştir.


## Rota kartında canlı bilgi (#22)
- "Şimdi" sorgularında ilk otobüs bacağı için kartta bir satır: **Canlı:** "401, Durak A durağına yaklaşık 12 dk sonra gelir; 7 dk beklersiniz", altında
  "Tarifeden 8 dk geç (kırmızı) / erken / uygun" ve gecikme varsa "Güncel varış 19:33". Canlı araç yoksa ya da İETT alınamıyorsa soluk "tarifeye göre" notu.
- Başka seçenek canlı gecikmeye rağmen ≥ 5 dk erken varıyorsa kartta "2. seçenek yaklaşık 6 dk daha erken varır" uyarısı. Sıralama değişmez.
- Sonuç başlığında "Canlı bilgi 19:14 itibarıyla · Yenile" (planı yeniden ister, canlı bilgi güncellenir).

## Dil (Türkçe / English) ve erişilebilirlik (#21, #20)

**Dil seçici:** başlıktaki TR | EN düğmesi (radyo grubu, ok tuşlarıyla gezilir; durak sayfasında da var). Seçim `localStorage`'da (`smarttransit-dil`) saklanır, depolama yoksa oturum boyunca bellekte kalır; `<html lang>` buna göre güncellenir. Varsayılan Türkçedir ve tarayıcı diline göre kendiliğinden değişmez (seçim kullanıcıya aittir). Adres yapısı değişmez: paylaşılan bağlantılar, PWA ve durak sayfası aynı adreste kalır.

**Metinler:** `frontend/lib/i18n/tr.ts` ve `en.ts`. Yapı birebir aynıdır (`en: Mesajlar` türü ve `i18n.test.ts` zorunlu kılar). Değişkenli metinler işlevdir (çoğul ve sözcük sırası dile göre işlevin içinde çözülür). Bileşenlerde `const { t, dil, b } = useDil()`; React dışı kod (ağ hataları) `mesajlar()` kullanır. Yeni bir metin eklerken önce `tr.ts`'ye, sonra `en.ts`'ye yazın; ikisinden biri eksikse `tsc` ve test kırılır. Süre, mesafe ve ondalık biçimleri `lib/format.ts` (`sureMetni(sn, dil)`, `mesafeMetni(m, dil)`): "42 dk" / "42 min", "1,2 km" / "1.2 km".

**Çevrilmeyenler (bilinçli):** durak, hat ve yer adları (veri); sunucunun serbest metinli hata mesajları (yalnızca "rota yok" nedenleri `neden` kodundan çevrilir, bilinmeyen kod için sunucu mesajı gösterilir); Google yer önerileri (Haritalar betiği sayfa yüklenirken Türkçe yüklenir); `manifest`, sayfa meta başlığı ve çevrimdışı sayfası; `/karsilastir` (geliştirici aracı).

**Erişilebilirlik denetimi:** axe-core (WCAG 2.1 A/AA + best-practice) 8 ekran durumunda (boş, sonuç, ulaşım türleri açık, kayıtlı yerler listesi, yakın duraklar, hata, "rota yok", durak sayfası) × (TR açık tema 420 px, EN koyu tema 1280 px) taranır: 0 ihlal. Lighthouse erişilebilirlik 100 (ana sayfa ve durak sayfası, mobil ve masaüstü). 320 ve 390 px'te yatay taşma yok; Tab ile gezerken her durakta görünür odak halkası var. Denetimde bulunan tek ihlal düzeltildi: açık temada üçüncül yazı (`--murekkep-3`) `--sis` zemininde 4,44:1 idi, 4,7:1 yapıldı. Önceki işler: açık/koyu tema ve sistem tercihi, `prefers-reduced-motion`, alt çekmece, `aria-*` ve ok tuşuyla gezilen radyo grupları.
- **Teleferik (30.11.2026):** Ulaşım türleri seçicisinden kaldırıldı. Plan isteği her zaman açık mod listesi gönderir (tümü açıkken bile), bu yüzden rota teleferik bacağı önermez; eski bağlantılardaki `cable_car` yok sayılır. Durak sayfaları ve haritadaki durak rozetleri teleferik durağını göstermeye devam eder.

## Hizmet uyarıları (#28)
- **Kaynak:** İETT Duyurular servisi (`GetDuyurular_json`, İETT Web Servis Kullanım Dokümanı v1.5 5.1). Gerçek yanıt: `HATKODU`, `HAT`, `TIP` (`Günlük` = güzergah/durak değişikliği, `Sefer` = tek bir seferin iptali), `GUNCELLEME_SAATI` (`Kayit Saati: 16:07`, yalnız saat: bugüne ait), `MESAJ` (büyük harf, Türkçe karakterler bozuk gelebilir: olduğu gibi gösterilir).
- **Backend (`app/duyurular.py`):** önbellek arka plan iş parçacığında yenilenir (başarıda 5 dk, hatada 1 dk), istek yolunda ağ çağrısı yoktur; servis düşerse eldeki veri (en çok 1 saat) kullanılır, hiç yoksa duyuru gösterilmez. `/api/plan` otobüs/metrobüs etabına `alerts` ekler: `line` (güzergah duyurusu), `trip` (sefer iptali; `trip_match`: duyurudaki durak adı seferin İLK durağıyla ve kalkış saati ±1 dk eşleşirse). `/health` `iett_duyurular`.
- **Arayüz:** seçenek kartında rozet ("Sefer iptal" kırmızı; "N duyuru" amber; yalnız başka seferlerin iptali varsa rozet yok), adım listesinde etabın altında açılır duyuru kutusu (`<details>`, eşleşen sefer iptali varsa açık): mesaj metni, İETT kayıt saati ve kaynak; aynı uçtan (ilk durak) kalkan diğer seferlerin iptalleri saate en yakın 5 tanesi durak ve saatle listelenir (ters uç ve durağı ayrıştırılamayan duyurular gösterilmez). Duyurular yalnız İETT hatları (otobüs, metrobüs) içindir; sıralamaya etkisi yoktur.
- **Bilinen sınırlar:** Duyuru metni ayrıştırılamayan sefer iptalleri (`stop`/`time` boş) yalnız bilgi olarak sayılır. Servis tarihsiz olduğundan duyuru "bugün"e ait kabul edilir; başka güne ait planlarda da gösterilir.

# SmartTransit

**İstanbul'da nasıl giderim?** Metro, tramvay, Marmaray, vapur, metrobüs ve otobüsü tek aramada birleştiren, aktarmalı rota planlayıcı.

[![CI](https://github.com/BerkayToluc/smart-transit/actions/workflows/ci.yml/badge.svg)](https://github.com/BerkayToluc/smart-transit/actions/workflows/ci.yml)

**Canlı demo:** <https://smart-transit-alpha.vercel.app>

> **English:** SmartTransit is a multimodal journey planner for Istanbul (bus, metrobus, metro, tram, funicular, Marmaray, ferry).
> It runs its own RAPTOR-based router in Python (FastAPI) over official timetable data, with a Next.js / React front end.
> Live bus positions work locally but are disabled in the hosted demo, because the Istanbul open-data API does not accept connections from foreign cloud IPs.

---

## Neler yapıyor

- **Aktarmalı rota planlama:** altı ulaşım modunu birleştirir. Başlangıç ve varış noktası, kalkış ya da varış saati, "en hızlı / az aktarma / az yürüme" tercihleri.
- **Zaman şeridi:** her seçenek, süresine orantılı renkli bir şerit olarak gösterilir. Hangi seçeneğin daha kısa olduğu bir bakışta anlaşılır.
- **Adım adım yol tarifi:** hangi duraktan binileceği, kaç durak gidileceği, nerede inileceği, yürüme süreleri.
- **Gerçekçi aktarmalar:** durakları ve istasyonları birbirine bağlayan yürüme kenarları (Yenikapı, Üsküdar, Kadıköy, Sirkeci, Karaköy ve diğerleri).
- **Resmî tatil takvimi:** hafta içine denk gelen resmî tatillerde Pazar tarifesi uygulanır.
- **Durak sayfası ve yaklaşan seferler:** bir durağa uğrayan hatlar ve bir sonraki kalkışlar.
- **Hat duyuruları (İETT):** güzergah değişikliği ve sefer iptali uyarıları, ilgili seçenekte rozet ve açılır kutu olarak görünür.
- **Arayüz:** Türkçe/İngilizce, açık/koyu tema, telefonda sürüklenebilir alt çekmece, ana ekrana eklenebilir uygulama (PWA), klavye ile gezinme.

## Canlı otobüs bilgisi hakkında

İETT'nin canlı araç konumu servisiyle çalışan bir katman vardır: otobüslerin haritada anlık konumu, durağa kaç dakika kaldığı ve tarifeye göre gecikme.

- **Yerelde (Türkiye IP'sinden) çalışır.**
- **Yayındaki demoda kapalıdır.** `api.ibb.gov.tr` yurt dışı bulut sunucularından (Google Cloud ve AWS'den denendi) bağlantı kabul etmiyor. Bu durumda uygulama tarifeye düşer. Servis erişilemez olunca bir **devre kesici** (`app/live.py`) 10 dakika boyunca İBB'ye istek atmayı bırakır, böylece rota hesaplaması beklemez.
- İETT canlı servisi saatte 100 isteğe sınırlıdır (servis dokümanı); yoğun kullanımda sunucu tarafında önbellek ve hata bekleme süreleri bunu gözetir.

## Veri kaynakları ve doğruluk

Gösterilen saatler **planlı tarifedir**, anlık gerçekleşen sefer değildir. Veriler resmî kaynaklardan gelir:

| Mod | Kaynak | Not |
|---|---|---|
| Otobüs, metrobüs | İBB Açık Veri Portalı, İETT GTFS (Nisan 2026) | Ana kaynak; 150 binin üzerinde sefer |
| Metro, tramvay, füniküler | İBB Açık Veri Portalı (Metro İstanbul beslemesi) | Eski bir besleme; sıklık bazlı |
| T5, M5 (Sultanbeyli), M4 (Sabiha Gökçen) | Metro İstanbul resmî tarifeleri (elle tanımlı) | Hafta içi saatler tarifeden; hafta sonu yaklaşık |
| M11 | Elle tanımlı | Sıklık ve süreler yaklaşıktır |
| Marmaray | TCDD resmî tarifesi (Mayıs 2026) | Elle tanımlı |
| Vapur | Şehir Hatları 2026-2027 kış tarifesi | Elle tanımlı; yalnızca Şehir Hatları |
| Hat çizgileri | İETT güzergah verisi, OpenStreetMap | Raylı çizgiler OSM'den |
| Resmî tatiller | Resmî takvim | 2026 ve 2027 |

**Bilinen sınırlar (dürüstçe):**

- Veri bir anlık görüntüdür. İETT'nin sonradan yaptığı tarife değişiklikleri yansımayabilir.
- İETT'nin GTFS beslemesinde bazı hatlarda yalnızca uç durakların saati vardır; aradaki duraklar, bilinen iki saat arasında yol boyu mesafe oranıyla (sabit hız varsayımıyla) doldurulur. Trafik ve duraklama süreleri bilinmediği için ara durak saatleri yaklaşık değerlerdir.
- T5/M5/M4 hafta sonu sıklıkları sefer sayısından yaklaşık hesaplanmıştır.
- Metro hatlarının bir kısmı eski beslemeden gelir, güncel sıklıkla birebir uyuşmayabilir.
- Vapurda yalnızca Şehir Hatları vardır; deniz otobüsü ve özel işletmeler kapsam dışıdır. Bayram arifeleri ve idari izin günleri modellenmemiştir.

Ayrıntılı kaynak, kural ve varsayım listesi: [`docs/veri-kaynaklari.md`](docs/veri-kaynaklari.md).

## Nasıl çalışıyor

```mermaid
flowchart LR
    K[Tarayıcı] --> V[Next.js 16 / React 19<br/>Vercel]
    V -->|REST| A[FastAPI<br/>Google Cloud Run]
    A --> G[(Bellekteki rota grafı<br/>graf.pkl)]
    A -.->|yerelde| I[İETT canlı servis]
    A --> N[(Neon PostgreSQL)]
    V --> M[Google Maps JS]
```

- **Rota motoru** (`app/routing/`): saf Python **RAPTOR** algoritması. Duraklar, seferler ve yürüme aktarmaları bellekte bir grafta tutulur; sorgu yaklaşık 1 saniyede cevaplanır. Seçenekler genelleştirilmiş maliyetle (süre, bekleme, aktarma, yürüme) sıralanır.
- **Veri hattı** (`app/gtfs/`, `scripts/`): GTFS beslemelerini okur, karakter bozukluklarını düzeltir, elle tanımlı beslemeleri (Marmaray, T5, M5, M4, M11, vapur) GTFS'e çevirir, aktarma noktalarını üretir ve grafı önbelleğe yazar.
- **Arka uç:** FastAPI. Hız sınırı, CORS ayarı ve yönetici anahtarı (`app/guvenlik.py`), sağlık denetimi (`/health`).
- **Ön yüz:** Next.js 16, React 19, Tailwind 4. İstemci tarafı çok dilli yapı (TR/EN), tema, PWA.

## Mühendislik notları

- **Testler:** 497 backend testi (`pytest`) ve 25 ön yüz testi (Node'un yerleşik test çalıştırıcısı). Testler gerçek veritabanına ya da İETT'ye dokunmaz.
- **Altın rota testleri:** 12 gerçek İstanbul çifti için önceden kaydedilmiş rota sonuçlarıyla karşılaştırma (`tests/altin/`). Veri ya da algoritma değişince süre ve araç sırası farkları görünür olur.
- **Mutasyon kontrolü:** kritik mantıklar (tatil günü seçimi, duyuru eşleşmesi, devre kesici gibi) kodu bozunca testlerin düştüğü doğrulanarak yazıldı.
- **Dayanıklılık:** dış servis çağrılarında zaman aşımı, sınırlı yeniden deneme, hata önbelleği ve devre kesici. Servis yokken rota planı çalışmaya devam eder.
- **CI:** her push ve pull request'te lint, testler ve `next build` (GitHub Actions).

## Yerelde çalıştırma

Gereksinimler: Python 3.12+, Node.js 22+, bir Neon.tech (PostgreSQL) veritabanı, Google Maps JavaScript API anahtarı (Maps JavaScript ve Places açık olmalı).

### 1) Ayar dosyaları
Gizli bilgiler koda yazılmaz, `.env` dosyalarından okunur. İkisi de git'e eklenmez.

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```
Windows PowerShell'de `cp` yerine `Copy-Item` da kullanılabilir.

- `.env` içinde `DATABASE_URL` değerini doldurun (Neon panelindeki bağlantı adresi).
- `frontend/.env.local` içinde `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` ve gerekirse `NEXT_PUBLIC_API_URL` değerlerini doldurun.

### 2) Rota verisi
Rota grafı için GTFS verisi bir kez hazırlanır (**kendi bilgisayarınızda**; İBB portalı bulut sunucularından açılmıyor):

```bash
python scripts/build_gtfs.py hepsi iett ibb marmaray --hedef sqlite:///gtfs_data/gtfs.db
```
Elle tanımlı beslemeler, aktarma noktaları ve graf önbelleği için adımlar [`docs/veri-kaynaklari.md`](docs/veri-kaynaklari.md) ve [`docs/schema.md`](docs/schema.md) içinde.

### 3) Arka uç
```bash
python -m venv venv
```
Sanal ortamı etkinleştirin (Windows: `venv\Scripts\Activate.ps1`, Linux/macOS: `source venv/bin/activate`), sonra:
```bash
pip install -r requirements.txt
```
```bash
uvicorn main:app --port 8000
```

### 4) Ön yüz
```bash
cd frontend
```
```bash
npm install
```
```bash
npm run dev
```
Tarayıcıda <http://localhost:3000> adresini açın. Arka uç adresi varsayılan olarak `http://localhost:8000`; başka bir adres için `NEXT_PUBLIC_API_URL` kullanın (değiştirince `npm run dev` yeniden başlatılmalı).

### Testler
```bash
pip install -r requirements-dev.txt
```
```bash
pytest
```
```bash
cd frontend && npm test
```

## Yayın

Ön yüz Vercel'de, arka uç Google Cloud Run'da çalışır. Adımlar, ücret korumaları (bütçe uyarısı, tek örnek, otomatik imaj temizliği) ve bilinen sınırlar: [`docs/yayin.md`](docs/yayin.md).

## Dosya yapısı

| Klasör / dosya | Ne işe yarıyor |
|---|---|
| `main.py` | FastAPI giriş noktası (`uvicorn main:app`): router'ları bağlar |
| `app/routing/` | RAPTOR rota motoru, graf, aktarma ve maliyet hesabı |
| `app/plan_api.py` | `/api/plan`: rota isteği, canlı bilgi ve duyuruların eklenmesi |
| `app/gtfs/` | GTFS şeması, okuyucu, mod eşleme, elle tanımlı besleme çevirileri |
| `app/live.py`, `app/yaklasan.py`, `app/canli_plan.py` | İETT canlı araç konumu, varış tahmini, devre kesici |
| `app/duyurular.py` | İETT hat duyuruları (arka plan önbelleği) |
| `app/tatil.py` | Resmî tatil takvimine göre tarife günü |
| `app/guvenlik.py`, `app/saglik.py` | Hız sınırı, CORS, yönetici anahtarı; `/health` |
| `data/` | Elle tanımlı veri: Marmaray, T5, M5/M4 uzatmaları, M11, vapur, metro tarifeleri, tatiller, raylı hat çizgileri |
| `frontend/` | Next.js arayüzü (`components/rota/`, `lib/`) |
| `scripts/` | Veri hazırlama ve yoklama betikleri (`build_gtfs.py`, `rayli_cizgi.py`, `altin_kaydet.py`, ...) |
| `tests/` | Otomatik testler |
| `docs/` | Veri kaynakları, şema, arayüz, yayın rehberi, özellik belirtimleri (`spec/`) |

## Dokümantasyon

- [Veri kaynakları ve bulgular](docs/veri-kaynaklari.md)
- [Veri şeması ve API](docs/schema.md)
- [Arayüz](docs/arayuz.md)
- [Yayın rehberi](docs/yayin.md)

## Veri atıfları

- Toplu taşıma verisi: [İBB Açık Veri Portalı](https://data.ibb.gov.tr) ve ilgili işletmelerin yayımladığı tarifeler.
- Raylı hat çizgileri: © OpenStreetMap katkıda bulunanları (ODbL).
- Harita: Google Maps.

## Uyarı: eski veri yükleme betikleri

Kök klasördeki `gtfs_yukle.py` ve `veri_yukle.py`, çalıştırıldığında `DATABASE_URL`'in gösterdiği veritabanında `hatlar`, `duraklar` ve `otobusler` tablolarını **siler** ve yeniden kurar. Gerçek verinin bulunduğu veritabanına karşı çalıştırmayın. Bu betikler `from main import ...` kullandığı için proje kök klasöründen çalıştırılmalıdır.

# Yayın rehberi: ön yüz Vercel, backend Google Cloud Run

Ön yüz (Next.js) Vercel'de, backend (FastAPI) Cloud Run'da çalışır. Cloud Run ücretsiz kotası ve ücret koruması aşağıda. **Sıfır ücret garantisi yoktur**: kota aşımı ya da depolama (0,5 GiB) sınırı küçük bir ücrete yol açabilir; önlemler bu yüzden var.

## 0. Ön koşullar
- `gtfs_data/graf.pkl` (ve varsa `guzergah.pkl`) yerelde hazır: `python scripts/build_gtfs.py rota --nereden 40.99,29.02 --nereye 41.04,28.98 --hedef sqlite:///gtfs_data/gtfs.db` grafı oluşturur. Boyutlarına bakın:
  ```powershell
  Get-ChildItem gtfs_data\graf.pkl, gtfs_data\guzergah.pkl | Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,1)}}
  ```
- (Önerilir) `python scripts/rayli_cizgi.py` ile `data/rayli_cizgiler.geojson` üretilip commit'lenmiş olmalı.
- Neon `DATABASE_URL` (canlı otobüs takibi ve açılış tabloları için; mevcut).
- Google Cloud SDK (`gcloud`): https://cloud.google.com/sdk/docs/install

## 1. Cloud Run (backend)
Proje: `My First Project` (`project-70ddeb3d-fef3-473f-824`, faturalama: My Maps Billing Account). Novera'dan ayrı faturalama hesabı olduğu için kotalar ayrıdır.

```powershell
gcloud auth login
gcloud config set project project-70ddeb3d-fef3-473f-824
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

# Proje kökünden (gtfs_data/graf.pkl burada olmalı); .gcloudignore yalnızca gerekli dosyaları yükler
gcloud run deploy smarttransit-api `
  --source . `
  --region europe-west1 `
  --allow-unauthenticated `
  --memory 2Gi --cpu 1 --cpu-boost `
  --min-instances 0 --max-instances 1 `
  --concurrency 20 --timeout 60 `
  --set-env-vars "CORS_ORIGINS=https://SIZIN-VERCEL-ADRESINIZ.vercel.app,DATABASE_URL=postgresql://..."
```
- `--min-instances 0`: kullanılmayınca sıfıra iner (ücret yok), ilk istekte birkaç saniye ile bir dakika arası açılır (graf yüklenir).
- `--max-instances 1`: kota aşımı ve kötüye kullanım riskini sınırlar.
- Bellek: graf bellekte durur. Açılışta "Memory limit exceeded" görürseniz `--memory 4Gi` deneyin (ücretsiz kota GiB-saniye sayar, büyütmek kotayı hızlı harcar).
- `DATABASE_URL` gizli bilgidir: ortam değişkeni olarak Cloud Run'da durur, git'e girmez. İsterseniz Secret Manager kullanın (`--set-secrets`).
- Kod, sunucuda `ROTA_GRAF_SADECE_ONBELLEK=1` (GTFS veritabanı yok, yalnızca `graf.pkl`) ve `ROTA_GRAF_BEKLE=1` (graf yüklenmeden istek alınmaz; Cloud Run'da arka plan iş parçacığı CPU kısıtında aç kalır) ile çalışır; ikisi de Dockerfile'da ayarlıdır.

Çıktıdaki adres (`https://smarttransit-api-....run.app`) backend adresidir.

## 2. Vercel (ön yüz)
1. vercel.com → Add New → Project → bu GitHub deposu, **Root Directory: `frontend`**.
2. Ortam değişkenleri:
   - `NEXT_PUBLIC_API_URL` = Cloud Run adresi (sonunda `/` olmadan)
   - `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` = Maps anahtarı
3. Google Maps anahtarı kısıtlamasına (HTTP yönlendiren) Vercel adresini ekleyin: `https://SIZIN-VERCEL-ADRESINIZ.vercel.app/*`.
4. Vercel adresi belli olunca Cloud Run `CORS_ORIGINS` değerini bu adresle güncelleyin:
   ```powershell
   gcloud run services update smarttransit-api --region europe-west1 --update-env-vars "CORS_ORIGINS=https://SIZIN-VERCEL-ADRESINIZ.vercel.app"
   ```

## 3. Ücret korumaları
- **Bütçe uyarısı:** Console → Billing → Budgets & alerts → `My Maps Billing Account` için 1 USD bütçe, %50/%100 e-posta uyarısı. (Uyarı harcamayı durdurmaz, haber verir.)
- **Depolama (Artifact Registry, ücretsiz 0,5 GiB/ay/hesap):** her dağıtım yeni imaj bırakır. Eskileri temizleyin: Console → Artifact Registry → `cloud-run-source-deploy` → yalnızca son imajı tutun (ya da bir temizlik politikası kurun). İmaj boyutu 0,5 GiB'ı aşarsa aşan kısım GiB başına ayda yaklaşık 0,10 USD.
- **Otomatik imaj temizliği:** depoya "yalnızca en yeni imajı tut" kuralı konur (bir kez), böylece eski imajlar kendiliğinden silinir:
  ```bash
  cat > ~/temizlik.json <<'E'
  [
    {"name": "en-yeni-imaji-tut", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 1}},
    {"name": "gerisini-sil", "action": {"type": "Delete"}, "condition": {"tagState": "any"}}
  ]
  E
  gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy --location=europe-west1 --policy=$HOME/temizlik.json --no-dry-run
  ```
  Kural günde bir çalışır; geri dönülecek eski imaj tutulmaz (deneme projesi için kabul edildi). Gözlenen imaj boyutu: yaklaşık 182 MB (`graf.pkl` + `guzergah.pkl` dahil).
- Hız sınırı (`app/guvenlik.py`) ve `--max-instances 1` zaten kötüye kullanımı sınırlar.

## 4. Yayında denenecekler
```powershell
curl https://smarttransit-api-....run.app/health
curl https://smarttransit-api-....run.app/api/plan/durum
```
- `/api/plan/durum` → `hazir: true`; `/health` → `rota_grafi: ok`.
- **İETT canlı verisi bulut IP'sinden geliyor mu?** İBB portalı bulut IP'lerini engelleyebilir. `curl https://.../api/canli-otobus/34` canlı araç dönüyor mu, sonra `/health`'te `iett` durumuna bakın (`ok` ya da `erisilemiyor`). `erisilemiyor` ise canlı bilgi tarifeye düşer (arayüz bunu zaten gösterir); rota planı çalışmaya devam eder.
  - **Gerçekleşen durum (Cloud Run, europe-west1):** `api.ibb.gov.tr` bağlantısı zaman aşımına uğruyor (Cloud Shell'den `curl` ile de aynı), yani İBB Google IP'lerini kabul etmiyor. Canlı otobüs konumu ve hat duyuruları yayında çalışmaz; rota planı, tarifeler, vapur/metro çalışır. Her istek zaman aşımını beklemesin diye **devre kesici** vardır (`app/live.py`, `DEVRE_SN` = 10 dk: bağlantı düzeyinde hata alınınca servis denenmez, plan anında tarifeye düşer; duyuru yenilemesi de 10 dk'ya uzar).
- Vercel adresinden bir rota arayın; ilk istek uyanma süresi yüzünden yavaş olabilir.

## 5. Güncelleme
Veri ya da kod değişince aynı `gcloud run deploy ...` komutu yeniden çalışır (yalnızca `--source .` ve gerekirse `--update-env-vars`). Graf güncellemesi: yerelde grafı yeniden üretip dağıtın.

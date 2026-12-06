# SmartTransit backend (FastAPI) konteyneri: Google Cloud Run için. Rota grafı hazır önbellekten (gtfs_data/graf.pkl) okunur; GTFS veritabanı gerekmez.
# Derleme bağlamında gtfs_data/graf.pkl bulunmalı (yerelde `python scripts/build_gtfs.py rota ...` ile oluşur). Bkz. docs/yayin.md.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ROTA_GRAF_SADECE_ONBELLEK=1 \
    ROTA_GRAF_BEKLE=1

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY main.py ./
COPY app ./app
COPY data ./data
# graf.pkl zorunlu; guzergah.pkl (resmî otobüs çizgileri) varsa alınır (joker: dosya yoksa da derleme düşmez)
COPY gtfs_data/graf.pkl gtfs_data/guzergah.pk[l] ./gtfs_data/

# Cloud Run PORT değişkenini verir; tek işçi (graf bellekte tek kopya).
# --proxy-headers/--forwarded-allow-ips: istemci IP'si X-Forwarded-For'dan okunur; yoksa Cloud Run'da herkes tek IP görünür ve hız sınırı (app/guvenlik.py) tüm kullanıcılar için ortak olur.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips '*'"]

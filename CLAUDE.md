# Karhutla Detection System

Sistem deteksi kebakaran hutan dan lahan (karhutla) berbasis satelit NASA FIRMS VIIRS. Mengirim alert ke Telegram channel dan mencatat ke Google Sheets.

## Arsitektur

Pipeline berjalan setiap 1 jam via APScheduler dan juga sekali langsung saat startup.

```
NASA FIRMS API → fetch → filter → dedup → weather → risk score → land check → alert → log
```

### Modul (`app/`)

| File | Fungsi |
|------|--------|
| `main.py` | Entry point, scheduler setup, config dari env |
| `scheduler.py` | Orkestrasi pipeline end-to-end |
| `fetcher.py` | Ambil data hotspot dari NASA FIRMS VIIRS NRT |
| `filter.py` | Filter confidence (nominal/high) + bbox Indonesia |
| `deduplicator.py` | Skip hotspot yang sudah di-alert dalam 6 jam (grid ~1km) |
| `risk_scorer.py` | Ambil cuaca dari Open-Meteo, hitung risiko LOW/MEDIUM/HIGH |
| `land_checker.py` | Cek apakah koordinat di darat via shapely + GeoJSON |
| `geocoder.py` | Reverse geocode koordinat → nama kota/kabupaten + provinsi |
| `alert_sender.py` | Kirim alert + narasi metodologi ke Telegram (HTML parse mode) |
| `sheet_logger.py` | Catat hotspot ke Google Sheets via service account |
| `database.py` | SQLite init dan simpan hotspot |

## Environment Variables (`.env`)

```
FIRMS_API_KEY=                    # NASA FIRMS API key (gratis di firms.modaps.eosdis.nasa.gov)
TELEGRAM_BOT_TOKEN=               # Token bot Telegram dari @BotFather
TELEGRAM_CHANNEL_ID=              # ID channel Telegram (format: @nama_channel atau -100xxx)
GOOGLE_SHEET_ID=                  # ID Google Sheet dari URL
GOOGLE_SERVICE_ACCOUNT_JSON=      # Path ke file JSON service account di dalam container
DATA_DIR=                         # Opsional, default: /app/data
```

## Credentials

- `credentials/service_account.json` — Google service account untuk akses Sheets
- Share Google Sheet ke email `client_email` di file JSON tersebut (Editor)

## Docker

```bash
# Build dan jalankan
docker compose up --build -d

# Lihat log
docker compose logs --follow

# Stop
docker compose down
```

Data SQLite tersimpan di `./data/karhutla.db` (volume host).

## Menjalankan Test

```bash
pip install -r requirements.txt shapely==2.1.2
pytest tests/ -v
```

53 test tersebar di 8 file. Semua modul di-test dengan mock.

## Land Detection

GeoJSON daratan (Indonesia + Malaysia + Timor-Leste + Brunei + PNG + Filipina + Australia) di-download saat Docker build dari `datasets/geo-countries` dan di-buffer 0.05 derajat (~5km) untuk kompensasi resolusi rendah polygon.

Hotspot di perairan ditampilkan sebagai `(Perairan)`, hotspot di darat ditampilkan nama kota/kabupaten + provinsi via Nominatim.

## Risk Scoring

| Faktor | LOW | MEDIUM | HIGH |
|--------|-----|--------|------|
| FRP (MW) | < 10 | 10–50 | > 50 |
| Humidity (%) | > 60 | 40–60 | < 40 |
| Angin (km/h) | < 15 | 15–30 | > 30 |

Skor 3 faktor dijumlahkan (1–3 per faktor): total 3–4 = LOW, 5–6 = MEDIUM, 7–9 = HIGH.

## Keterbatasan

- Data VIIRS NRT memiliki keterlambatan ~3 jam dari waktu deteksi satelit
- Revisit time 2 satelit (Suomi-NPP + NOAA-20) ~6 jam untuk Indonesia
- Total estimasi delay sejak api muncul hingga alert: **~4–10 jam**
- Resolusi piksel ~375m — titik api kecil mungkin tidak terdeteksi

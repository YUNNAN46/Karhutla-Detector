# Karhutla Detection System — Design Spec
**Date:** 2026-05-17  
**Status:** Approved

---

## Overview

A dockerized Python service that monitors forest and land fire (karhutla) hotspots across all of Indonesia using NASA FIRMS satellite data, scores fire risk using BMKG weather data, and broadcasts alerts to a private Telegram channel every hour.

---

## Goals

- Detect new fire hotspots across all of Indonesia
- Score each hotspot by risk level (LOW / MEDIUM / HIGH)
- Alert rangers via a private Telegram channel automatically
- Run continuously in Docker with data persisted on the host drive
- Cost: Rp 0 (all free APIs and services)

---

## Non-Goals

- Real-time (sub-hour) detection — satellite data latency is 3–12 hours
- Camera or drone-based image detection
- Mobile app or web dashboard
- User registration bot commands — access managed manually by admin

---

## Architecture

Single Python service running in Docker. APScheduler triggers a pipeline every 1 hour.

```
[Scheduler] every 1 hour
      ↓
[Fetcher]       — NASA FIRMS VIIRS NRT API (all Indonesia hotspots)
      ↓
[Filter]        — confidence >= 50%, bbox Indonesia only
      ↓
[Deduplicator]  — skip hotspots already alerted within last 6 hours (SQLite)
      ↓
[Risk Scorer]   — fetch weather from BMKG API, compute LOW/MEDIUM/HIGH
      ↓
[Alert Sender]  — broadcast text alert + location pin to private Telegram channel
      ↓
[Database]      — save hotspot + alert record to SQLite
      ↓
[Sheet Logger]  — append new alert row to admin's private Google Sheet
```

---

## Data Sources

| Source | Data | Endpoint | Cost |
|--------|------|----------|------|
| NASA FIRMS VIIRS NRT | Hotspot coordinates, FRP, confidence | `https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/VIIRS_SNPP_NRT/{bbox}/1` | Free (MAP key) |
| BMKG Weather API | Temperature, humidity, wind speed per region | `https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4={kode_wilayah}` | Free |

---

## Risk Scoring

Each new hotspot is scored using three factors:

| Factor | LOW | MEDIUM | HIGH |
|--------|-----|--------|------|
| FRP (MW) | < 10 | 10–50 | > 50 |
| Humidity (%) | > 60 | 40–60 | < 40 |
| Wind speed (km/h) | < 10 | 10–30 | > 30 |

Each factor scores 1–3. Total score determines risk level:
- 3–4 → LOW
- 5–7 → MEDIUM
- 8–9 → HIGH

---

## Deduplication

- Hotspots are identified by (lat, lon) rounded to 2 decimal places (~1km grid)
- If a hotspot at the same grid cell was alerted within the last 6 hours → skip
- This prevents rangers from receiving repeated alerts for the same ongoing fire

---

## Telegram Alert Format

```
🔥 HOTSPOT TERDETEKSI
Lokasi  : -0.52°, 111.34° (Kalimantan Barat)
FRP     : 67 MW
Humidity: 32%
Angin   : 28 km/h
─────────────────────
RISIKO  : ⚠️ HIGH
Waktu   : 2026-05-17 14:00 WIB
Sumber  : NASA FIRMS VIIRS

⚠️ Deteksi berbasis satelit. Verifikasi lapangan tetap diperlukan.
```

Followed immediately by a Telegram native location pin at the hotspot coordinates.

---

## Access Management

- Alerts are broadcast to a **single private Telegram channel**
- Rangers request access by contacting the admin directly (outside the system)
- Admin adds rangers manually via Telegram's native channel member management
- No bot commands or in-app registration required

---

## Google Sheets Log

Every new alert is appended as a row to a private Google Sheet owned by the admin. Used for human-readable history and reporting — not for app logic.

**Sheet columns:**
| timestamp | lat | lon | province | frp | humidity | wind | risk_level | maps_link |
|-----------|-----|-----|----------|-----|----------|------|------------|-----------|
| 2026-05-17 14:00 WIB | -0.52 | 111.34 | Kalimantan Barat | 67 | 32% | 28 | HIGH | https://maps.google.com/?q=-0.52,111.34 |

Access requires a **Google Service Account** (free). The sheet is shared with the service account email, and only the admin owns the sheet.

---

## Database Schema (SQLite)

```sql
CREATE TABLE hotspots (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    lat          REAL NOT NULL,
    lon          REAL NOT NULL,
    frp          REAL,
    confidence   INTEGER,
    risk_level   TEXT,        -- LOW / MEDIUM / HIGH
    detected_at  DATETIME,
    alerted_at   DATETIME
);
```

Database file lives at `./data/karhutla.db` on the host machine, mounted into the container.

---

## Project Structure

```
karhutla-detection/
├── docker-compose.yml
├── Dockerfile
├── .env
├── requirements.txt
├── credentials/
│   └── service_account.json   # Google Service Account key (not committed to git)
├── data/                      # persisted on host drive
│   └── karhutla.db
└── app/
    ├── main.py                # entry point, starts scheduler
    ├── scheduler.py           # APScheduler 1-hour job
    ├── fetcher.py             # NASA FIRMS API call
    ├── filter.py              # confidence + bbox filter
    ├── deduplicator.py        # SQLite dedup check
    ├── risk_scorer.py         # BMKG weather + FRP scoring
    ├── alert_sender.py        # Telegram channel broadcast
    ├── sheet_logger.py        # append row to Google Sheet
    └── database.py            # SQLite setup and queries
```

---

## Docker Setup

```dockerfile
# Dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
CMD ["python", "app/main.py"]
```

```yaml
# docker-compose.yml
services:
  karhutla:
    build: .
    env_file: .env
    volumes:
      - ./data:/app/data
      - ./credentials:/app/credentials
    restart: unless-stopped
```

---

## Environment Variables

```
FIRMS_API_KEY=your_nasa_map_key
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHANNEL_ID=@your_private_channel
ADMIN_TELEGRAM_ID=your_personal_telegram_id
GOOGLE_SHEET_ID=your_google_sheet_id_from_url
GOOGLE_SERVICE_ACCOUNT_JSON=/app/credentials/service_account.json
```

---

## Dependencies

```
requests==2.31.0
apscheduler==3.10.4
python-telegram-bot==20.7
gspread==6.0.0
google-auth==2.28.0
```

---

## Limitations

- **Detection delay:** Total delay from fire start to alert is 2–18 hours depending on satellite pass timing and cloud cover. Average ~3–6 hours during dry season.
- **Cloud cover:** Satellite cannot see through clouds. Accuracy is highest during dry season (June–October), which is peak karhutla season.
- **Confidence filtering:** Hotspots with confidence < 50% are ignored to reduce false alerts.
- **Not a replacement for ground verification:** Alert text includes a disclaimer reminding rangers to verify in the field.

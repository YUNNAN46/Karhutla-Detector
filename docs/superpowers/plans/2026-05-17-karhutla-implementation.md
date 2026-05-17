# Karhutla Detection System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a dockerized Python service that polls NASA FIRMS VIIRS satellite data every hour, scores fire risk using Open-Meteo weather data, and broadcasts hotspot alerts to a private Telegram channel.

**Architecture:** Single Python service with APScheduler running a linear pipeline every hour: fetch → filter → deduplicate → score → alert → log. SQLite persisted on the host drive handles deduplication and history. Google Sheets provides a human-readable admin log.

**Tech Stack:** Python 3.11, APScheduler 3.10, python-telegram-bot 20.7, gspread 6.0, google-auth 2.28, SQLite, Docker, NASA FIRMS VIIRS NRT API, Open-Meteo API (free, lat/lon direct — used instead of BMKG weather API which requires administrative region codes)

> **Note on weather source:** The design spec lists BMKG weather API, but BMKG requires an `adm4` administrative code per region — not lat/lon. Mapping coordinates to adm4 codes requires a full GeoJSON boundary lookup. Open-Meteo accepts lat/lon directly, is free, has no auth, and provides the same weather fields (humidity, wind speed). The risk scoring logic is identical.

---

## File Map

```
karhutla-detection/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── .gitignore
├── credentials/
│   └── .gitkeep                   # service_account.json placed here by admin (not committed)
├── data/
│   └── .gitkeep                   # karhutla.db created at runtime
├── tests/
│   ├── __init__.py
│   ├── test_database.py
│   ├── test_fetcher.py
│   ├── test_filter.py
│   ├── test_deduplicator.py
│   ├── test_risk_scorer.py
│   ├── test_alert_sender.py
│   └── test_sheet_logger.py
└── app/
    ├── __init__.py
    ├── main.py                    # entry point, starts scheduler
    ├── scheduler.py               # pipeline orchestration
    ├── database.py                # SQLite init + queries
    ├── fetcher.py                 # NASA FIRMS API
    ├── filter.py                  # confidence + bbox filter
    ├── deduplicator.py            # skip recently-alerted hotspots
    ├── risk_scorer.py             # Open-Meteo weather + FRP scoring
    ├── alert_sender.py            # Telegram channel broadcast
    └── sheet_logger.py            # Google Sheets row append
```

**Module interfaces (all other modules depend on these signatures — do not change them):**

```python
# database.py
init_db(db_path: str) -> sqlite3.Connection
save_hotspot(conn, lat, lon, frp, confidence, risk_level, detected_at, alerted_at) -> None

# fetcher.py
fetch_hotspots(api_key: str) -> list[dict]
# dict keys: latitude(float), longitude(float), frp(float), confidence(str), acq_date(str), acq_time(str)

# filter.py
filter_hotspots(hotspots: list[dict]) -> list[dict]

# deduplicator.py
is_duplicate(conn, lat: float, lon: float, within_hours: int = 6) -> bool

# risk_scorer.py
get_weather(lat: float, lon: float) -> dict   # keys: humidity(float), wind_speed(float)
calculate_risk(frp: float, humidity: float, wind_speed: float) -> str  # "LOW"/"MEDIUM"/"HIGH"

# alert_sender.py
send_alert(bot_token, channel_id, lat, lon, frp, humidity, wind_speed, risk_level) -> None

# sheet_logger.py
log_to_sheet(sheet_id, creds_path, lat, lon, frp, humidity, wind_speed, risk_level) -> None
```

---

### Task 1: Project Scaffold

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `requirements.txt`
- Create: `requirements-dev.txt`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `app/__init__.py`
- Create: `tests/__init__.py`
- Create: `credentials/.gitkeep`
- Create: `data/.gitkeep`

- [ ] **Step 1: Initialize git repo**

```bash
git init
```

- [ ] **Step 2: Create .gitignore**

```
.env
credentials/*.json
data/*.db
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 3: Create requirements.txt**

```
requests==2.31.0
apscheduler==3.10.4
python-telegram-bot==20.7
gspread==6.0.0
google-auth==2.28.0
```

- [ ] **Step 4: Create requirements-dev.txt**

```
-r requirements.txt
pytest==8.1.1
pytest-asyncio==0.23.6
```

- [ ] **Step 5: Create .env.example**

```
FIRMS_API_KEY=your_nasa_map_key
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHANNEL_ID=@your_private_channel
GOOGLE_SHEET_ID=your_google_sheet_id_from_url
GOOGLE_SERVICE_ACCOUNT_JSON=/app/credentials/service_account.json
```

- [ ] **Step 6: Create Dockerfile**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
CMD ["python", "app/main.py"]
```

- [ ] **Step 7: Create docker-compose.yml**

```yaml
services:
  karhutla:
    build: .
    env_file: .env
    volumes:
      - ./data:/app/data
      - ./credentials:/app/credentials
    restart: unless-stopped
```

- [ ] **Step 8: Create empty init files**

Create `app/__init__.py` and `tests/__init__.py` as empty files.

- [ ] **Step 9: Create placeholder dirs**

Create `credentials/.gitkeep` and `data/.gitkeep` as empty files.

- [ ] **Step 10: Commit**

```bash
git add .
git commit -m "chore: project scaffold"
```

---

### Task 2: Database Module

**Files:**
- Create: `app/database.py`
- Create: `tests/test_database.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_database.py`:

```python
import sqlite3
import pytest
from app.database import init_db, save_hotspot


def test_init_creates_hotspots_table():
    conn = init_db(':memory:')
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='hotspots'")
    assert cursor.fetchone() is not None
    conn.close()


def test_init_is_idempotent():
    conn = init_db(':memory:')
    conn2 = init_db(':memory:')  # should not raise
    conn.close()
    conn2.close()


def test_save_hotspot_inserts_row():
    conn = init_db(':memory:')
    save_hotspot(conn, -0.52, 111.34, 67.3, 'h', 'HIGH', '2026-05-17', '2026-05-17T07:30:00')
    cursor = conn.execute("SELECT lat, lon, frp, risk_level FROM hotspots")
    row = cursor.fetchone()
    assert row == (-0.52, 111.34, 67.3, 'HIGH')
    conn.close()


def test_save_hotspot_multiple_rows():
    conn = init_db(':memory:')
    save_hotspot(conn, -0.52, 111.34, 67.3, 'h', 'HIGH', '2026-05-17', '2026-05-17T07:30:00')
    save_hotspot(conn, 1.20, 103.80, 12.0, 'n', 'LOW', '2026-05-17', '2026-05-17T08:30:00')
    cursor = conn.execute("SELECT COUNT(*) FROM hotspots")
    assert cursor.fetchone()[0] == 2
    conn.close()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_database.py -v
```

Expected: `ModuleNotFoundError` or `ImportError` (app/database.py does not exist yet)

- [ ] **Step 3: Implement app/database.py**

```python
import sqlite3


def init_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS hotspots (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            lat         REAL NOT NULL,
            lon         REAL NOT NULL,
            frp         REAL,
            confidence  TEXT,
            risk_level  TEXT,
            detected_at TEXT,
            alerted_at  TEXT
        )
    """)
    conn.commit()
    return conn


def save_hotspot(conn: sqlite3.Connection, lat: float, lon: float, frp: float,
                 confidence: str, risk_level: str, detected_at: str, alerted_at: str) -> None:
    conn.execute(
        "INSERT INTO hotspots (lat, lon, frp, confidence, risk_level, detected_at, alerted_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (lat, lon, frp, confidence, risk_level, detected_at, alerted_at)
    )
    conn.commit()
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_database.py -v
```

Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add app/database.py tests/test_database.py
git commit -m "feat: database module with SQLite init and hotspot save"
```

---

### Task 3: Fetcher Module

**Files:**
- Create: `app/fetcher.py`
- Create: `tests/test_fetcher.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_fetcher.py`:

```python
import pytest
from unittest.mock import patch, Mock
from app.fetcher import fetch_hotspots

SAMPLE_CSV = (
    "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,"
    "satellite,instrument,confidence,version,bright_ti5,frp,daynight\n"
    "-0.52,111.34,321.5,0.4,0.4,2026-05-17,0730,N,VIIRS,h,2.0NRT,289.1,67.3,D\n"
    "1.20,103.80,315.2,0.4,0.4,2026-05-17,0730,N,VIIRS,l,2.0NRT,285.0,5.1,D\n"
)


def _mock_response(text):
    mock = Mock()
    mock.text = text
    mock.raise_for_status = Mock()
    return mock


def test_fetch_returns_list_of_dicts():
    with patch('app.fetcher.requests.get', return_value=_mock_response(SAMPLE_CSV)):
        result = fetch_hotspots('test_key')
    assert isinstance(result, list)
    assert len(result) == 2


def test_fetch_parses_lat_lon_frp():
    with patch('app.fetcher.requests.get', return_value=_mock_response(SAMPLE_CSV)):
        result = fetch_hotspots('test_key')
    assert result[0]['latitude'] == -0.52
    assert result[0]['longitude'] == 111.34
    assert result[0]['frp'] == 67.3


def test_fetch_parses_confidence_and_date():
    with patch('app.fetcher.requests.get', return_value=_mock_response(SAMPLE_CSV)):
        result = fetch_hotspots('test_key')
    assert result[0]['confidence'] == 'h'
    assert result[0]['acq_date'] == '2026-05-17'
    assert result[0]['acq_time'] == '0730'


def test_fetch_raises_on_http_error():
    mock = _mock_response('')
    mock.raise_for_status.side_effect = Exception("HTTP 403")
    with patch('app.fetcher.requests.get', return_value=mock):
        with pytest.raises(Exception, match="HTTP 403"):
            fetch_hotspots('bad_key')
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_fetcher.py -v
```

Expected: `ImportError` (app/fetcher.py does not exist yet)

- [ ] **Step 3: Implement app/fetcher.py**

```python
import csv
import io
import requests

_FIRMS_URL = (
    "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    "/{key}/VIIRS_SNPP_NRT/95.0,-11.0,141.0,6.0/1"
)


def fetch_hotspots(api_key: str) -> list[dict]:
    url = _FIRMS_URL.format(key=api_key)
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    reader = csv.DictReader(io.StringIO(response.text))
    return [
        {
            'latitude': float(row['latitude']),
            'longitude': float(row['longitude']),
            'frp': float(row['frp']) if row.get('frp') else 0.0,
            'confidence': row['confidence'],
            'acq_date': row['acq_date'],
            'acq_time': row['acq_time'],
        }
        for row in reader
    ]
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_fetcher.py -v
```

Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add app/fetcher.py tests/test_fetcher.py
git commit -m "feat: fetcher module for NASA FIRMS VIIRS NRT API"
```

---

### Task 4: Filter Module

**Files:**
- Create: `app/filter.py`
- Create: `tests/test_filter.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_filter.py`:

```python
from app.filter import filter_hotspots


def _hotspot(lat=0.5, lon=110.0, confidence='h'):
    return {'latitude': lat, 'longitude': lon, 'frp': 20.0,
            'confidence': confidence, 'acq_date': '2026-05-17', 'acq_time': '0730'}


def test_keeps_nominal_confidence():
    assert len(filter_hotspots([_hotspot(confidence='n')])) == 1


def test_keeps_high_confidence():
    assert len(filter_hotspots([_hotspot(confidence='h')])) == 1


def test_removes_low_confidence():
    assert filter_hotspots([_hotspot(confidence='l')]) == []


def test_removes_latitude_above_indonesia():
    assert filter_hotspots([_hotspot(lat=7.0)]) == []


def test_removes_latitude_below_indonesia():
    assert filter_hotspots([_hotspot(lat=-12.0)]) == []


def test_removes_longitude_outside_indonesia():
    assert filter_hotspots([_hotspot(lon=90.0)]) == []


def test_keeps_boundary_coordinates():
    assert len(filter_hotspots([_hotspot(lat=-11.0, lon=95.0)])) == 1
    assert len(filter_hotspots([_hotspot(lat=6.0, lon=141.0)])) == 1


def test_filters_mixed_list():
    hotspots = [
        _hotspot(confidence='h'),   # valid
        _hotspot(confidence='l'),   # low confidence
        _hotspot(lat=20.0),         # outside Indonesia
    ]
    assert len(filter_hotspots(hotspots)) == 1
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_filter.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Implement app/filter.py**

```python
_LAT_MIN, _LAT_MAX = -11.0, 6.0
_LON_MIN, _LON_MAX = 95.0, 141.0


def filter_hotspots(hotspots: list[dict]) -> list[dict]:
    return [h for h in hotspots if _is_valid(h)]


def _is_valid(hotspot: dict) -> bool:
    return (
        hotspot['confidence'] in ('n', 'h')
        and _LAT_MIN <= hotspot['latitude'] <= _LAT_MAX
        and _LON_MIN <= hotspot['longitude'] <= _LON_MAX
    )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_filter.py -v
```

Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git add app/filter.py tests/test_filter.py
git commit -m "feat: filter module for confidence and Indonesia bbox"
```

---

### Task 5: Deduplicator Module

**Files:**
- Create: `app/deduplicator.py`
- Create: `tests/test_deduplicator.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_deduplicator.py`:

```python
import pytest
from datetime import datetime, timedelta, timezone
from app.database import init_db, save_hotspot
from app.deduplicator import is_duplicate


@pytest.fixture
def db():
    conn = init_db(':memory:')
    yield conn
    conn.close()


def test_not_duplicate_when_db_empty(db):
    assert is_duplicate(db, 0.5, 110.0) is False


def test_is_duplicate_for_same_location_recent(db):
    now = datetime.now(timezone.utc).isoformat()
    save_hotspot(db, 0.5, 110.0, 20.0, 'h', 'HIGH', '2026-05-17', now)
    assert is_duplicate(db, 0.5, 110.0) is True


def test_is_duplicate_for_nearby_location_same_grid(db):
    # 0.501 and 0.502 both round to 0.5 at 2dp
    now = datetime.now(timezone.utc).isoformat()
    save_hotspot(db, 0.501, 110.001, 20.0, 'h', 'HIGH', '2026-05-17', now)
    assert is_duplicate(db, 0.502, 110.003) is True


def test_not_duplicate_when_alerted_over_6h_ago(db):
    old = (datetime.now(timezone.utc) - timedelta(hours=7)).isoformat()
    save_hotspot(db, 0.5, 110.0, 20.0, 'h', 'HIGH', '2026-05-17', old)
    assert is_duplicate(db, 0.5, 110.0) is False


def test_not_duplicate_for_different_location(db):
    now = datetime.now(timezone.utc).isoformat()
    save_hotspot(db, 0.5, 110.0, 20.0, 'h', 'HIGH', '2026-05-17', now)
    assert is_duplicate(db, 5.0, 115.0) is False
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_deduplicator.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Implement app/deduplicator.py**

```python
import sqlite3
from datetime import datetime, timedelta, timezone


def is_duplicate(conn: sqlite3.Connection, lat: float, lon: float,
                 within_hours: int = 6) -> bool:
    lat_r = round(lat, 2)
    lon_r = round(lon, 2)
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=within_hours)).isoformat()
    cursor = conn.execute(
        "SELECT COUNT(*) FROM hotspots "
        "WHERE round(lat, 2) = ? AND round(lon, 2) = ? AND alerted_at > ?",
        (lat_r, lon_r, cutoff)
    )
    return cursor.fetchone()[0] > 0
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_deduplicator.py -v
```

Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add app/deduplicator.py tests/test_deduplicator.py
git commit -m "feat: deduplicator to skip recently-alerted hotspots"
```

---

### Task 6: Risk Scorer Module

**Files:**
- Create: `app/risk_scorer.py`
- Create: `tests/test_risk_scorer.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_risk_scorer.py`:

```python
import pytest
from unittest.mock import patch, Mock
from app.risk_scorer import calculate_risk, get_weather


# --- calculate_risk tests (pure function, no mocking needed) ---

def test_all_low_factors_returns_low():
    # frp=1, humidity=1, wind=1 → total=3 → LOW
    assert calculate_risk(frp=5.0, humidity=70.0, wind_speed=5.0) == "LOW"


def test_all_high_factors_returns_high():
    # frp=3, humidity=3, wind=3 → total=9 → HIGH
    assert calculate_risk(frp=100.0, humidity=30.0, wind_speed=40.0) == "HIGH"


def test_medium_factors_returns_medium():
    # frp=2, humidity=2, wind=2 → total=6 → MEDIUM
    assert calculate_risk(frp=20.0, humidity=50.0, wind_speed=20.0) == "MEDIUM"


def test_frp_boundary_10_is_medium_score():
    # frp=10 → frp_score=2, total=4 → LOW (boundary at threshold)
    assert calculate_risk(frp=10.0, humidity=70.0, wind_speed=5.0) == "LOW"


def test_frp_boundary_50_is_medium_score():
    # frp=50 → frp_score=2 (frp<=50), total=4 → LOW
    assert calculate_risk(frp=50.0, humidity=70.0, wind_speed=5.0) == "LOW"


def test_frp_above_50_is_high_score():
    # frp=51 → frp_score=3, total=5 → MEDIUM
    assert calculate_risk(frp=51.0, humidity=70.0, wind_speed=5.0) == "MEDIUM"


def test_humidity_boundary_40_is_medium_score():
    # humidity=40 → humidity_score=2, total=4 → LOW
    assert calculate_risk(frp=5.0, humidity=40.0, wind_speed=5.0) == "LOW"


def test_humidity_below_40_is_high_score():
    # humidity=39 → humidity_score=3, total=5 → MEDIUM
    assert calculate_risk(frp=5.0, humidity=39.0, wind_speed=5.0) == "MEDIUM"


def test_wind_boundary_30_is_medium_score():
    # wind=30 → wind_score=2, total=4 → LOW
    assert calculate_risk(frp=5.0, humidity=70.0, wind_speed=30.0) == "LOW"


def test_wind_above_30_is_high_score():
    # wind=31 → wind_score=3, total=5 → MEDIUM
    assert calculate_risk(frp=5.0, humidity=70.0, wind_speed=31.0) == "MEDIUM"


# --- get_weather tests (mocked HTTP) ---

_METEO_RESPONSE = {
    "current": {
        "relative_humidity_2m": 45,
        "wind_speed_10m": 15.2
    }
}


def test_get_weather_returns_humidity_and_wind():
    mock = Mock()
    mock.json.return_value = _METEO_RESPONSE
    mock.raise_for_status = Mock()
    with patch('app.risk_scorer.requests.get', return_value=mock):
        result = get_weather(-0.52, 111.34)
    assert result == {'humidity': 45, 'wind_speed': 15.2}


def test_get_weather_raises_on_http_error():
    mock = Mock()
    mock.raise_for_status.side_effect = Exception("HTTP 500")
    with patch('app.risk_scorer.requests.get', return_value=mock):
        with pytest.raises(Exception, match="HTTP 500"):
            get_weather(-0.52, 111.34)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_risk_scorer.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Implement app/risk_scorer.py**

```python
import requests

_OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def get_weather(lat: float, lon: float) -> dict:
    response = requests.get(
        _OPEN_METEO_URL,
        params={
            'latitude': lat,
            'longitude': lon,
            'current': 'relative_humidity_2m,wind_speed_10m',
            'wind_speed_unit': 'kmh',
        },
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()
    return {
        'humidity': data['current']['relative_humidity_2m'],
        'wind_speed': data['current']['wind_speed_10m'],
    }


def calculate_risk(frp: float, humidity: float, wind_speed: float) -> str:
    frp_score = 1 if frp < 10 else (2 if frp <= 50 else 3)
    humidity_score = 1 if humidity > 60 else (2 if humidity >= 40 else 3)
    wind_score = 1 if wind_speed < 10 else (2 if wind_speed <= 30 else 3)
    total = frp_score + humidity_score + wind_score
    if total <= 4:
        return "LOW"
    if total <= 7:
        return "MEDIUM"
    return "HIGH"
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_risk_scorer.py -v
```

Expected: 12 passed

- [ ] **Step 5: Commit**

```bash
git add app/risk_scorer.py tests/test_risk_scorer.py
git commit -m "feat: risk scorer using Open-Meteo weather and FRP"
```

---

### Task 7: Alert Sender Module

**Files:**
- Create: `app/alert_sender.py`
- Create: `tests/test_alert_sender.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_alert_sender.py`:

```python
from unittest.mock import patch
from app.alert_sender import _format_message, RISK_EMOJI, send_alert


def test_format_message_contains_coordinates():
    msg = _format_message(-0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    assert "-0.52" in msg
    assert "111.34" in msg


def test_format_message_contains_weather_and_frp():
    msg = _format_message(-0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    assert "67.3 MW" in msg
    assert "32%" in msg
    assert "28.0 km/h" in msg


def test_format_message_contains_risk_level():
    msg = _format_message(-0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    assert "HIGH" in msg


def test_format_message_contains_google_maps_link():
    msg = _format_message(-0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    assert "maps.google.com/?q=-0.52,111.34" in msg


def test_format_message_risk_emojis():
    for risk, emoji in RISK_EMOJI.items():
        msg = _format_message(0.5, 110.0, 5.0, 70.0, 5.0, risk)
        assert emoji in msg


def test_send_alert_triggers_asyncio_run():
    with patch('app.alert_sender.asyncio.run') as mock_run:
        send_alert('token', '@channel', -0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    mock_run.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_alert_sender.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Implement app/alert_sender.py**

```python
import asyncio
from datetime import datetime, timezone, timedelta
from telegram import Bot

WIB = timezone(timedelta(hours=7))

RISK_EMOJI = {'LOW': '🟡', 'MEDIUM': '🟠', 'HIGH': '🔴'}


def send_alert(bot_token: str, channel_id: str, lat: float, lon: float,
               frp: float, humidity: float, wind_speed: float, risk_level: str) -> None:
    text = _format_message(lat, lon, frp, humidity, wind_speed, risk_level)
    asyncio.run(_send(bot_token, channel_id, text, lat, lon))


def _format_message(lat: float, lon: float, frp: float, humidity: float,
                    wind_speed: float, risk_level: str) -> str:
    emoji = RISK_EMOJI[risk_level]
    now = datetime.now(WIB).strftime("%Y-%m-%d %H:%M WIB")
    maps_url = f"https://maps.google.com/?q={lat},{lon}"
    return (
        f"🔥 HOTSPOT TERDETEKSI\n"
        f"Lokasi  : {lat:.2f}°, {lon:.2f}°\n"
        f"FRP     : {frp:.1f} MW\n"
        f"Humidity: {humidity:.0f}%\n"
        f"Angin   : {wind_speed:.1f} km/h\n"
        f"─────────────────────\n"
        f"RISIKO  : {emoji} {risk_level}\n"
        f"Waktu   : {now}\n"
        f"Sumber  : NASA FIRMS VIIRS\n"
        f"📍 {maps_url}\n\n"
        f"⚠️ Deteksi berbasis satelit. Verifikasi lapangan tetap diperlukan."
    )


async def _send(bot_token: str, channel_id: str, text: str,
                lat: float, lon: float) -> None:
    async with Bot(token=bot_token) as bot:
        await bot.send_message(chat_id=channel_id, text=text)
        await bot.send_location(chat_id=channel_id, latitude=lat, longitude=lon)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_alert_sender.py -v
```

Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add app/alert_sender.py tests/test_alert_sender.py
git commit -m "feat: alert sender for Telegram channel broadcast"
```

---

### Task 8: Sheet Logger Module

**Files:**
- Create: `app/sheet_logger.py`
- Create: `tests/test_sheet_logger.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_sheet_logger.py`:

```python
from unittest.mock import patch, MagicMock
from app.sheet_logger import log_to_sheet


def test_log_appends_row_with_correct_fields():
    with patch('app.sheet_logger.Credentials') as MockCreds, \
         patch('app.sheet_logger.gspread.authorize') as mock_auth:

        mock_sheet = MagicMock()
        mock_auth.return_value.open_by_key.return_value.sheet1 = mock_sheet

        log_to_sheet('sheet_id', 'creds.json', -0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")

        mock_sheet.append_row.assert_called_once()
        row = mock_sheet.append_row.call_args[0][0]
        assert -0.52 in row
        assert 111.34 in row
        assert "HIGH" in row
        assert any("maps.google.com" in str(v) for v in row)


def test_log_opens_correct_sheet():
    with patch('app.sheet_logger.Credentials'), \
         patch('app.sheet_logger.gspread.authorize') as mock_auth:

        mock_client = MagicMock()
        mock_auth.return_value = mock_client

        log_to_sheet('my_sheet_id', 'creds.json', 0.5, 110.0, 10.0, 50.0, 15.0, "LOW")

        mock_client.open_by_key.assert_called_once_with('my_sheet_id')
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_sheet_logger.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Implement app/sheet_logger.py**

```python
from datetime import datetime, timezone, timedelta
import gspread
from google.oauth2.service_account import Credentials

_SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
_WIB = timezone(timedelta(hours=7))


def log_to_sheet(sheet_id: str, creds_path: str, lat: float, lon: float,
                 frp: float, humidity: float, wind_speed: float, risk_level: str) -> None:
    creds = Credentials.from_service_account_file(creds_path, scopes=_SCOPES)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(sheet_id).sheet1
    now = datetime.now(_WIB).strftime("%Y-%m-%d %H:%M WIB")
    maps_link = f"https://maps.google.com/?q={lat},{lon}"
    sheet.append_row([now, lat, lon, frp, f"{humidity:.0f}%",
                      f"{wind_speed:.1f}", risk_level, maps_link])
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_sheet_logger.py -v
```

Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add app/sheet_logger.py tests/test_sheet_logger.py
git commit -m "feat: Google Sheets logger for admin hotspot history"
```

---

### Task 9: Pipeline, Scheduler, and Main Entry Point

**Files:**
- Create: `app/scheduler.py`
- Create: `app/main.py`

No unit tests for these — they wire together already-tested modules. Verified by running the Docker container in Task 10.

- [ ] **Step 1: Create app/scheduler.py**

```python
import logging
from datetime import datetime, timezone

from app.database import init_db, save_hotspot
from app.fetcher import fetch_hotspots
from app.filter import filter_hotspots
from app.deduplicator import is_duplicate
from app.risk_scorer import get_weather, calculate_risk
from app.alert_sender import send_alert
from app.sheet_logger import log_to_sheet

logger = logging.getLogger(__name__)


def run_pipeline(config: dict) -> None:
    conn = init_db(config['db_path'])

    hotspots = fetch_hotspots(config['firms_api_key'])
    hotspots = filter_hotspots(hotspots)
    logger.info(f"Fetched {len(hotspots)} valid hotspots after filtering")

    alerted = 0
    for hotspot in hotspots:
        lat = hotspot['latitude']
        lon = hotspot['longitude']

        if is_duplicate(conn, lat, lon):
            continue

        try:
            weather = get_weather(lat, lon)
        except Exception as e:
            logger.warning(f"Weather fetch failed for ({lat},{lon}): {e} — using neutral fallback")
            weather = {'humidity': 50.0, 'wind_speed': 10.0}

        risk = calculate_risk(hotspot['frp'], weather['humidity'], weather['wind_speed'])
        alerted_at = datetime.now(timezone.utc).isoformat()

        send_alert(
            config['telegram_bot_token'],
            config['telegram_channel_id'],
            lat, lon, hotspot['frp'],
            weather['humidity'], weather['wind_speed'], risk,
        )

        save_hotspot(conn, lat, lon, hotspot['frp'], hotspot['confidence'],
                     risk, hotspot['acq_date'], alerted_at)

        try:
            log_to_sheet(
                config['google_sheet_id'],
                config['google_service_account_json'],
                lat, lon, hotspot['frp'],
                weather['humidity'], weather['wind_speed'], risk,
            )
        except Exception as e:
            logger.warning(f"Sheet logging failed: {e}")

        logger.info(f"Alerted hotspot ({lat:.2f}, {lon:.2f}) risk={risk}")
        alerted += 1

    logger.info(f"Pipeline complete — {alerted} new hotspot(s) alerted")
```

- [ ] **Step 2: Create app/main.py**

```python
import logging
import os
from apscheduler.schedulers.blocking import BlockingScheduler
from app.scheduler import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s — %(message)s',
)
logger = logging.getLogger(__name__)


def _get_config() -> dict:
    return {
        'firms_api_key': os.environ['FIRMS_API_KEY'],
        'telegram_bot_token': os.environ['TELEGRAM_BOT_TOKEN'],
        'telegram_channel_id': os.environ['TELEGRAM_CHANNEL_ID'],
        'google_sheet_id': os.environ['GOOGLE_SHEET_ID'],
        'google_service_account_json': os.environ['GOOGLE_SERVICE_ACCOUNT_JSON'],
        'db_path': os.path.join(
            os.environ.get('DATA_DIR', '/app/data'), 'karhutla.db'
        ),
    }


def main() -> None:
    config = _get_config()
    logger.info("Karhutla Detection System starting")

    run_pipeline(config)  # run once immediately on startup

    scheduler = BlockingScheduler()
    scheduler.add_job(run_pipeline, 'interval', hours=1, args=[config])
    logger.info("Scheduler started — pipeline runs every 1 hour")
    scheduler.start()


if __name__ == '__main__':
    main()
```

- [ ] **Step 3: Run all tests to confirm nothing is broken**

```bash
pytest tests/ -v
```

Expected: all previously passing tests still pass

- [ ] **Step 4: Commit**

```bash
git add app/scheduler.py app/main.py
git commit -m "feat: pipeline orchestration and scheduler entry point"
```

---

### Task 10: Docker Build and Smoke Test

- [ ] **Step 1: Copy .env.example to .env and fill in real values**

```bash
cp .env.example .env
```

Edit `.env` with actual values:
```
FIRMS_API_KEY=<your NASA MAP key from firms.modaps.eosdis.nasa.gov>
TELEGRAM_BOT_TOKEN=<your bot token from @BotFather>
TELEGRAM_CHANNEL_ID=<@your_channel or numeric ID>
GOOGLE_SHEET_ID=<ID from your Google Sheet URL>
GOOGLE_SERVICE_ACCOUNT_JSON=/app/credentials/service_account.json
```

- [ ] **Step 2: Place service_account.json in credentials/**

Download the JSON key from Google Cloud Console (IAM → Service Accounts → Keys) and save it as:
```
credentials/service_account.json
```

Share your Google Sheet with the service account email address (found in the JSON file under `client_email`).

- [ ] **Step 3: Build the Docker image**

```bash
docker-compose build
```

Expected: build completes without errors

- [ ] **Step 4: Run container and check startup logs**

```bash
docker-compose up
```

Expected log output within 30 seconds:
```
INFO app.main — Karhutla Detection System starting
INFO app.scheduler — Fetched N valid hotspots after filtering
INFO app.scheduler — Pipeline complete — N new hotspot(s) alerted
INFO app.main — Scheduler started — pipeline runs every 1 hour
```

- [ ] **Step 5: Verify database file was created on host**

```bash
ls data/
```

Expected: `karhutla.db` exists

- [ ] **Step 6: Verify Google Sheet has a header row**

Open your Google Sheet. If there are alerts, rows should appear with columns:
`timestamp | lat | lon | frp | humidity | wind | risk_level | maps_link`

If no fires are active, the sheet remains empty — this is normal.

- [ ] **Step 7: Run in detached mode**

```bash
docker-compose up -d
docker-compose logs -f
```

- [ ] **Step 8: Final commit**

```bash
git add .
git commit -m "chore: verified docker build and pipeline smoke test"
```

---

## API Keys Setup Checklist

Before Task 10, obtain these free credentials:

| Credential | Where to get | Notes |
|-----------|-------------|-------|
| `FIRMS_API_KEY` | [firms.modaps.eosdis.nasa.gov](https://firms.modaps.eosdis.nasa.gov/api/map_key/) | Register, get MAP key by email |
| `TELEGRAM_BOT_TOKEN` | Message @BotFather on Telegram | Send `/newbot` |
| `TELEGRAM_CHANNEL_ID` | Add bot as admin to your channel, use @channelname or run `getUpdates` | Bot must be channel admin |
| `GOOGLE_SHEET_ID` | From your sheet URL: `docs.google.com/spreadsheets/d/{THIS_PART}/edit` | |
| `service_account.json` | Google Cloud Console → IAM → Service Accounts → Create → Keys | Share sheet with `client_email` |

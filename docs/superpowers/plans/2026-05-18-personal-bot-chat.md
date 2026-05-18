# Personal Bot Chat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `/health` and `/recent` Telegram commands so the admin can personally query system status and recent hotspot data via the existing bot.

**Architecture:** Replace `BlockingScheduler` with `BackgroundScheduler` so `application.run_polling()` owns the main asyncio event loop. The pipeline's internal `asyncio.run()` calls remain safe because they execute in the scheduler's thread pool, separate from the bot's event loop. Shared state dict `{"last_run": None}` is updated after each pipeline run and read by `/health`.

**Tech Stack:** python-telegram-bot 20.7, APScheduler 3.10.4, SQLite (sqlite3), pytest-asyncio

---

## File Map

| File | Action | Responsibility |
|------|--------|---------------|
| `app/database.py` | Modify | Add `location_name` column migration, update `save_hotspot`, add `get_health_stats` + `get_recent_hotspots` |
| `app/scheduler.py` | Modify | Add `state` param to `run_pipeline`; pass `location_name` to `save_hotspot` |
| `app/bot.py` | Create | Admin guard, `/health` handler, `/recent` handler, `build_application` factory |
| `app/main.py` | Modify | Switch to `BackgroundScheduler`; wire `build_application` and `run_polling` |
| `tests/test_database.py` | Modify | Add tests for new column, `get_health_stats`, `get_recent_hotspots` |
| `tests/test_bot.py` | Create | Tests for admin guard and both command handlers |
| `requirements.txt` | Modify | Add `pytest-asyncio` |
| `pytest.ini` | Create | Set `asyncio_mode = auto` for async tests |
| `.env.example` | Modify | Add `TELEGRAM_ADMIN_ID` |

---

## Task 1: DB schema migration + save_hotspot update

**Files:**
- Modify: `app/database.py`
- Modify: `tests/test_database.py`

- [ ] **Step 1: Write failing tests for the schema change**

Add to `tests/test_database.py`:

```python
from app.database import init_db, save_hotspot


def test_init_creates_location_name_column():
    conn = init_db(':memory:')
    cursor = conn.execute("PRAGMA table_info(hotspots)")
    columns = [row[1] for row in cursor.fetchall()]
    assert 'location_name' in columns
    conn.close()


def test_init_migration_is_idempotent():
    conn = init_db(':memory:')
    conn2 = init_db(':memory:')  # second call must not raise
    conn.close()
    conn2.close()


def test_save_hotspot_stores_location_name():
    conn = init_db(':memory:')
    save_hotspot(conn, -0.52, 111.34, 67.3, 'h', 'HIGH',
                 '2026-05-17', '2026-05-17T07:30:00+00:00', 'Kab. Semarang, Jawa Tengah')
    cursor = conn.execute("SELECT location_name FROM hotspots")
    assert cursor.fetchone()[0] == 'Kab. Semarang, Jawa Tengah'
    conn.close()


def test_save_hotspot_location_name_defaults_to_null():
    conn = init_db(':memory:')
    save_hotspot(conn, -0.52, 111.34, 67.3, 'h', 'HIGH',
                 '2026-05-17', '2026-05-17T07:30:00+00:00')
    cursor = conn.execute("SELECT location_name FROM hotspots")
    assert cursor.fetchone()[0] is None
    conn.close()
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_database.py::test_init_creates_location_name_column tests/test_database.py::test_save_hotspot_stores_location_name -v
```

Expected: FAIL — `location_name` column does not exist yet.

- [ ] **Step 3: Update `app/database.py`**

Replace the full file content:

```python
import sqlite3
from datetime import datetime, timedelta, timezone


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
    try:
        conn.execute("ALTER TABLE hotspots ADD COLUMN location_name TEXT")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # column already exists
    return conn


def save_hotspot(conn: sqlite3.Connection, lat: float, lon: float, frp: float,
                 confidence: str, risk_level: str, detected_at: str,
                 alerted_at: str, location_name: str = None) -> None:
    conn.execute(
        "INSERT INTO hotspots "
        "(lat, lon, frp, confidence, risk_level, detected_at, alerted_at, location_name) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (lat, lon, frp, confidence, risk_level, detected_at, alerted_at, location_name)
    )
    conn.commit()


def get_health_stats(conn: sqlite3.Connection) -> dict:
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
    total_today = conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE date(alerted_at) = ?", (today,)
    ).fetchone()[0]
    count_6h = conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE alerted_at > ?", (cutoff,)
    ).fetchone()[0]
    return {'total_today': total_today, 'count_6h': count_6h}


def get_recent_hotspots(conn: sqlite3.Connection) -> list:
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
    cursor = conn.execute(
        "SELECT lat, lon, frp, risk_level, location_name, alerted_at "
        "FROM hotspots WHERE alerted_at > ? ORDER BY alerted_at DESC",
        (cutoff,)
    )
    return [
        {'lat': r[0], 'lon': r[1], 'frp': r[2], 'risk_level': r[3],
         'location_name': r[4], 'alerted_at': r[5]}
        for r in cursor.fetchall()
    ]
```

- [ ] **Step 4: Run all DB tests**

```
pytest tests/test_database.py -v
```

Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add app/database.py tests/test_database.py
git commit -m "feat: add location_name column and query functions to database"
```

---

## Task 2: New DB query function tests

**Files:**
- Modify: `tests/test_database.py`

- [ ] **Step 1: Write failing tests for `get_health_stats` and `get_recent_hotspots`**

Add to `tests/test_database.py`:

```python
from datetime import datetime, timezone, timedelta
from app.database import init_db, save_hotspot, get_health_stats, get_recent_hotspots


def test_get_health_stats_counts_today():
    conn = init_db(':memory:')
    today_ts = datetime.now(timezone.utc).isoformat()
    yesterday_ts = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', today_ts, 'Kalimantan')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', yesterday_ts, 'Sumatra')
    stats = get_health_stats(conn)
    assert stats['total_today'] == 1
    conn.close()


def test_get_health_stats_counts_6h():
    conn = init_db(':memory:')
    recent_ts = datetime.now(timezone.utc).isoformat()
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=7)).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', recent_ts, 'Kalimantan')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', old_ts, 'Sumatra')
    stats = get_health_stats(conn)
    assert stats['count_6h'] == 1
    conn.close()


def test_get_health_stats_empty_db():
    conn = init_db(':memory:')
    stats = get_health_stats(conn)
    assert stats == {'total_today': 0, 'count_6h': 0}
    conn.close()


def test_get_recent_hotspots_returns_within_6h():
    conn = init_db(':memory:')
    recent_ts = datetime.now(timezone.utc).isoformat()
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=7)).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', recent_ts, 'Kalimantan')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', old_ts, 'Sumatra')
    rows = get_recent_hotspots(conn)
    assert len(rows) == 1
    assert rows[0]['location_name'] == 'Kalimantan'
    conn.close()


def test_get_recent_hotspots_ordered_newest_first():
    conn = init_db(':memory:')
    t1 = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    t2 = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', t2, 'Sumatra')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', t1, 'Kalimantan')
    rows = get_recent_hotspots(conn)
    assert rows[0]['location_name'] == 'Kalimantan'
    conn.close()


def test_get_recent_hotspots_empty():
    conn = init_db(':memory:')
    rows = get_recent_hotspots(conn)
    assert rows == []
    conn.close()


def test_get_recent_hotspots_null_location_name():
    conn = init_db(':memory:')
    recent_ts = datetime.now(timezone.utc).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', recent_ts)
    rows = get_recent_hotspots(conn)
    assert rows[0]['location_name'] is None
    conn.close()
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_database.py::test_get_health_stats_counts_today tests/test_database.py::test_get_recent_hotspots_returns_within_6h -v
```

Expected: FAIL — `get_health_stats` and `get_recent_hotspots` not defined yet.

- [ ] **Step 3: Verify functions are already implemented (from Task 1)**

The functions were added in Task 1's `app/database.py`. Run:

```
pytest tests/test_database.py -v
```

Expected: all pass.

- [ ] **Step 4: Commit**

```bash
git add tests/test_database.py
git commit -m "test: add tests for get_health_stats and get_recent_hotspots"
```

---

## Task 3: Update scheduler.py

**Files:**
- Modify: `app/scheduler.py`

- [ ] **Step 1: Update `run_pipeline` to accept `state` and pass `location_name` to `save_hotspot`**

Replace `app/scheduler.py` full content:

```python
import logging
import time
from datetime import datetime, timezone

from app.database import init_db, save_hotspot
from app.fetcher import fetch_hotspots
from app.filter import filter_hotspots
from app.deduplicator import is_duplicate
from app.risk_scorer import get_weather, calculate_risk
from app.alert_sender import send_alert, send_methodology_note
from app.sheet_logger import log_to_sheet
from app.geocoder import get_location_name
from app.land_checker import is_on_land

logger = logging.getLogger(__name__)


def run_pipeline(config: dict, state: dict) -> None:
    conn = init_db(config['db_path'])
    try:
        try:
            hotspots = fetch_hotspots(config['firms_api_key'])
            hotspots = filter_hotspots(hotspots)
        except Exception as e:
            logger.error(f"Failed to fetch hotspots: {e}")
            return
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

            if is_on_land(lat, lon):
                location_name = get_location_name(lat, lon)
            else:
                location_name = "Perairan"

            try:
                send_alert(
                    config['telegram_bot_token'],
                    config['telegram_channel_id'],
                    lat, lon, hotspot['frp'],
                    weather['humidity'], weather['wind_speed'], risk,
                    location_name,
                )
            except Exception as e:
                logger.warning(f"Telegram alert failed for ({lat:.2f},{lon:.2f}): {e}")

            time.sleep(2)

            save_hotspot(conn, lat, lon, hotspot['frp'], hotspot['confidence'],
                         risk, hotspot['acq_date'], alerted_at, location_name)

            try:
                log_to_sheet(
                    config['google_sheet_id'],
                    config['google_service_account_json'],
                    lat, lon, hotspot['frp'],
                    weather['humidity'], weather['wind_speed'], risk,
                )
            except Exception as e:
                logger.warning(f"Sheet logging failed: {repr(e)}")

            logger.info(f"Alerted hotspot ({lat:.2f}, {lon:.2f}) risk={risk}")
            alerted += 1

        if alerted > 0:
            try:
                send_methodology_note(
                    config['telegram_bot_token'],
                    config['telegram_channel_id'],
                    alerted,
                )
            except Exception as e:
                logger.warning(f"Methodology note failed: {e}")

        state['last_run'] = datetime.now(timezone.utc)
        logger.info(f"Pipeline complete — {alerted} new hotspot(s) alerted")
    finally:
        conn.close()
```

- [ ] **Step 2: Run existing tests to confirm nothing broke**

```
pytest tests/ -v
```

Expected: all 53 original tests pass (scheduler has no test file; other tests are unaffected).

- [ ] **Step 3: Commit**

```bash
git add app/scheduler.py
git commit -m "feat: pass location_name to save_hotspot and track last_run in state"
```

---

## Task 4: Create app/bot.py with tests

**Files:**
- Create: `app/bot.py`
- Create: `tests/test_bot.py`
- Modify: `requirements.txt`
- Create: `pytest.ini`

- [ ] **Step 1: Add `pytest-asyncio` to requirements.txt**

Add the line to `requirements.txt`:

```
pytest-asyncio==0.23.6
```

- [ ] **Step 2: Create `pytest.ini`**

```ini
[pytest]
asyncio_mode = auto
```

- [ ] **Step 3: Write failing tests in `tests/test_bot.py`**

```python
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from app.bot import health_handler, recent_handler, _is_admin


def test_is_admin_true():
    update = MagicMock()
    update.effective_user.id = 12345
    assert _is_admin(update, 12345) is True


def test_is_admin_false():
    update = MagicMock()
    update.effective_user.id = 99999
    assert _is_admin(update, 12345) is False


async def test_health_unauthorized():
    update = MagicMock()
    update.effective_user.id = 99999
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    await health_handler(update, context)

    update.message.reply_text.assert_called_once_with("⛔ Unauthorized.")


async def test_recent_unauthorized():
    update = MagicMock()
    update.effective_user.id = 99999
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    await recent_handler(update, context)

    update.message.reply_text.assert_called_once_with("⛔ Unauthorized.")


async def test_health_authorized_shows_stats():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {
        'admin_id': 12345,
        'db_path': ':memory:',
        'state': {'last_run': None},
    }

    with patch('app.bot.get_health_stats', return_value={'total_today': 7, 'count_6h': 3}):
        with patch('app.bot.sqlite3.connect'):
            await health_handler(update, context)

    text = update.message.reply_text.call_args[0][0]
    assert "7" in text
    assert "3" in text
    assert "Belum jalan" in text


async def test_health_authorized_shows_last_run_time():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    last_run = datetime(2026, 5, 18, 7, 32, 0, tzinfo=timezone.utc)
    context = MagicMock()
    context.bot_data = {
        'admin_id': 12345,
        'db_path': ':memory:',
        'state': {'last_run': last_run},
    }

    with patch('app.bot.get_health_stats', return_value={'total_today': 1, 'count_6h': 1}):
        with patch('app.bot.sqlite3.connect'):
            await health_handler(update, context)

    text = update.message.reply_text.call_args[0][0]
    assert "14:32" in text  # UTC+7 = WIB


async def test_recent_authorized_empty():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    with patch('app.bot.get_recent_hotspots', return_value=[]):
        with patch('app.bot.sqlite3.connect'):
            await recent_handler(update, context)

    update.message.reply_text.assert_called_once_with("Tidak ada hotspot dalam 6 jam terakhir.")


async def test_recent_authorized_with_hotspots():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    alerted_at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    hotspots = [
        {'lat': -0.5, 'lon': 111.0, 'frp': 42.0, 'risk_level': 'HIGH',
         'location_name': 'Kab. Semarang, Jawa Tengah', 'alerted_at': alerted_at},
    ]

    with patch('app.bot.get_recent_hotspots', return_value=hotspots):
        with patch('app.bot.sqlite3.connect'):
            await recent_handler(update, context)

    text = update.message.reply_text.call_args[0][0]
    assert "Kab. Semarang, Jawa Tengah" in text
    assert "HIGH" in text


async def test_recent_null_location_name_falls_back_to_coords():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    alerted_at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    hotspots = [
        {'lat': -0.52, 'lon': 111.34, 'frp': 10.0, 'risk_level': 'LOW',
         'location_name': None, 'alerted_at': alerted_at},
    ]

    with patch('app.bot.get_recent_hotspots', return_value=hotspots):
        with patch('app.bot.sqlite3.connect'):
            await recent_handler(update, context)

    text = update.message.reply_text.call_args[0][0]
    assert "-0.52°" in text
    assert "111.34°" in text
```

- [ ] **Step 4: Run tests to verify they fail**

```
pip install pytest-asyncio==0.23.6
pytest tests/test_bot.py -v
```

Expected: FAIL — `app.bot` module does not exist.

- [ ] **Step 5: Create `app/bot.py`**

```python
import logging
import sqlite3
from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.constants import ParseMode

from app.database import get_health_stats, get_recent_hotspots

WIB = timezone(timedelta(hours=7))
RISK_EMOJI = {'LOW': '🟡', 'MEDIUM': '🟠', 'HIGH': '🔴'}
logger = logging.getLogger(__name__)


def _is_admin(update: Update, admin_id: int) -> bool:
    return update.effective_user.id == admin_id


async def health_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    admin_id = context.bot_data['admin_id']
    if not _is_admin(update, admin_id):
        await update.message.reply_text("⛔ Unauthorized.")
        return

    db_path = context.bot_data['db_path']
    state = context.bot_data['state']

    try:
        conn = sqlite3.connect(db_path)
        stats = get_health_stats(conn)
        conn.close()
    except Exception as e:
        logger.error(f"DB error in /health: {e}")
        await update.message.reply_text("⚠️ Gagal membaca database.")
        return

    last_run = state.get('last_run')
    if last_run:
        last_run_str = last_run.astimezone(WIB).strftime('%Y-%m-%d %H:%M WIB')
    else:
        last_run_str = 'Belum jalan'

    text = (
        f"✅ <b>System Health</b>\n\n"
        f"⏱ Last pipeline         : {last_run_str}\n"
        f"📊 Hotspot hari ini      : {stats['total_today']}\n"
        f"🔥 Dalam 6 jam terakhir  : {stats['count_6h']}\n"
        f"⚙️ Scheduler             : Running"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def recent_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    admin_id = context.bot_data['admin_id']
    if not _is_admin(update, admin_id):
        await update.message.reply_text("⛔ Unauthorized.")
        return

    db_path = context.bot_data['db_path']

    try:
        conn = sqlite3.connect(db_path)
        hotspots = get_recent_hotspots(conn)
        conn.close()
    except Exception as e:
        logger.error(f"DB error in /recent: {e}")
        await update.message.reply_text("⚠️ Gagal membaca database.")
        return

    if not hotspots:
        await update.message.reply_text("Tidak ada hotspot dalam 6 jam terakhir.")
        return

    lines = [f"📋 <b>Hotspot dalam 6 jam terakhir ({len(hotspots)} titik)</b>\n"]
    for i, h in enumerate(hotspots, 1):
        emoji = RISK_EMOJI.get(h['risk_level'], '❓')
        loc = h['location_name'] if h['location_name'] else f"{h['lat']:.2f}°, {h['lon']:.2f}°"
        alerted_wib = datetime.fromisoformat(h['alerted_at']).astimezone(WIB).strftime('%H:%M WIB')
        lines.append(f"{i}. {emoji} {h['risk_level']} — {loc} — {alerted_wib}")

    await update.message.reply_text('\n'.join(lines), parse_mode=ParseMode.HTML)


def build_application(bot_token: str, admin_id: int, db_path: str, state: dict) -> Application:
    app = Application.builder().token(bot_token).build()
    app.bot_data['admin_id'] = admin_id
    app.bot_data['db_path'] = db_path
    app.bot_data['state'] = state
    app.add_handler(CommandHandler('health', health_handler))
    app.add_handler(CommandHandler('recent', recent_handler))
    return app
```

- [ ] **Step 6: Run bot tests**

```
pytest tests/test_bot.py -v
```

Expected: all pass.

- [ ] **Step 7: Run full test suite**

```
pytest tests/ -v
```

Expected: all tests pass.

- [ ] **Step 8: Commit**

```bash
git add app/bot.py tests/test_bot.py requirements.txt pytest.ini
git commit -m "feat: add Telegram bot command handlers for /health and /recent"
```

---

## Task 5: Update main.py

**Files:**
- Modify: `app/main.py`

- [ ] **Step 1: Rewrite `app/main.py`**

```python
import logging
import os
from apscheduler.schedulers.background import BackgroundScheduler

from app.scheduler import run_pipeline
from app.bot import build_application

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
        'telegram_admin_id': int(os.environ['TELEGRAM_ADMIN_ID']),
        'db_path': os.path.join(
            os.environ.get('DATA_DIR', '/app/data'), 'karhutla.db'
        ),
    }


def main() -> None:
    config = _get_config()
    logger.info("Karhutla Detection System starting")

    state = {'last_run': None}

    run_pipeline(config, state)

    scheduler = BackgroundScheduler()
    scheduler.add_job(run_pipeline, 'interval', hours=1, args=[config, state])
    scheduler.start()
    logger.info("Scheduler started — pipeline runs every 1 hour")

    application = build_application(
        config['telegram_bot_token'],
        config['telegram_admin_id'],
        config['db_path'],
        state,
    )
    logger.info("Bot polling started — waiting for commands")
    try:
        application.run_polling()
    finally:
        scheduler.shutdown()


if __name__ == '__main__':
    main()
```

- [ ] **Step 2: Run full test suite to confirm nothing regressed**

```
pytest tests/ -v
```

Expected: all tests pass.

- [ ] **Step 3: Commit**

```bash
git add app/main.py
git commit -m "feat: switch to BackgroundScheduler and wire Telegram bot polling"
```

---

## Task 6: Update .env.example

**Files:**
- Modify: `.env.example`

- [ ] **Step 1: Add `TELEGRAM_ADMIN_ID` to `.env.example`**

The file currently has:

```
FIRMS_API_KEY=
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHANNEL_ID=
GOOGLE_SHEET_ID=
GOOGLE_SERVICE_ACCOUNT_JSON=
DATA_DIR=
```

Add the new variable after `TELEGRAM_CHANNEL_ID`:

```
FIRMS_API_KEY=
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHANNEL_ID=
TELEGRAM_ADMIN_ID=
GOOGLE_SHEET_ID=
GOOGLE_SERVICE_ACCOUNT_JSON=
DATA_DIR=
```

- [ ] **Step 2: Commit**

```bash
git add .env.example
git commit -m "chore: add TELEGRAM_ADMIN_ID to .env.example"
```

---

## Self-Review Checklist

- [x] **Spec coverage:** Security guard ✅, `/health` ✅, `/recent` ✅, `location_name` column ✅, DB migration ✅, shared state ✅, `TELEGRAM_ADMIN_ID` env var ✅, error handling ✅
- [x] **No placeholders:** All steps have concrete code
- [x] **Type consistency:** `state: dict` used consistently across `run_pipeline`, `build_application`, `main()`; `get_health_stats`/`get_recent_hotspots` signatures match their test usages
- [x] **`run_pipeline` signature change:** Updated in scheduler.py (Task 3) and main.py (Task 5) — both pass `state`

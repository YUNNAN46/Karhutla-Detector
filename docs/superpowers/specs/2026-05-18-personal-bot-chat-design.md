# Personal Bot Chat — Design Spec
Date: 2026-05-18

## Overview

Add personal Telegram bot chat capability so the producer (admin) can query system status and recent hotspot data directly via the existing bot. Only the admin can use these commands; all others are silently rejected.

## Architecture

Replace `BlockingScheduler` with `BackgroundScheduler` so the pipeline runs as a background thread. The `python-telegram-bot` Application's `run_polling()` becomes the main blocking call, owning the asyncio event loop. The pipeline's internal `asyncio.run()` calls (in `alert_sender.py`) are unaffected because they run inside the scheduler's thread pool, separate from the bot's event loop.

**Startup sequence in `main.py`:**
1. Load config (including `TELEGRAM_ADMIN_ID`)
2. `run_pipeline(config)` — once immediately on startup
3. `BackgroundScheduler.start()` — pipeline every 1 hour in background thread
4. `application.run_polling()` — bot becomes the main blocking loop

**Shared state:** A dict `{"last_run": None}` is updated by the scheduler after each pipeline run and read by the `/health` command handler.

## Files Changed

| File | Change |
|------|--------|
| `app/main.py` | `BlockingScheduler` → `BackgroundScheduler`; wire bot application |
| `app/bot.py` | New — admin guard + `/health` and `/recent` command handlers |
| `app/database.py` | Add `location_name TEXT` column to `hotspots`; add `get_health_stats()` and `get_recent_hotspots()` |
| `app/scheduler.py` | Pass `location_name` to `save_hotspot()` |
| `.env.example` | Add `TELEGRAM_ADMIN_ID` |

## Environment Variables

```
TELEGRAM_ADMIN_ID=   # Telegram user ID of the admin (integer)
```

## Security

Every incoming update checks `update.effective_user.id == int(TELEGRAM_ADMIN_ID)`. If the check fails, the bot replies `"⛔ Unauthorized."` and returns immediately. No further processing occurs.

## Database Changes

Add column `location_name TEXT` to `hotspots` table via `ALTER TABLE` migration on startup (if column does not exist). `save_hotspot()` gains a `location_name` parameter. Existing rows will have `NULL` for this column, which is acceptable.

## Commands

### `/health`

Returns full system status:

```
✅ System Health

⏱ Last pipeline    : 2026-05-18 14:32 WIB
📊 Hotspot hari ini : 7
🔥 Dalam 6 jam terakhir : 3
⚙️ Scheduler        : Running
```

- `last_run` sourced from shared state dict (reset on container restart)
- `total_today` and `count_6h` queried from SQLite

### `/recent`

Returns all hotspots alerted in the last 6 hours, ordered newest first:

```
📋 Hotspot dalam 6 jam terakhir (5 titik)

1. 🔴 HIGH — Kab. Semarang, Jawa Tengah — 14:32 WIB
2. 🟠 MEDIUM — Perairan — 13:45 WIB
3. 🟡 LOW — Kab. Barito Selatan, Kalimantan Tengah — 12:10 WIB
```

If no hotspots: `"Tidak ada hotspot dalam 6 jam terakhir."`

`location_name` is read directly from the DB (stored during pipeline run). If `NULL` (legacy row), fall back to `"{lat:.2f}°, {lon:.2f}°"`.

## Query Functions (database.py)

**`get_health_stats(conn) -> dict`**
```python
{
    "total_today": int,   # COUNT where date(alerted_at) = today UTC
    "count_6h": int,      # COUNT where alerted_at > now-6h UTC
}
```

**`get_recent_hotspots(conn) -> list[dict]`**
Returns all rows where `alerted_at > now-6h UTC`, ordered by `alerted_at DESC`. Each dict has: `lat, lon, frp, risk_level, location_name, alerted_at`.

## Error Handling

- If DB query fails in a command handler, reply with `"⚠️ Gagal membaca database."` and log the exception.
- If `TELEGRAM_ADMIN_ID` is missing from env, raise at startup (same pattern as other required env vars).

## Testing

Existing 53 tests are unaffected. New unit tests cover:
- `get_health_stats` — mock DB, check counts
- `get_recent_hotspots` — mock DB, check filtering and ordering
- Bot command handlers — mock `update.effective_user.id` for auth check (admin + non-admin cases)

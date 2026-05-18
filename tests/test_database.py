import os
import sqlite3
import tempfile
import pytest
from datetime import datetime, timezone, timedelta
from app.database import init_db, save_hotspot, get_health_stats, get_recent_hotspots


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


def test_init_creates_location_name_column():
    conn = init_db(':memory:')
    cursor = conn.execute("PRAGMA table_info(hotspots)")
    columns = [row[1] for row in cursor.fetchall()]
    assert 'location_name' in columns
    conn.close()


def test_init_migration_is_idempotent():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        conn = init_db(db_path)
        conn.close()
        conn2 = init_db(db_path)  # column already exists — must not raise
        conn2.close()
    finally:
        os.unlink(db_path)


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


def test_get_health_stats_counts_today():
    conn = init_db(':memory:')
    today_date = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    today_ts = f"{today_date}T12:00:00+00:00"  # pin to midday — safe across midnight
    yesterday_ts = (datetime.now(timezone.utc) - timedelta(days=2)).strftime('%Y-%m-%d') + 'T12:00:00+00:00'
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', today_ts, 'Kalimantan')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', yesterday_ts, 'Sumatra')
    stats = get_health_stats(conn)
    assert stats['total_today'] == 1
    conn.close()


def test_get_health_stats_counts_6h():
    conn = init_db(':memory:')
    recent_ts = datetime.now(timezone.utc).isoformat()
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat()  # 12h margin avoids 6h boundary race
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
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', recent_ts, 'Kalimantan')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', old_ts, 'Sumatra')
    rows = get_recent_hotspots(conn)
    assert len(rows) == 1
    assert rows[0]['location_name'] == 'Kalimantan'
    assert rows[0]['risk_level'] == 'HIGH'
    conn.close()


def test_get_recent_hotspots_ordered_newest_first():
    conn = init_db(':memory:')
    t1 = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    t2 = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    save_hotspot(conn, -0.5, 111.0, 10.0, 'h', 'HIGH', '2026-05-17', t2, 'Sumatra')
    save_hotspot(conn, -0.6, 112.0, 5.0, 'n', 'LOW', '2026-05-16', t1, 'Kalimantan')
    rows = get_recent_hotspots(conn)
    assert rows[0]['location_name'] == 'Kalimantan'
    assert rows[1]['location_name'] == 'Sumatra'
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

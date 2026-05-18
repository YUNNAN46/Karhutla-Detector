import os
import sqlite3
import tempfile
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

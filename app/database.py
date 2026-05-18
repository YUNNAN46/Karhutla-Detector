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

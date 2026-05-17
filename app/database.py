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

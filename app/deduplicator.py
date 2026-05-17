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

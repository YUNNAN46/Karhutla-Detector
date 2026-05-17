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

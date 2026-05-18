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


def test_is_admin_none_user():
    update = MagicMock()
    update.effective_user = None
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
    assert "maps.google.com/?q=-0.5,111.0" in text


async def test_health_db_error_replies_error_message():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    with patch('app.bot.sqlite3.connect', side_effect=Exception("DB down")):
        await health_handler(update, context)

    update.message.reply_text.assert_called_once_with("⚠️ Gagal membaca database.")


async def test_recent_db_error_replies_error_message():
    update = MagicMock()
    update.effective_user.id = 12345
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.bot_data = {'admin_id': 12345, 'db_path': ':memory:', 'state': {}}

    with patch('app.bot.sqlite3.connect', side_effect=Exception("DB down")):
        await recent_handler(update, context)

    update.message.reply_text.assert_called_once_with("⚠️ Gagal membaca database.")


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

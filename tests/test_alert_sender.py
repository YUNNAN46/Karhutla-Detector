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


def test_format_message_contains_location_name():
    msg = _format_message(-0.52, 111.34, 67.3, 32.0, 28.0, "HIGH", "Kalimantan Barat")
    assert "Kalimantan Barat" in msg


def test_format_message_default_location_name():
    msg = _format_message(-0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    assert "Indonesia" in msg


def test_send_alert_triggers_asyncio_run():
    with patch('app.alert_sender.asyncio.run') as mock_run:
        send_alert('token', '@channel', -0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")
    mock_run.assert_called_once()

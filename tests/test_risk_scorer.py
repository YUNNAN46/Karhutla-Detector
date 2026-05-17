import pytest
from unittest.mock import patch, Mock
from app.risk_scorer import calculate_risk, get_weather


def test_all_low_factors_returns_low():
    assert calculate_risk(frp=5.0, humidity=70.0, wind_speed=5.0) == "LOW"


def test_all_high_factors_returns_high():
    assert calculate_risk(frp=100.0, humidity=30.0, wind_speed=40.0) == "HIGH"


def test_medium_factors_returns_medium():
    assert calculate_risk(frp=20.0, humidity=50.0, wind_speed=20.0) == "MEDIUM"


def test_frp_boundary_10_is_medium_score():
    assert calculate_risk(frp=10.0, humidity=70.0, wind_speed=5.0) == "LOW"


def test_frp_boundary_50_is_medium_score():
    assert calculate_risk(frp=50.0, humidity=70.0, wind_speed=5.0) == "LOW"


def test_frp_above_50_is_high_score():
    assert calculate_risk(frp=51.0, humidity=70.0, wind_speed=5.0) == "MEDIUM"


def test_humidity_boundary_40_is_medium_score():
    assert calculate_risk(frp=5.0, humidity=40.0, wind_speed=5.0) == "LOW"


def test_humidity_below_40_is_high_score():
    assert calculate_risk(frp=5.0, humidity=39.0, wind_speed=5.0) == "MEDIUM"


def test_wind_boundary_30_is_medium_score():
    assert calculate_risk(frp=5.0, humidity=70.0, wind_speed=30.0) == "LOW"


def test_wind_above_30_is_high_score():
    assert calculate_risk(frp=5.0, humidity=70.0, wind_speed=31.0) == "MEDIUM"


_METEO_RESPONSE = {
    "current": {
        "relative_humidity_2m": 45,
        "wind_speed_10m": 15.2
    }
}


def test_get_weather_returns_humidity_and_wind():
    mock = Mock()
    mock.json.return_value = _METEO_RESPONSE
    mock.raise_for_status = Mock()
    with patch('app.risk_scorer.requests.get', return_value=mock):
        result = get_weather(-0.52, 111.34)
    assert result == {'humidity': 45, 'wind_speed': 15.2}


def test_get_weather_raises_on_http_error():
    mock = Mock()
    mock.raise_for_status.side_effect = Exception("HTTP 500")
    with patch('app.risk_scorer.requests.get', return_value=mock):
        with pytest.raises(Exception, match="HTTP 500"):
            get_weather(-0.52, 111.34)

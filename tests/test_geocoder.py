from unittest.mock import patch, MagicMock
from app.geocoder import get_location_name


def _mock_response(address: dict) -> MagicMock:
    resp = MagicMock()
    resp.json.return_value = {'address': address}
    return resp


def test_returns_state_when_present():
    with patch('app.geocoder.requests.get', return_value=_mock_response({'state': 'Kalimantan Barat'})):
        assert get_location_name(-0.52, 111.34) == 'Kalimantan Barat'


def test_falls_back_through_fields():
    with patch('app.geocoder.requests.get', return_value=_mock_response({'county': 'Kapuas Hulu'})):
        assert get_location_name(-0.52, 111.34) == 'Kapuas Hulu'


def test_falls_back_to_indonesia_on_empty_address():
    with patch('app.geocoder.requests.get', return_value=_mock_response({})):
        assert get_location_name(-0.52, 111.34) == 'Indonesia'


def test_falls_back_to_indonesia_on_request_error():
    with patch('app.geocoder.requests.get', side_effect=Exception("timeout")):
        assert get_location_name(-0.52, 111.34) == 'Indonesia'

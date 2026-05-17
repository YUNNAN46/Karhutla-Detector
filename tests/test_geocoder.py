from unittest.mock import patch, MagicMock
from app.geocoder import get_location_name


def _mock_response(address: dict) -> MagicMock:
    resp = MagicMock()
    resp.json.return_value = {'address': address}
    return resp


def test_returns_city_and_state():
    with patch('app.geocoder.requests.get', return_value=_mock_response(
        {'city': 'Kota Semarang', 'state': 'Jawa Tengah'}
    )):
        assert get_location_name(-6.99, 110.42) == 'Kota Semarang, Jawa Tengah'


def test_returns_city_without_kota_prefix_and_state():
    with patch('app.geocoder.requests.get', return_value=_mock_response(
        {'city': 'Palembang', 'state': 'Sumatera Selatan'}
    )):
        assert get_location_name(-2.92, 104.74) == 'Palembang, Sumatera Selatan'


def test_returns_kabupaten_prefixed_county_and_state():
    with patch('app.geocoder.requests.get', return_value=_mock_response(
        {'county': 'Kabupaten Semarang', 'state': 'Jawa Tengah'}
    )):
        assert get_location_name(-7.22, 110.42) == 'Kab. Semarang, Jawa Tengah'


def test_returns_kab_prefix_for_bare_county():
    with patch('app.geocoder.requests.get', return_value=_mock_response(
        {'county': 'Melawi', 'state': 'Kalimantan Barat'}
    )):
        assert get_location_name(-0.52, 111.34) == 'Kab. Melawi, Kalimantan Barat'


def test_returns_state_only_when_no_city_or_county():
    with patch('app.geocoder.requests.get', return_value=_mock_response(
        {'state': 'Kalimantan Barat'}
    )):
        assert get_location_name(-0.52, 111.34) == 'Kalimantan Barat'


def test_falls_back_to_indonesia_on_empty_address():
    with patch('app.geocoder.requests.get', return_value=_mock_response({})):
        assert get_location_name(-0.52, 111.34) == 'Indonesia'


def test_falls_back_to_indonesia_on_request_error():
    with patch('app.geocoder.requests.get', side_effect=Exception("timeout")):
        assert get_location_name(-0.52, 111.34) == 'Indonesia'

import pytest
from unittest.mock import patch, Mock
from app.fetcher import fetch_hotspots

SAMPLE_CSV = (
    "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,"
    "satellite,instrument,confidence,version,bright_ti5,frp,daynight\n"
    "-0.52,111.34,321.5,0.4,0.4,2026-05-17,0730,N,VIIRS,h,2.0NRT,289.1,67.3,D\n"
    "1.20,103.80,315.2,0.4,0.4,2026-05-17,0730,N,VIIRS,l,2.0NRT,285.0,5.1,D\n"
)


def _mock_response(text):
    mock = Mock()
    mock.text = text
    mock.raise_for_status = Mock()
    return mock


def test_fetch_returns_list_of_dicts():
    with patch('app.fetcher.requests.get', return_value=_mock_response(SAMPLE_CSV)):
        result = fetch_hotspots('test_key')
    assert isinstance(result, list)
    assert len(result) == 2


def test_fetch_parses_lat_lon_frp():
    with patch('app.fetcher.requests.get', return_value=_mock_response(SAMPLE_CSV)):
        result = fetch_hotspots('test_key')
    assert result[0]['latitude'] == -0.52
    assert result[0]['longitude'] == 111.34
    assert result[0]['frp'] == 67.3


def test_fetch_parses_confidence_and_date():
    with patch('app.fetcher.requests.get', return_value=_mock_response(SAMPLE_CSV)):
        result = fetch_hotspots('test_key')
    assert result[0]['confidence'] == 'h'
    assert result[0]['acq_date'] == '2026-05-17'
    assert result[0]['acq_time'] == '0730'


def test_fetch_raises_on_http_error():
    mock = _mock_response('')
    mock.raise_for_status.side_effect = Exception("HTTP 403")
    with patch('app.fetcher.requests.get', return_value=mock):
        with pytest.raises(Exception, match="HTTP 403"):
            fetch_hotspots('bad_key')

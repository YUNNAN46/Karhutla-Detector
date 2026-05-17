import requests

_NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"


def get_location_name(lat: float, lon: float) -> str:
    try:
        response = requests.get(
            _NOMINATIM_URL,
            params={'lat': lat, 'lon': lon, 'format': 'json'},
            headers={'User-Agent': 'KarhutlaDetector/1.0'},
            timeout=5,
        )
        response.raise_for_status()
        address = response.json().get('address', {})
        return (
            address.get('state')
            or address.get('province')
            or address.get('county')
            or address.get('city')
            or 'Indonesia'
        )
    except Exception:
        return 'Indonesia'

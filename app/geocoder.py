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

        state = address.get('state') or address.get('province')
        city = address.get('city')
        county = address.get('county')

        if city:
            sub = city  # e.g. "Kota Semarang" or "Palembang"
        elif county:
            # Nominatim returns "Kabupaten Semarang" or bare "Melawi"
            sub = 'Kab. ' + (county[len('Kabupaten '):] if county.startswith('Kabupaten ') else county)
        else:
            sub = None

        if sub and state:
            return f"{sub}, {state}"
        return state or 'Indonesia'
    except Exception:
        return 'Indonesia'

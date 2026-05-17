import csv
import io
import requests

_FIRMS_URL = (
    "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    "/{key}/VIIRS_SNPP_NRT/95.0,-11.0,141.0,6.0/1"
)


def fetch_hotspots(api_key: str) -> list[dict]:
    url = _FIRMS_URL.format(key=api_key)
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    reader = csv.DictReader(io.StringIO(response.text))
    return [
        {
            'latitude': float(row['latitude']),
            'longitude': float(row['longitude']),
            'frp': float(row['frp']) if row.get('frp') else 0.0,
            'confidence': row['confidence'],
            'acq_date': row['acq_date'],
            'acq_time': row['acq_time'],
        }
        for row in reader
    ]

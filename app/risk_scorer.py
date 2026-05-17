import requests

_OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def get_weather(lat: float, lon: float) -> dict:
    response = requests.get(
        _OPEN_METEO_URL,
        params={
            'latitude': lat,
            'longitude': lon,
            'current': 'relative_humidity_2m,wind_speed_10m',
            'wind_speed_unit': 'kmh',
        },
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()
    return {
        'humidity': data['current']['relative_humidity_2m'],
        'wind_speed': data['current']['wind_speed_10m'],
    }


def calculate_risk(frp: float, humidity: float, wind_speed: float) -> str:
    frp_score = 1 if frp < 10 else (2 if frp <= 50 else 3)
    humidity_score = 1 if humidity > 60 else (2 if humidity >= 40 else 3)
    wind_score = 1 if wind_speed < 10 else (2 if wind_speed <= 30 else 3)
    total = frp_score + humidity_score + wind_score
    if total <= 4:
        return "LOW"
    if total <= 7:
        return "MEDIUM"
    return "HIGH"

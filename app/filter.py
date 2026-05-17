_LAT_MIN, _LAT_MAX = -11.0, 6.0
_LON_MIN, _LON_MAX = 95.0, 141.0


def filter_hotspots(hotspots: list[dict]) -> list[dict]:
    return [h for h in hotspots if _is_valid(h)]


def _is_valid(hotspot: dict) -> bool:
    return (
        hotspot['confidence'] in ('n', 'h')
        and _LAT_MIN <= hotspot['latitude'] <= _LAT_MAX
        and _LON_MIN <= hotspot['longitude'] <= _LON_MAX
    )

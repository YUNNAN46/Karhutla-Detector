import json
import logging
from pathlib import Path

from shapely.geometry import Point, shape

_GEOJSON_PATH = Path(__file__).parent.parent / 'indonesia.geojson'
_geometries = None

logger = logging.getLogger(__name__)


def _load_geometries():
    global _geometries
    if _geometries is None:
        with open(_GEOJSON_PATH) as f:
            data = json.load(f)
        _geometries = [shape(feature['geometry']).buffer(0.05) for feature in data['features']]
        logger.info("Indonesia land polygon loaded")
    return _geometries


def is_on_land(lat: float, lon: float) -> bool:
    try:
        geometries = _load_geometries()
        if not geometries:
            logger.warning("No land geometries loaded — assuming land")
            return True
        point = Point(lon, lat)
        return any(geom.contains(point) for geom in geometries)
    except Exception as e:
        logger.warning(f"Land check failed for ({lat},{lon}): {repr(e)} — assuming land")
        return True

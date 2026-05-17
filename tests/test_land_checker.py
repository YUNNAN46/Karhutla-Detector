from unittest.mock import patch
from shapely.geometry import Polygon
import app.land_checker as lc


_FAKE_POLYGON = Polygon([(100, -10), (141, -10), (141, 6), (100, 6)])


def test_is_on_land_returns_true_for_land_coordinate():
    with patch.object(lc, '_load_geometries', return_value=[_FAKE_POLYGON]):
        assert lc.is_on_land(-0.52, 111.34) is True


def test_is_on_land_returns_false_for_sea_coordinate():
    with patch.object(lc, '_load_geometries', return_value=[_FAKE_POLYGON]):
        assert lc.is_on_land(-0.52, 95.0) is False


def test_is_on_land_fallback_to_true_on_error():
    with patch.object(lc, '_load_geometries', side_effect=Exception("file not found")):
        assert lc.is_on_land(-0.52, 111.34) is True

from app.filter import filter_hotspots


def _hotspot(lat=0.5, lon=110.0, confidence='h'):
    return {'latitude': lat, 'longitude': lon, 'frp': 20.0,
            'confidence': confidence, 'acq_date': '2026-05-17', 'acq_time': '0730'}


def test_keeps_nominal_confidence():
    assert len(filter_hotspots([_hotspot(confidence='n')])) == 1


def test_keeps_high_confidence():
    assert len(filter_hotspots([_hotspot(confidence='h')])) == 1


def test_removes_low_confidence():
    assert filter_hotspots([_hotspot(confidence='l')]) == []


def test_removes_latitude_above_indonesia():
    assert filter_hotspots([_hotspot(lat=7.0)]) == []


def test_removes_latitude_below_indonesia():
    assert filter_hotspots([_hotspot(lat=-12.0)]) == []


def test_removes_longitude_outside_indonesia():
    assert filter_hotspots([_hotspot(lon=90.0)]) == []


def test_keeps_boundary_coordinates():
    assert len(filter_hotspots([_hotspot(lat=-11.0, lon=95.0)])) == 1
    assert len(filter_hotspots([_hotspot(lat=6.0, lon=141.0)])) == 1


def test_filters_mixed_list():
    hotspots = [
        _hotspot(confidence='h'),
        _hotspot(confidence='l'),
        _hotspot(lat=20.0),
    ]
    assert len(filter_hotspots(hotspots)) == 1

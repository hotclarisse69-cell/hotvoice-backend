from app.services.geofence import haversine_distance, check_safe_zones
from unittest.mock import MagicMock


def make_zone(lat, lon, radius=200, active=True):
    z = MagicMock()
    z.latitude = lat
    z.longitude = lon
    z.radius_meters = radius
    z.active = active
    return z


def test_distance_same_point():
    assert haversine_distance(0, 0, 0, 0) == 0.0


def test_distance_known():
    # Paris → Lyon ≈ 392 km
    d = haversine_distance(48.8566, 2.3522, 45.7640, 4.8357)
    assert 390_000 < d < 395_000


def test_inside_zone():
    zone = make_zone(48.8566, 2.3522, radius=500)
    safe, violated = check_safe_zones(48.8566, 2.3522, [zone])
    assert safe is True
    assert violated == []


def test_outside_zone():
    zone = make_zone(48.8566, 2.3522, radius=100)
    safe, violated = check_safe_zones(48.860, 2.360, [zone])
    assert safe is False
    assert len(violated) == 1


def test_no_zones():
    safe, violated = check_safe_zones(48.8566, 2.3522, [])
    assert safe is True
    assert violated == []

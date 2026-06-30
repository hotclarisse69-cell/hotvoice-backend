import math
from typing import List, Tuple
from app.models.models import SafeZone


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance in meters between two GPS coordinates."""
    R = 6_371_000  # Earth radius in meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def check_safe_zones(lat: float, lon: float, zones: List[SafeZone]) -> Tuple[bool, List[SafeZone]]:
    """
    Returns (all_safe, violated_zones).
    all_safe=True if user is inside at least one active zone OR no zones defined.
    """
    active = [z for z in zones if z.active]
    if not active:
        return True, []
    violated = []
    for zone in active:
        dist = haversine_distance(lat, lon, zone.latitude, zone.longitude)
        if dist > zone.radius_meters:
            violated.append(zone)
    inside_any = len(violated) < len(active)
    return inside_any, violated

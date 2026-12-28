from math import asin, cos, radians, sin, sqrt


def distance_meters(lat: float, lng: float, other_lat: float, other_lng: float) -> float:
    """Return straight-line distance between two latitude/longitude pairs."""
    latitude, longitude, target_latitude, target_longitude = map(
        radians, (lat, lng, other_lat, other_lng)
    )
    chord = (
        sin((target_latitude - latitude) / 2) ** 2
        + cos(latitude) * cos(target_latitude) * sin((target_longitude - longitude) / 2) ** 2
    )
    return 2 * 6_371_000 * asin(sqrt(min(1.0, max(0.0, chord))))

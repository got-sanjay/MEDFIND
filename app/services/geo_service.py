import math
from typing import Any


def calculate_haversine_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """
    Calculate the great-circle distance between two geographic coordinates
    on Earth using the Haversine formula.

    Args:
        lat1: Latitude of point 1 in decimal degrees.
        lon1: Longitude of point 1 in decimal degrees.
        lat2: Latitude of point 2 in decimal degrees.
        lon2: Longitude of point 2 in decimal degrees.

    Returns:
        Great-circle distance in kilometers rounded to 2 decimal places.
    """
    earth_radius_km = 6371.0

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    distance = earth_radius_km * c
    return round(distance, 2)


def filter_and_sort_by_proximity(
    records: list[dict[str, Any]],
    user_lat: float,
    user_lon: float,
    max_radius_km: float,
) -> list[dict[str, Any]]:
    """
    Calculates distance for each record with latitude/longitude keys,
    filters records within `max_radius_km`, and sorts ascending by distance.
    """
    results: list[dict[str, Any]] = []

    for record in records:
        pharmacy_lat = float(record["latitude"])
        pharmacy_lon = float(record["longitude"])

        distance = calculate_haversine_distance(
            lat1=user_lat,
            lon1=user_lon,
            lat2=pharmacy_lat,
            lon2=pharmacy_lon,
        )

        if distance <= max_radius_km:
            enriched_record = {**record, "distance_km": distance}
            results.append(enriched_record)

    results.sort(key=lambda item: item["distance_km"])
    return results

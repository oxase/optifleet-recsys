from __future__ import annotations

import requests
import time
from math import asin, cos, radians, sin, sqrt


USER_AGENT = "OptiFleetRecSys-educational-project/1.0"


def _haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Approximate geodesic distance for route-sample weighting."""
    lon_a, lat_a = a
    lon_b, lat_b = b
    delta_lat = radians(lat_b - lat_a)
    delta_lon = radians(lon_b - lon_a)
    value = sin(delta_lat / 2) ** 2 + cos(radians(lat_a)) * cos(radians(lat_b)) * sin(delta_lon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(value))


def osrm_route(origin: str, destination: str) -> dict:
    """Returns approximate car-route geometry, distance and sampled countries.

    The caller must present the result as a fallback estimate for HGV planning.
    """
    headers = {"User-Agent": USER_AGENT}

    def geocode(place: str) -> tuple[float, float, str | None]:
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": place, "format": "jsonv2", "limit": 1, "addressdetails": 1},
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
        results = response.json()
        if not results:
            raise ValueError(f"Nie znaleziono lokalizacji: {place}")
        country_code = results[0].get("address", {}).get("country_code")
        return float(results[0]["lon"]), float(results[0]["lat"]), country_code.upper() if country_code else None

    def reverse_country(lon: float, lat: float) -> str | None:
        response = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lon": lon, "lat": lat, "format": "jsonv2", "zoom": 3, "addressdetails": 1},
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
        country_code = response.json().get("address", {}).get("country_code")
        return country_code.upper() if country_code else None

    origin_lon, origin_lat, origin_country = geocode(origin)
    destination_lon, destination_lat, destination_country = geocode(destination)
    response = requests.get(
        f"https://router.project-osrm.org/route/v1/driving/{origin_lon},{origin_lat};{destination_lon},{destination_lat}",
        params={"overview": "full", "geometries": "geojson"},
        headers=headers,
        timeout=15,
    )
    response.raise_for_status()
    routes = response.json().get("routes", [])
    if not routes:
        raise ValueError("OSRM nie zwrócił trasy.")
    coordinates = routes[0]["geometry"]["coordinates"]
    sample_count = 10
    cumulative_km = [0.0]
    for start, end in zip(coordinates[:-1], coordinates[1:]):
        cumulative_km.append(cumulative_km[-1] + _haversine_km(start, end))
    sample_indices = []
    for sample_number in range(sample_count):
        target = cumulative_km[-1] * sample_number / (sample_count - 1)
        sample_indices.append(min(range(len(cumulative_km)), key=lambda index: abs(cumulative_km[index] - target)))
    sample_countries = [origin_country]
    # Eight intermediate requests, spaced by at least a second, respect the
    # public Nominatim limit and improve the country-segment estimate.
    for index in sample_indices[1:-1]:
        time.sleep(1.05)
        sample_countries.append(reverse_country(*coordinates[index]))
    sample_countries.append(destination_country)
    countries = {code for code in sample_countries if code}
    country_distance_raw: dict[str, float] = {}
    # Attribute each interval to its end country. This avoids assigning the
    # whole border-crossing interval to the departure country and is a better
    # approximation for transit legs than the former start-point allocation.
    for country, start, end in zip(sample_countries[1:], sample_indices[:-1], sample_indices[1:]):
        if country:
            segment_km = _haversine_km(coordinates[start], coordinates[end])
            country_distance_raw[country] = country_distance_raw.get(country, 0.0) + segment_km
    osrm_distance_km = routes[0]["distance"] / 1000
    raw_total = sum(country_distance_raw.values())
    country_distance_km = {
        country: distance / raw_total * osrm_distance_km
        for country, distance in country_distance_raw.items()
    } if raw_total else {}
    return {
        "distance_km": osrm_distance_km,
        "coordinates": coordinates,
        "country_codes": sorted(countries),
        "country_distance_km": country_distance_km,
        "source": "OSRM + próbkowanie Nominatim (profil samochodowy; kraje wymagają potwierdzenia)",
    }

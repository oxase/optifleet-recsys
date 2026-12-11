from __future__ import annotations

from functools import lru_cache
from math import asin, cos, isfinite, radians, sin, sqrt
from threading import Lock
import time

import requests


USER_AGENT = "OptiFleetRecSys/1.1 (+https://github.com/oxase/optifleet-recsys)"
_nominatim_lock = Lock()
_last_nominatim_request = 0.0
_nominatim_retry_at = 0.0
MAX_ATTEMPTS = 3


class RoutingError(ValueError):
    """A user-readable failure of the public mapping services."""

class LocationNotFound(RoutingError):
    """The provider responded correctly but found no matching location."""

def _request_json(url: str, params: dict, service: str, *, nominatim: bool = False, attempts: int = MAX_ATTEMPTS):
    global _last_nominatim_request
    for attempt in range(attempts):
        response = None
        try:
            if nominatim:
                # All geocoding calls, including the two endpoints and retries,
                # share the public service's one-request-per-second limit.
                with _nominatim_lock:
                    time.sleep(max(0.0, 1.1 - (time.monotonic() - _last_nominatim_request)))
                    _last_nominatim_request = time.monotonic()
                    response = requests.get(url, params=params, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=12)
            else:
                response = requests.get(url, params=params, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=15)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as error:
            status = response.status_code if response is not None else None
            if status is not None and 400 <= status < 500 and status not in (408, 429):
                raise RoutingError(f"{service} odmówiła obsługi zapytania (HTTP {status}). Możesz podać dystans ręcznie.") from error
            delay = 0.5 * (2 ** attempt)
            if status == 429:
                retry_after = response.headers.get("Retry-After")
                if retry_after:
                    try:
                        delay = max(delay, float(retry_after))
                    except ValueError:
                        delay = 6.0
            if attempt == attempts - 1 or delay > 5:
                unavailable = RoutingError(f"{service} jest chwilowo niedostępna lub zwróciła nieprawidłową odpowiedź. Spróbuj później albo wybierz dystans ręczny.")
                unavailable.retry_after = max(60.0, delay)
                raise unavailable from error
            time.sleep(delay)


def _country_code(data: dict) -> str | None:
    address = data.get("address")
    code = address.get("country_code") if isinstance(address, dict) else None
    return code.upper() if isinstance(code, str) and len(code) == 2 and code.isalpha() else None


def _geocode_nominatim(place: str) -> tuple[float, float, str | None]:
    results = _request_json("https://nominatim.openstreetmap.org/search",
        {"q": place, "format": "jsonv2", "limit": 1, "addressdetails": 1}, "Wyszukiwarka miejsc Nominatim", nominatim=True, attempts=1)
    if not isinstance(results, list):
        raise RoutingError("Wyszukiwarka miejsc zwróciła nieprawidłowe dane. Spróbuj później lub podaj dystans ręcznie.")
    if not results:
        raise LocationNotFound(f"Nie znaleziono lokalizacji „{place}”. Podaj miasto i państwo.")
    try:
        result = results[0]
        lon, lat = float(result["lon"]), float(result["lat"])
        if not isfinite(lon) or not isfinite(lat) or not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise ValueError
    except (KeyError, TypeError, ValueError, IndexError) as error:
        raise RoutingError("Wyszukiwarka miejsc zwróciła nieprawidłowe współrzędne.") from error
    return lon, lat, _country_code(result)


def _geocode_open_meteo(place: str) -> tuple[float, float, str | None]:
    result = _request_json("https://geocoding-api.open-meteo.com/v1/search",
        {"name": place, "count": 1, "language": "pl", "format": "json"}, "Zapasowa wyszukiwarka miejsc Open-Meteo", attempts=2)
    if not isinstance(result, dict) or result.get("error"):
        raise RoutingError("Zapasowa wyszukiwarka miejsc zwróciła nieprawidłowe dane.")
    locations = result.get("results", [])
    if not isinstance(locations, list):
        raise RoutingError("Zapasowa wyszukiwarka miejsc zwróciła nieprawidłową listę miejsc.")
    if not locations:
        raise LocationNotFound(f"Nie znaleziono lokalizacji „{place}”. Podaj nazwę miasta i państwa.")
    try:
        location = locations[0]
        lon, lat = float(location["longitude"]), float(location["latitude"])
        if not isfinite(lon) or not isfinite(lat) or not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise ValueError
    except (KeyError, TypeError, ValueError, IndexError) as error:
        raise RoutingError("Zapasowa wyszukiwarka miejsc zwróciła nieprawidłowe współrzędne.") from error
    return lon, lat, _country_code({"address": location})


@lru_cache(maxsize=512)
def _geocode(place: str) -> tuple[float, float, str | None]:
    global _nominatim_retry_at
    if time.monotonic() >= _nominatim_retry_at:
        try:
            return _geocode_nominatim(place)
        except LocationNotFound:
            pass
        except RoutingError as error:
            # Avoid repeatedly waiting for the same unavailable provider for
            # the destination and transit-country samples of this route.
            _nominatim_retry_at = time.monotonic() + getattr(error, "retry_after", 60)
    try:
        return _geocode_open_meteo(place)
    except LocationNotFound:
        raise
    except RoutingError as error:
        raise RoutingError("Wyszukiwarki miejsc są chwilowo niedostępne. Możesz podać dystans ręcznie lub spróbować później.") from error


@lru_cache(maxsize=2048)
def _reverse_country(lon: float, lat: float) -> str | None:
    global _nominatim_retry_at
    if time.monotonic() < _nominatim_retry_at:
        raise RoutingError("Rozpoznawanie krajów jest chwilowo niedostępne.")
    try:
        result = _request_json("https://nominatim.openstreetmap.org/reverse",
            {"lon": lon, "lat": lat, "format": "jsonv2", "zoom": 3, "addressdetails": 1}, "Rozpoznawanie krajów Nominatim", nominatim=True, attempts=1)
    except RoutingError as error:
        _nominatim_retry_at = time.monotonic() + getattr(error, "retry_after", 60)
        raise
    if not isinstance(result, dict):
        raise RoutingError("Rozpoznawanie krajów zwróciło nieprawidłowe dane.")
    return _country_code(result)


def _haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon_a, lat_a = a
    lon_b, lat_b = b
    delta_lat = radians(lat_b - lat_a)
    delta_lon = radians(lon_b - lon_a)
    value = sin(delta_lat / 2) ** 2 + cos(radians(lat_a)) * cos(radians(lat_b)) * sin(delta_lon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(max(0.0, min(1.0, value))))


def osrm_route(origin: str, destination: str) -> dict:
    """Get a car route. Auxiliary country lookup may fail independently."""
    origin, destination = origin.strip(), destination.strip()
    if not origin or not destination:
        raise RoutingError("Podaj punkt startu i punkt docelowy.")
    origin_lon, origin_lat, origin_country = _geocode(origin)
    destination_lon, destination_lat, destination_country = _geocode(destination)
    result = _request_json(
        f"https://router.project-osrm.org/route/v1/driving/{origin_lon},{origin_lat};{destination_lon},{destination_lat}",
        {"overview": "full", "geometries": "geojson"}, "Wyznaczanie trasy OSRM")
    if not isinstance(result, dict):
        raise RoutingError("OSRM zwrócił nieprawidłowy format trasy.")
    if result.get("code") == "NoRoute":
        raise RoutingError("Nie znaleziono połączenia drogowego między tymi punktami.")
    try:
        if result.get("code") != "Ok":
            raise ValueError
        route = result["routes"][0]
        coordinates = route["geometry"]["coordinates"]
        distance_km = float(route["distance"]) / 1000
        if not isfinite(distance_km) or distance_km <= 0 or len(coordinates) < 2:
            raise ValueError
        for point in coordinates:
            if len(point) != 2 or not all(isinstance(value, (int, float)) and isfinite(value) for value in point):
                raise ValueError
            if not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90:
                raise ValueError
    except (KeyError, TypeError, ValueError, IndexError) as error:
        raise RoutingError("OSRM zwrócił niekompletną trasę lub błędne współrzędne.") from error

    cumulative_km = [0.0]
    for start, end in zip(coordinates[:-1], coordinates[1:]):
        cumulative_km.append(cumulative_km[-1] + _haversine_km(start, end))
    sample_indices = [
        min(range(len(cumulative_km)), key=lambda index: abs(cumulative_km[index] - cumulative_km[-1] * number / 9))
        for number in range(10)
    ]
    sample_countries = [origin_country]
    warnings = []
    for index in sample_indices[1:-1]:
        try:
            sample_countries.append(_reverse_country(*coordinates[index]))
        except RoutingError:
            sample_countries.extend([None] * (9 - len(sample_countries)))
            break
    sample_countries.append(destination_country)
    complete = all(sample_countries)
    country_distance_raw = {}
    if complete:
        for country, start, end in zip(sample_countries[1:], sample_indices[:-1], sample_indices[1:]):
            km = cumulative_km[end] - cumulative_km[start]
            country_distance_raw[country] = country_distance_raw.get(country, 0.0) + km
    else:
        warnings.append("Nie udało się rozpoznać wszystkich krajów tranzytowych. Trasa i dystans są dostępne, ale listę krajów uzupełnij ręcznie.")
    raw_total = sum(country_distance_raw.values())
    country_distance_km = {
        country: distance / raw_total * distance_km for country, distance in country_distance_raw.items()
    } if raw_total else {}
    return {
        "distance_km": distance_km, "coordinates": coordinates,
        "country_codes": sorted({code for code in sample_countries if code}),
        "country_distance_km": country_distance_km, "warnings": warnings,
        "source": "OSRM · geokodowanie Nominatim / Open-Meteo (GeoNames); kraje z próbkowania wymagają potwierdzenia",
    }


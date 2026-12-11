"""Published tariff snapshots applied only to declared tolled kilometres."""
from __future__ import annotations

from datetime import date
import math


def published_rate(vehicle: dict, country: str, road_class: str, travel_date: date, tariffs: dict) -> float | None:
    tariff = tariffs.get(country)
    if not tariff or not date.fromisoformat(tariff["valid_from"]) <= travel_date <= date.fromisoformat(tariffs["valid_until"]):
        return None
    mass = vehicle["dmc_t"] if country == "PL" else vehicle.get("technical_mass_t", vehicle["dmc_t"])
    if mass <= 3.5:
        # Only the distance-based heavy-vehicle tariff is zero. Vignettes,
        # concessions and special crossings belong in the explicit supplement.
        return 0.0
    euro = int(vehicle.get("euro_class", "EURO 6").split()[-1])
    co2 = str(int(vehicle.get("co2_class", 1)))
    if country == "PL":
        euro_column = 0 if euro <= 2 else 1 if euro == 3 else 2 if euro == 4 else 3
        rates = tariff["rates"].get(road_class)
        return rates[int(mass >= 12)][euro_column] if rates else None
    if euro != 6 or co2 not in tariff["euro6_co2"]:
        return None
    axles = int(vehicle.get("axles", 2))
    if country == "DE":
        index = 0 if mass < 7.5 else 1 if mass < 12 else 2 if mass <= 18 else 3 if axles <= 3 else 4 if axles == 4 else 5
    else:
        index = min(axles, 4) - 2
    return tariff["euro6_co2"][co2][index]


def vehicle_toll_quote(vehicle: dict, segments: list[dict], travel_date: date, tariffs: dict) -> dict:
    total = 0.0
    missing = []
    missing_distance = []
    missing_tariff = []
    for segment in segments:
        distances = [segment["paid_km"], segment["empty_paid_km"]]
        known_distances = [float(value) for value in distances if value is not None and not math.isnan(float(value))]
        fx = float(segment["fx"])
        if any(not math.isfinite(value) or value < 0 for value in known_distances) or not math.isfinite(fx) or fx <= 0:
            raise ValueError("Każdy płatny dystans musi być nieujemny i skończony, a kurs dodatni.")
        rate = published_rate(vehicle, segment["country"], segment["road_class"], travel_date, tariffs)
        if rate is None:
            missing.append(segment["country"])
            missing_tariff.append(segment["country"])
            continue
        if rate == 0:
            continue
        if any(value is None or math.isnan(float(value)) for value in distances):
            missing.append(segment["country"])
            missing_distance.append(segment["country"])
        km = sum(known_distances)
        total += km * rate * fx
    return {
        "amount_pln": None if missing else round(total, 2),
        "known_amount_pln": round(total, 2),
        "missing_countries": sorted(set(missing)),
        "missing_distance_countries": sorted(set(missing_distance)),
        "missing_tariff_countries": sorted(set(missing_tariff)),
    }


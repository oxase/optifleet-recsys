from __future__ import annotations

from itertools import combinations_with_replacement
from dataclasses import replace
import math

from src.cargo_calculator import Cargo, vehicle_accepts_single_unit
from src.time_cost import estimate_configuration_metrics


def validate_fleet(vehicles: list[dict]) -> None:
    """Reject inconsistent edited capacities before enumeration or tariff lookup."""
    identifiers = [vehicle["id"] for vehicle in vehicles]
    if any(not isinstance(value, str) or not value.strip() for value in identifiers):
        raise ValueError("Identyfikatory pojazdów nie mogą być puste.")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Identyfikatory pojazdów muszą być unikalne.")
    positive = ["dmc_t", "payload_kg", "ldm_capacity", "volume_m3", "interior_length_m",
                "interior_width_m", "interior_height_m", "default_speed_kph", "technical_mass_t"]
    nonnegative = ["fuel_l_per_100km", "maintenance_pln_per_km", "driver_cost_pln_per_hour",
                   "dispatch_fee_pln", "co2e_kg_per_litre", "pallet_capacity"]
    for vehicle in vehicles:
        if not isinstance(vehicle.get("name"), str) or not vehicle["name"].strip():
            raise ValueError("Nazwa pojazdu nie może być pusta.")
        for field in positive + nonnegative:
            value = vehicle.get(field, vehicle["dmc_t"] if field == "technical_mass_t" else None)
            if value is None or not math.isfinite(float(value)) or float(value) < 0 or (field in positive and float(value) == 0):
                raise ValueError(f"{vehicle['name']} — nieprawidłowy parametr {field}.")
        if vehicle["payload_kg"] >= vehicle["dmc_t"] * 1000:
            raise ValueError(f"{vehicle['name']} — ładowność musi być mniejsza niż DMC.")
        if vehicle.get("technical_mass_t", vehicle["dmc_t"]) < vehicle["dmc_t"]:
            raise ValueError(f"{vehicle['name']} — masa techniczna nie może być mniejsza niż DMC.")
        volume = vehicle["interior_length_m"] * vehicle["interior_width_m"] * vehicle["interior_height_m"]
        if vehicle["volume_m3"] > volume + 0.1:
            raise ValueError(f"{vehicle['name']} — objętość przekracza wymiary zabudowy.")
        if vehicle["ldm_capacity"] > vehicle["interior_length_m"] * vehicle["interior_width_m"] / 2.4 + 0.01:
            raise ValueError(f"{vehicle['name']} — LDM przekracza powierzchnię podłogi.")
        if vehicle["pallet_capacity"] * 0.96 > vehicle["interior_length_m"] * vehicle["interior_width_m"] + 0.01:
            raise ValueError(f"{vehicle['name']} — palety przekraczają powierzchnię podłogi.")
        if int(vehicle["pallet_capacity"]) != vehicle["pallet_capacity"]:
            raise ValueError("Liczba palet musi być całkowita.")
        for field, low, high in [("axles", 2, 8), ("co2_class", 1, 5)]:
            value = vehicle.get(field, low)
            if not math.isfinite(float(value)) or int(value) != value or not low <= value <= high:
                raise ValueError(f"{vehicle['name']} — nieprawidłowy parametr {field}.")
        if vehicle.get("euro_class", "EURO 6") not in [f"EURO {number}" for number in range(7)]:
            raise ValueError("Klasa Euro musi mieć format EURO 0–6.")


def _sum_capacity(vehicles: list[dict], counts: tuple[int, ...], key: str) -> float:
    return sum(vehicle[key] * count for vehicle, count in zip(vehicles, counts))


def _configuration_label(vehicles: list[dict], counts: tuple[int, ...]) -> str:
    parts = [f"{count} × {vehicle['name']}" for vehicle, count in zip(vehicles, counts) if count]
    return " + ".join(parts)


def enumerate_feasible_configurations(
    vehicles: list[dict],
    cargo: Cargo,
    destination_max_dmc_t: float | None,
    require_tail_lift: bool,
    max_vehicles: int,
    metric_inputs: dict,
    max_total_cost_pln: float | None = None,
    max_eta_hours: float | None = None,
) -> list[dict]:
    feasible: list[dict] = []
    # A configuration is a multiset of vehicles. Generate only combinations
    # of up to max_vehicles entries, rather than every 0..max_vehicles vector.
    for vehicle_count in range(1, max_vehicles + 1):
        if 0 < cargo.pallets + cargo.units < vehicle_count:
            break
        for selected_indexes in combinations_with_replacement(range(len(vehicles)), vehicle_count):
            counts_list = [0] * len(vehicles)
            for index in selected_indexes:
                counts_list[index] += 1
            counts = tuple(counts_list)
            selected = [vehicle for vehicle, count in zip(vehicles, counts) if count]
            if destination_max_dmc_t is not None and any(vehicle["dmc_t"] > destination_max_dmc_t for vehicle in selected):
                continue
            if require_tail_lift and any(not vehicle["tail_lift"] for vehicle in selected):
                continue
            if any(bool(vehicle.get("temperature_controlled", False)) != cargo.temperature_controlled for vehicle in selected):
                continue
            if not all(vehicle_accepts_single_unit(vehicle, cargo) for vehicle in selected):
                continue
            effective_cargo = cargo
            if cargo.floor_units < cargo.units and any(vehicle["interior_height_m"] < 2 * cargo.unit_height_m for vehicle in selected):
                effective_cargo = replace(cargo, stackable=False)
            if _sum_capacity(vehicles, counts, "payload_kg") < cargo.weight_kg:
                continue
            if _sum_capacity(vehicles, counts, "pallet_capacity") < cargo.pallets:
                continue
            if _sum_capacity(vehicles, counts, "ldm_capacity") + 1e-9 < effective_cargo.required_ldm:
                continue
            if _sum_capacity(vehicles, counts, "volume_m3") + 1e-9 < cargo.required_volume_m3:
                continue

            metrics = estimate_configuration_metrics(vehicles, list(counts), **metric_inputs)
            if max_total_cost_pln is not None and metrics["total_cost_pln"] > max_total_cost_pln:
                continue
            if max_eta_hours is not None and metrics["eta_hours"] > max_eta_hours:
                continue
            utilization = max(
                cargo.weight_kg / _sum_capacity(vehicles, counts, "payload_kg"),
                effective_cargo.required_ldm / _sum_capacity(vehicles, counts, "ldm_capacity"),
                cargo.required_volume_m3 / _sum_capacity(vehicles, counts, "volume_m3"),
            )
            feasible.append(
                {
                    "label": _configuration_label(vehicles, counts),
                    "counts": counts,
                    "vehicles": selected,
                    "utilization": utilization,
                    **metrics,
                }
            )
    return feasible



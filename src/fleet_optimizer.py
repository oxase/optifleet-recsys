from __future__ import annotations

from itertools import combinations_with_replacement

from src.cargo_calculator import Cargo, vehicle_accepts_single_unit
from src.time_cost import estimate_configuration_metrics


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
            if cargo.temperature_controlled and any(vehicle.get("temperature_controlled") != True for vehicle in selected):
                continue
            if not all(vehicle_accepts_single_unit(vehicle, cargo) for vehicle in selected):
                continue
            if _sum_capacity(vehicles, counts, "payload_kg") < cargo.weight_kg:
                continue
            if _sum_capacity(vehicles, counts, "pallet_capacity") < cargo.pallets:
                continue
            if _sum_capacity(vehicles, counts, "ldm_capacity") + 1e-9 < cargo.required_ldm:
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
                cargo.required_ldm / _sum_capacity(vehicles, counts, "ldm_capacity"),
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

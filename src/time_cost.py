from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class TimeEstimate:
    driving_hours: float
    break_hours: float
    daily_rest_hours: float
    operation_hours: float
    tacho_applies: bool

    @property
    def elapsed_hours(self) -> float:
        return self.driving_hours + self.break_hours + self.daily_rest_hours + self.operation_hours


def tachograph_applies(dmc_t: float, international_or_cabotage: bool) -> bool:
    """Scope simplified from Article 2 of Regulation (EC) 561/2006."""
    return dmc_t > 3.5 or (international_or_cabotage and dmc_t > 2.5)


def capped_speed(vehicle: dict, country_profiles: list[dict]) -> float:
    """Uses the most restrictive selected country profile and a vehicle operating speed."""
    profile_key = "heavy_speed_cap_kph" if vehicle["dmc_t"] > 3.5 else "light_speed_cap_kph"
    caps = [profile[profile_key] for profile in country_profiles]
    return min([vehicle["default_speed_kph"], *caps])


def _breaks_in_driving_day(driving_hours: float) -> int:
    """A terminal 4.5 h period does not need a break if driving finishes there."""
    return max(0, int((driving_hours - 1e-9) // 4.5))


def estimate_single_driver_time(
    distance_km: float,
    speed_kph: float,
    tacho_required: bool,
    allow_ten_hour_day: bool,
    operation_hours: float,
    reduced_daily_rest: bool = False,
) -> TimeEstimate:
    if not all(math.isfinite(value) for value in (distance_km, speed_kph, operation_hours)) or distance_km < 0 or speed_kph <= 0 or operation_hours < 0:
        raise ValueError("Dystans i czas operacji muszą być nieujemne i skończone, a prędkość dodatnia.")
    driving = distance_km / speed_kph
    if not tacho_required:
        return TimeEstimate(driving, 0.0, 0.0, operation_hours, False)

    daily_limit = 10.0 if allow_ten_hour_day else 9.0
    remaining = driving
    breaks = 0.0
    rests = 0.0
    rest_duration = 9.0 if reduced_daily_rest else 11.0
    while remaining > 1e-9:
        driving_day = min(remaining, daily_limit)
        breaks += _breaks_in_driving_day(driving_day) * 0.75
        remaining -= driving_day
        if remaining > 1e-9:
            rests += rest_duration
        # The interface permits one extended day for this trip.
        daily_limit = 9.0
    return TimeEstimate(driving, breaks, rests, operation_hours, True)


def team_driver_option(distance_km: float, speed_kph: float, tacho_required: bool) -> dict:
    """Conservative explanatory eligibility for an optional two-driver quotation.

    It deliberately does not create a legal duty schedule. Each driver must still
    receive individual breaks and must take a daily rest in the applicable window.
    """
    driving = distance_km / speed_kph
    if not tacho_required:
        return {"suggested": False, "reason": "Pojazd nie jest w uproszczonym zakresie tachografu."}
    if driving <= 18:
        return {
            "suggested": True,
            "reason": "Dystans może uzasadniać ofertę podwójnej obsady; wymaga osobnej walidacji grafiku kierowców.",
        }
    return {
        "suggested": False,
        "reason": "Trasa przekracza konserwatywny próg 18 h jazdy; potrzebny jest pełny harmonogram załogi.",
    }


def estimate_configuration_metrics(
    vehicles: list[dict],
    counts: list[int],
    distance_km: float,
    country_profiles: list[dict],
    international_or_cabotage: bool,
    fuel_price_pln: float,
    driver_rate_multiplier: float,
    toll_pln_per_heavy_km: float,
    allow_ten_hour_day: bool,
    operation_hours: float,
    empty_distance_km: float = 0.0,
    country_toll_segments: list[dict] | None = None,
    toll_by_vehicle: dict[str, float] | None = None,
    toll_missing_by_vehicle: dict[str, list[str]] | None = None,
) -> dict:
    if len(vehicles) != len(counts) or not any(counts) or any(not isinstance(count, int) or count < 0 for count in counts):
        raise ValueError("Konfiguracja musi zawierać dodatnią liczbę pojazdów i poprawne liczniki.")
    if any(not math.isfinite(value) or value < 0 for value in (distance_km, empty_distance_km, fuel_price_pln, driver_rate_multiplier, toll_pln_per_heavy_km, operation_hours)):
        raise ValueError("Dystanse, koszty i czasy muszą być nieujemne i skończone.")
    individual_times: list[TimeEstimate] = []
    fuel_litres = 0.0
    maintenance = 0.0
    dispatch = 0.0
    toll = 0.0
    co2e = 0.0

    for vehicle, count in zip(vehicles, counts):
        if count == 0:
            continue
        speed = capped_speed(vehicle, country_profiles)
        tacho = tachograph_applies(vehicle["dmc_t"], international_or_cabotage)
        delivery_estimate = estimate_single_driver_time(
            distance_km, speed, tacho, allow_ten_hour_day, operation_hours
        )
        full_duty_estimate = estimate_single_driver_time(
            distance_km + empty_distance_km, speed, tacho, allow_ten_hour_day, operation_hours
        )
        individual_times.extend([(delivery_estimate, full_duty_estimate, vehicle)] * count)
        vehicle_km = distance_km + empty_distance_km
        litres = vehicle_km * vehicle["fuel_l_per_100km"] / 100 * count
        fuel_litres += litres
        maintenance += vehicle_km * vehicle["maintenance_pln_per_km"] * count
        dispatch += vehicle["dispatch_fee_pln"] * count
        if toll_by_vehicle is not None:
            toll += toll_by_vehicle[vehicle["id"]] * count
        elif vehicle["dmc_t"] > 3.5:
            if country_toll_segments:
                rate_key = "rate_over_12_local_per_km" if vehicle["dmc_t"] >= 12 else "rate_35_to_12_local_per_km"
                toll += sum(
                    float(segment["km"]) * float(segment[rate_key]) * float(segment["pln_per_currency"])
                    for segment in country_toll_segments
                ) * count
            else:
                toll += vehicle_km * toll_pln_per_heavy_km * count
        co2e += litres * vehicle["co2e_kg_per_litre"]

    # Vehicles leave together; ETA is the slowest assigned vehicle, while the
    # driver cost is paid for every vehicle/driver.
    eta = max(delivery.elapsed_hours for delivery, _, _ in individual_times)
    driver_hours = sum(duty.elapsed_hours for _, duty, _ in individual_times)
    driver_cost = sum(
        duty.elapsed_hours * vehicle["driver_cost_pln_per_hour"] * driver_rate_multiplier
        for _, duty, vehicle in individual_times
    )
    fuel_cost = fuel_litres * fuel_price_pln
    total = fuel_cost + maintenance + dispatch + toll + driver_cost
    return {
        "missing_toll_countries": sorted({
            country for vehicle, count in zip(vehicles, counts) if count
            for country in (toll_missing_by_vehicle or {}).get(vehicle.get("id"), [])
        }),
        "eta_hours": eta,
        "driver_hours": driver_hours,
        "fuel_litres": fuel_litres,
        "fuel_cost_pln": fuel_cost,
        "maintenance_cost_pln": maintenance,
        "dispatch_cost_pln": dispatch,
        "toll_cost_pln": toll,
        "driver_cost_pln": driver_cost,
        "total_cost_pln": total,
        "co2e_kg": co2e,
        "tacho_applies": any(delivery.tacho_applies for delivery, _, _ in individual_times),
        "daily_rest_hours": max(delivery.daily_rest_hours for delivery, _, _ in individual_times),
    }



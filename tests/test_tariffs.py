import json
from datetime import date
from pathlib import Path

import pytest

from src.toll_calculator import published_rate, vehicle_toll_quote
from src.fleet_optimizer import validate_fleet
from src.time_cost import estimate_configuration_metrics, estimate_single_driver_time
from src.cargo_calculator import Cargo, vehicle_accepts_single_unit
from src.delay_model import configurations_delay_risk, configuration_delay_risk, generate_synthetic_deliveries, train_delay_model

ROOT = Path(__file__).parents[1]
TARIFFS = json.loads((ROOT / "data/toll_rates.json").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 10)


@pytest.mark.parametrize("mass,road,euro,expected", [
    (3.5, "A/S", 6, 0), (7.5, "A/S", 6, .41), (12, "A/S", 6, .56),
    (18, "G/GP", 6, .42), (7.5, "G/GP", 3, .58), (40, "A/S", 2, 1.07),
])
def test_published_polish_rates(mass, road, euro, expected):
    assert published_rate({"dmc_t": mass, "euro_class": f"EURO {euro}"}, "PL", road, TODAY, TARIFFS) == expected


@pytest.mark.parametrize("mass,axles,expected", [(4.5, 2, .151), (7.5, 2, .177), (12, 2, .238), (18, 2, .238), (26, 3, .303), (40, 4, .324), (40, 5, .348)])
def test_german_weight_and_axle_boundaries(mass, axles, expected):
    assert published_rate({"dmc_t": mass, "axles": axles}, "DE", "A/S", TODAY, TARIFFS) == expected


def test_austria_co2_and_technical_mass():
    assert published_rate({"dmc_t": 3.5, "technical_mass_t": 4.5, "axles": 2, "co2_class": 2}, "AT", "A/S", TODAY, TARIFFS) == .274


def test_unsupported_tariffs_remain_missing():
    vehicle = {"dmc_t": 40}
    assert published_rate(vehicle, "FR", "A/S", TODAY, TARIFFS) is None
    assert published_rate(vehicle, "PL", "A/S", date(2027, 1, 1), TARIFFS) is None
    assert published_rate(vehicle, "PL", "A/S", date(2026, 1, 1), TARIFFS) is None


def test_quote_includes_empty_toll_kilometres_and_fx():
    quote = vehicle_toll_quote({"dmc_t": 40, "axles": 5}, [
        {"country": "DE", "road_class": "A/S", "paid_km": 100, "empty_paid_km": 50, "fx": 4},
    ], TODAY, TARIFFS)
    assert quote["amount_pln"] == 208.8
    unknown = vehicle_toll_quote({"dmc_t": 3.5}, [{"country": "FR", "road_class": "A/S", "paid_km": 0, "empty_paid_km": 0, "fx": 4}], TODAY, TARIFFS)
    assert unknown["amount_pln"] is None


def test_fleet_dimensions_and_invalid_edits():
    fleet = json.loads((ROOT / "data/fleet_catalog.json").read_text(encoding="utf-8"))
    validate_fleet(fleet)
    with pytest.raises(ValueError):
        validate_fleet([{**fleet[0], "payload_kg": 3500}])
    with pytest.raises(ValueError):
        validate_fleet([{**fleet[0], "volume_m3": 999}])


def test_pallet_height_and_stacked_units_fit_vehicle():
    vehicle = {"interior_length_m": 5, "interior_width_m": 2.4, "interior_height_m": 2}
    assert not vehicle_accepts_single_unit(vehicle, Cargo(100, 1, 1, 1, 1, 0, False, 0, False, 2.5))
    # Stackability permits stacking, while an unstacked arrangement also fits.
    assert vehicle_accepts_single_unit(vehicle, Cargo(100, 0, 1, 1, 1.2, 2, True, 0, False))


def test_explicit_toll_applies_to_light_vehicle_and_each_vehicle():
    vehicle = json.loads((ROOT / "data/fleet_catalog.json").read_text(encoding="utf-8"))[0]
    metrics = estimate_configuration_metrics([vehicle], [2], 100,
        [{"heavy_speed_cap_kph": 80, "light_speed_cap_kph": 140}], False, 0, 0, 99, False, 0,
        toll_by_vehicle={vehicle["id"]: 75})
    assert metrics["toll_cost_pln"] == 150


def test_batch_predictions_preserve_single_prediction():
    model = train_delay_model(generate_synthetic_deliveries(rows=400))
    configurations = [{"vehicles": [{"dmc_t": 3.5}], "daily_rest_hours": 0}, {"vehicles": [{"dmc_t": 40}], "daily_rest_hours": 11}]
    features = dict(distance_km=850, country_count=2, international=True, operation_hours=1.5, empty_distance_km=0, temperature_controlled=False, month=12)
    batch = configurations_delay_risk(model, configurations, **features)
    assert batch == pytest.approx([configuration_delay_risk(model, configuration, **features) for configuration in configurations])
    assert configurations_delay_risk(model, [], **features) == []


def test_extended_day_is_used_once():
    estimate = estimate_single_driver_time(2000, 100, True, True, 0)
    assert estimate.daily_rest_hours == 22


def test_missing_distance_preserves_known_cost_without_claiming_complete_quote():
    quote = vehicle_toll_quote({"dmc_t": 40, "axles": 5}, [
        {"country": "DE", "road_class": "A/S", "paid_km": None, "empty_paid_km": 50, "fx": 4},
        {"country": "FR", "road_class": "A/S", "paid_km": None, "empty_paid_km": 0, "fx": 4},
    ], TODAY, TARIFFS)
    assert quote["amount_pln"] is None
    assert quote["known_amount_pln"] == 69.6
    assert quote["missing_countries"] == ["DE", "FR"]
    assert quote["missing_distance_countries"] == ["DE"]
    assert quote["missing_tariff_countries"] == ["FR"]


def test_unknown_tolls_are_carried_into_configuration():
    vehicle = json.loads((ROOT / "data/fleet_catalog.json").read_text(encoding="utf-8"))[0]
    metrics = estimate_configuration_metrics([vehicle], [1], 100,
        [{"heavy_speed_cap_kph": 80, "light_speed_cap_kph": 140}], False, 0, 0, 0, False, 0,
        toll_by_vehicle={vehicle["id"]: 20}, toll_missing_by_vehicle={vehicle["id"]: ["FR"]})
    assert metrics["toll_cost_pln"] == 20
    assert metrics["missing_toll_countries"] == ["FR"]


def test_dry_cargo_excludes_refrigerated_vehicles():
    from src.fleet_optimizer import enumerate_feasible_configurations
    fleet = json.loads((ROOT / "data/fleet_catalog.json").read_text(encoding="utf-8"))
    inputs = {"distance_km": 1, "country_profiles": [{"heavy_speed_cap_kph": 80, "light_speed_cap_kph": 140}],
              "international_or_cabotage": False, "fuel_price_pln": 0, "driver_rate_multiplier": 1,
              "toll_pln_per_heavy_km": 0, "allow_ten_hour_day": False, "operation_hours": 0}
    configurations = enumerate_feasible_configurations(fleet, Cargo(100, 1, 1, 1, 1, 0, False, 0, False), None, False, 1, inputs)
    assert configurations
    assert all(not vehicle.get("temperature_controlled", False) for configuration in configurations for vehicle in configuration["vehicles"])
    refrigerated = enumerate_feasible_configurations(fleet, Cargo(100, 1, 1, 1, 1, 0, False, 0, True), None, True, 1, inputs)
    assert len(refrigerated) >= 4
    assert all(vehicle["temperature_controlled"] for configuration in refrigerated for vehicle in configuration["vehicles"])


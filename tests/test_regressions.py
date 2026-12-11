import json
from pathlib import Path

import numpy as np
import pytest

from src.cargo_calculator import Cargo, vehicle_accepts_single_unit
from src.delay_model import generate_synthetic_deliveries, train_delay_model
from src.fleet_optimizer import enumerate_feasible_configurations, validate_fleet
from src.recommender_engine import apply_topsis, select_recommendations
from src.time_cost import estimate_single_driver_time
from src.toll_calculator import vehicle_toll_quote

ROOT = Path(__file__).parents[1]
FLEET = json.loads((ROOT / "data/fleet_catalog.json").read_text(encoding="utf-8"))
WEIGHTS = {"cost": .5, "time": .3, "co2": .1, "utilization": .1}
METRICS = {"distance_km": 10, "country_profiles": [{"heavy_speed_cap_kph": 80, "light_speed_cap_kph": 100}],
    "international_or_cabotage": False, "fuel_price_pln": 5, "driver_rate_multiplier": 1,
    "toll_pln_per_heavy_km": 0, "allow_ten_hour_day": False, "operation_hours": 0}


def variant(label="A"):
    return {"label": label, "total_cost_pln": 100, "eta_hours": 2, "co2e_kg": 20, "utilization": .5}


def test_single_or_identical_options_are_not_scored_zero():
    assert apply_topsis([variant()], WEIGHTS)[0]["topsis_score"] == 100
    assert all(item["topsis_score"] == 100 for item in apply_topsis([variant(), variant("B")], WEIGHTS))


@pytest.mark.parametrize("count", [1, 2, 3])
def test_recommendation_cards_never_duplicate_options(count):
    ranked = [variant(str(number)) for number in range(count)]
    choices = select_recommendations(ranked)
    assert len(choices) == count
    assert len({item["label"] for item in choices.values()}) == count


def test_mixed_cargo_checks_pallet_dimensions_too():
    vehicle = {"interior_length_m": 5, "interior_width_m": .7, "interior_height_m": 3}
    cargo = Cargo(100, 1, .2, .2, .2, 1, False, 0, False)
    assert not vehicle_accepts_single_unit(vehicle, cargo)


def test_low_roof_uses_unstacked_floor_capacity():
    vehicle = {**FLEET[0], "ldm_capacity": .6}
    cargo = Cargo(100, 0, 1, 1, 1.2, 2, True, 0, False)
    assert not enumerate_feasible_configurations([vehicle], cargo, None, False, 1, METRICS)
    vehicle["ldm_capacity"] = .9
    assert enumerate_feasible_configurations([vehicle], cargo, None, False, 1, METRICS)


def test_one_indivisible_unit_cannot_share_payload_between_vans():
    vehicle = {**FLEET[0], "payload_kg": 900}
    cargo = Cargo(1200, 0, 1, 1, 1, 1, False, 0, False)
    assert not enumerate_feasible_configurations([vehicle], cargo, None, False, 3, METRICS)


@pytest.mark.parametrize("distance,speed,operations", [(float("inf"), 80, 0), (10, 0, 0), (-1, 80, 0), (10, 80, -1)])
def test_invalid_time_inputs_cannot_loop_forever(distance, speed, operations):
    with pytest.raises(ValueError):
        estimate_single_driver_time(distance, speed, True, False, operations)


def test_synthetic_rest_includes_international_vans_and_multiple_days():
    data = generate_synthetic_deliveries()
    vans = data[(data["vehicle_dmc_t"] == 3.5) & (data["international"] == 1) & (data["distance_km"] > 1600)]
    assert not vans.empty
    assert (vans["daily_rest_hours"] == 22).all()


def test_model_rejects_missing_values_and_single_class():
    data = generate_synthetic_deliveries(rows=100)
    data["delayed"] = 0
    with pytest.raises(ValueError, match="obie klasy"):
        train_delay_model(data)
    data = generate_synthetic_deliveries(rows=100)
    data["distance_km"] = data["distance_km"].astype(float)
    data.loc[0, "distance_km"] = np.inf
    with pytest.raises(ValueError, match="skończone"):
        train_delay_model(data)


def test_negative_toll_distance_cannot_cancel_other_distance():
    from datetime import date
    tariffs = json.loads((ROOT / "data/toll_rates.json").read_text(encoding="utf-8"))
    with pytest.raises(ValueError):
        vehicle_toll_quote(FLEET[4], [{"country": "PL", "road_class": "A/S", "paid_km": -10, "empty_paid_km": 10, "fx": 1}], date(2026, 12, 11), tariffs)


def test_fleet_names_must_be_present():
    with pytest.raises(ValueError, match="Nazwa"):
        validate_fleet([{**FLEET[0], "name": None}])


def test_committed_dataset_matches_its_generator():
    import pandas as pd
    expected = generate_synthetic_deliveries()
    actual = pd.read_csv(ROOT / "data/synthetic_deliveries.csv")
    pd.testing.assert_frame_equal(actual, expected, check_exact=False)

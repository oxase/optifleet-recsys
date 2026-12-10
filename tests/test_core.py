from src.cargo_calculator import Cargo
from src.time_cost import estimate_single_driver_time, tachograph_applies
from src.time_cost import estimate_configuration_metrics
from src.fleet_optimizer import enumerate_feasible_configurations
from src.delay_model import FEATURE_COLUMNS, generate_synthetic_deliveries, predict_delay_risk, train_delay_model
from src.recommender_engine import apply_topsis


def test_epal_ldm() -> None:
    cargo = Cargo(2600, 18, 1.2, 0.8, 1.2, 0, False, 0, False)
    assert cargo.required_ldm == 7.2


def test_stackable_custom_units_reduce_floor_requirement() -> None:
    cargo = Cargo(100, 0, 1.2, 0.8, 1.0, 2, True, 0, False)
    assert cargo.required_ldm == 0.4


def test_tachograph_scope_from_july_2026() -> None:
    assert tachograph_applies(4.5, False)
    assert tachograph_applies(3.0, True)
    assert not tachograph_applies(3.0, False)


def test_850_km_for_45t_requires_daily_rest() -> None:
    estimate = estimate_single_driver_time(
        distance_km=850,
        speed_kph=80,
        tacho_required=True,
        allow_ten_hour_day=False,
        operation_hours=0,
    )
    assert estimate.driving_hours > 10
    assert estimate.daily_rest_hours == 11
    assert estimate.elapsed_hours > 21


def test_country_tolls_use_correct_weight_class_and_currency() -> None:
    light_heavy = {
        "dmc_t": 4.5, "default_speed_kph": 75, "fuel_l_per_100km": 0, "maintenance_pln_per_km": 0,
        "dispatch_fee_pln": 0, "co2e_kg_per_litre": 0, "driver_cost_pln_per_hour": 0,
    }
    articulated = {**light_heavy, "dmc_t": 40.0}
    segments = [{
        "km": 100, "pln_per_currency": 4.0,
        "rate_35_to_12_local_per_km": 0.5,
        "rate_over_12_local_per_km": 1.25,
    }]
    shared = {
        "counts": [1], "distance_km": 100, "country_profiles": [{"heavy_speed_cap_kph": 999, "light_speed_cap_kph": 999}],
        "international_or_cabotage": False, "fuel_price_pln": 0, "driver_rate_multiplier": 1,
        "toll_pln_per_heavy_km": 99, "allow_ten_hour_day": False, "operation_hours": 0,
        "country_toll_segments": segments,
    }
    assert estimate_configuration_metrics([light_heavy], **shared)["toll_cost_pln"] == 200
    assert estimate_configuration_metrics([articulated], **shared)["toll_cost_pln"] == 500


def test_temperature_controlled_cargo_only_selects_fridge() -> None:
    cargo = Cargo(100, 0, 1, 1, 1, 1, False, 0, True)
    common = {
        "payload_kg": 1000, "pallet_capacity": 10, "ldm_capacity": 4, "volume_m3": 10,
        "interior_length_m": 4, "interior_width_m": 2, "interior_height_m": 2,
        "dmc_t": 3.5, "tail_lift": True, "default_speed_kph": 70, "fuel_l_per_100km": 0,
        "maintenance_pln_per_km": 0, "driver_cost_pln_per_hour": 0, "dispatch_fee_pln": 0, "co2e_kg_per_litre": 0,
    }
    dry = {**common, "name": "Dry", "temperature_controlled": False}
    fridge = {**common, "name": "Fridge", "temperature_controlled": True}
    metrics = {"distance_km": 1, "country_profiles": [{"heavy_speed_cap_kph": 999, "light_speed_cap_kph": 999}], "international_or_cabotage": False, "fuel_price_pln": 0, "driver_rate_multiplier": 1, "toll_pln_per_heavy_km": 0, "allow_ten_hour_day": False, "operation_hours": 0}
    result = enumerate_feasible_configurations([dry, fridge], cargo, None, False, 1, metrics)
    assert len(result) == 1
    assert result[0]["vehicles"][0]["name"] == "Fridge"


def test_missing_temperature_flag_is_not_treated_as_a_fridge() -> None:
    cargo = Cargo(100, 0, 1, 1, 1, 1, False, 0, True)
    dry_without_flag = {
        "name": "Dry", "dmc_t": 3.5, "payload_kg": 1000, "pallet_capacity": 10, "ldm_capacity": 4, "volume_m3": 10,
        "interior_length_m": 4, "interior_width_m": 2, "interior_height_m": 2, "tail_lift": True, "default_speed_kph": 70,
        "fuel_l_per_100km": 0, "maintenance_pln_per_km": 0, "driver_cost_pln_per_hour": 0, "dispatch_fee_pln": 0, "co2e_kg_per_litre": 0,
    }
    metrics = {"distance_km": 1, "country_profiles": [{"heavy_speed_cap_kph": 999, "light_speed_cap_kph": 999}], "international_or_cabotage": False, "fuel_price_pln": 0, "driver_rate_multiplier": 1, "toll_pln_per_heavy_km": 0, "allow_ten_hour_day": False, "operation_hours": 0}
    assert not enumerate_feasible_configurations([dry_without_flag], cargo, None, False, 1, metrics)


def test_budget_and_deadline_remove_noncompliant_configurations() -> None:
    cargo = Cargo(10, 0, 1, 1, 1, 1, False, 0, False)
    vehicle = {
        "name": "Test", "dmc_t": 3.5, "payload_kg": 1000, "pallet_capacity": 10, "ldm_capacity": 4, "volume_m3": 10,
        "interior_length_m": 4, "interior_width_m": 2, "interior_height_m": 2, "tail_lift": True, "default_speed_kph": 50,
        "fuel_l_per_100km": 10, "maintenance_pln_per_km": 0, "driver_cost_pln_per_hour": 0, "dispatch_fee_pln": 0, "co2e_kg_per_litre": 0,
    }
    metrics = {"distance_km": 100, "country_profiles": [{"heavy_speed_cap_kph": 999, "light_speed_cap_kph": 999}], "international_or_cabotage": False, "fuel_price_pln": 5, "driver_rate_multiplier": 1, "toll_pln_per_heavy_km": 0, "allow_ten_hour_day": False, "operation_hours": 0}
    assert not enumerate_feasible_configurations([vehicle], cargo, None, False, 1, metrics, max_total_cost_pln=49)
    assert not enumerate_feasible_configurations([vehicle], cargo, None, False, 1, metrics, max_eta_hours=1.9)


def test_synthetic_delay_model_trains_and_returns_probability() -> None:
    data = generate_synthetic_deliveries(rows=400, random_state=7)
    model = train_delay_model(data, random_state=7)
    assert set(FEATURE_COLUMNS).issubset(data.columns)
    assert 0 <= model.metrics["roc_auc"] <= 1
    risk = predict_delay_risk(model, data.iloc[0][FEATURE_COLUMNS].to_dict())
    assert 0 <= risk <= 100


def test_topsis_can_use_delay_risk_as_a_cost_criterion() -> None:
    base = {"total_cost_pln": 1000, "eta_hours": 10, "co2e_kg": 100, "utilization": 0.8}
    configurations = [
        {**base, "label": "Niskie ryzyko", "delay_risk_pct": 10},
        {**base, "label": "Wysokie ryzyko", "delay_risk_pct": 90},
    ]
    weights = {"cost": 0, "time": 0, "co2": 0, "utilization": 0, "delay_risk": 1}
    assert apply_topsis(configurations, weights)[0]["label"] == "Niskie ryzyko"

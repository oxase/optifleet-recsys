from __future__ import annotations

import numpy as np

from src.cargo_calculator import Cargo
from src.time_cost import team_driver_option


def apply_topsis(configurations: list[dict], weights: dict[str, float]) -> list[dict]:
    if not configurations:
        return []
    keys = ["total_cost_pln", "eta_hours", "co2e_kg", "utilization"]
    # Delay risk is available only after the ML stage. Keeping it optional
    # preserves the function's use in small unit tests and future experiments.
    use_delay_risk = "delay_risk_pct" in configurations[0] and "delay_risk" in weights
    if use_delay_risk:
        keys.append("delay_risk_pct")
    matrix = np.array([[config[key] for key in keys] for config in configurations], dtype=float)
    denominators = np.linalg.norm(matrix, axis=0)
    normalized = matrix / np.where(denominators == 0, 1, denominators)
    weight_vector = np.array([weights["cost"], weights["time"], weights["co2"], weights["utilization"]] + ([weights["delay_risk"]] if use_delay_risk else []))
    if not np.isfinite(matrix).all() or not np.isfinite(weight_vector).all() or (weight_vector < 0).any() or weight_vector.sum() <= 0:
        raise ValueError("Kryteria i wagi muszą być skończone. Wagi muszą być nieujemne i mieć dodatnią sumę.")
    weighted = normalized * weight_vector
    # Cost, ETA, CO2e and delay probability are costs; utilization is a benefit.
    benefit_index = keys.index("utilization")
    ideal_best = np.array([weighted[:, i].max() if i == benefit_index else weighted[:, i].min() for i in range(len(keys))])
    ideal_worst = np.array([weighted[:, i].min() if i == benefit_index else weighted[:, i].max() for i in range(len(keys))])
    distance_best = np.linalg.norm(weighted - ideal_best, axis=1)
    distance_worst = np.linalg.norm(weighted - ideal_worst, axis=1)
    denominator = distance_best + distance_worst
    scores = np.divide(distance_worst, denominator, out=np.ones_like(denominator), where=denominator > 1e-12)
    ranked = []
    for config, score in zip(configurations, scores):
        ranked.append({**config, "topsis_score": float(score * 100)})
    return sorted(ranked, key=lambda item: item["topsis_score"], reverse=True)


def select_recommendations(ranked: list[dict]) -> dict[str, dict]:
    if not ranked:
        return {}
    choices = {"Smart Match": ranked[0]}
    remaining = ranked[1:]
    if not remaining:
        return choices
    economy = min(remaining, key=lambda item: item["total_cost_pln"])
    choices["Economy"] = economy
    remaining = [item for item in remaining if item["label"] != economy["label"]]
    if remaining:
        choices["Time-Critical"] = min(remaining, key=lambda item: item["eta_hours"])
    return choices


def additional_services(cargo: Cargo, selected: dict | None, distance_km: float) -> list[dict]:
    services: list[dict] = []
    if cargo.cargo_value_pln >= 100_000:
        services.append({"type": "Cross-sell", "title": "Ubezpieczenie Cargo", "reason": "Wartość ładunku przekracza 100 000 PLN."})
    if cargo.temperature_controlled:
        services.append({"type": "Wymaganie", "title": "Pojazd chłodniczy", "reason": "Ładunek wymaga kontroli temperatury; ranking ograniczono do pojazdów chłodniczych z katalogu."})
    if distance_km >= 500:
        services.append({"type": "Cross-sell", "title": "Monitoring GPS live", "reason": "Długa trasa zwiększa wartość informacji o ETA i pozycji."})
    if selected:
        vehicle = max(selected["vehicles"], key=lambda item: item["dmc_t"])
        option = team_driver_option(distance_km, vehicle["default_speed_kph"], selected["tacho_applies"])
        if option["suggested"] and selected["daily_rest_hours"] > 0:
            services.append({"type": "Up-sell", "title": "Wycena podwójnej obsady", "reason": option["reason"]})
    return services


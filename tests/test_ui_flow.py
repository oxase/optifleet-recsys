import asyncio
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).parents[1] / "app.py"


@pytest.fixture
def application(monkeypatch):
    if sys.platform == "win32":
        # AppTest runs scripts synchronously. A socket-free loop avoids the
        # Windows sandbox blocking the test runner's loopback wakeup socket.
        class TestLoop(asyncio.SelectorEventLoop):
            def _make_self_pipe(self):
                pass

            def _close_self_pipe(self):
                pass

            def _write_to_self(self):
                pass

        monkeypatch.setattr(asyncio, "new_event_loop", TestLoop)
    app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
    assert not app.exception
    return app


def click(app, label):
    next(button for button in app.button if button.label == label).click()
    app.run(timeout=60)
    assert not app.exception, app.exception


def complete_route(app):
    click(app, "Potwierdź trasę")
    app.checkbox(key="ui_toll_scope_confirmed").check()
    click(app, "Potwierdź trasę i przejdź do ładunku")


def complete_cargo(app):
    click(app, "Potwierdź ładunek")
    assert "ui_has_ramp" in [box.key for box in app.checkbox]
    assert not app.expander
    click(app, "Potwierdź ograniczenia odbiorcy")
    assert any(expander.label == "Priorytety użytkownika" and expander.proto.expanded for expander in app.expander)
    quote_table = next(frame.value for frame in app.dataframe if "Stawki za km" in frame.value.columns)
    assert quote_table["Pełna kwota z kalkulatora [PLN]"].dtype.kind == "f"
    missing_distance = quote_table["Zakres"].str.contains("Brak płatnych km", na=False)
    assert quote_table.loc[missing_distance, "Taryfa bazowa [PLN]"].isna().all()
    assert quote_table["Stawki za km"].str.contains("PL A/S").any()
    app.checkbox(key="ui_fees_confirmed").check()
    click(app, "Oblicz rekomendacje")
    assert app.session_state["wizard_step"] == 3


def test_progressive_sections_and_temperature_filter(application):
    app = application
    assert "ui_fuel_price" not in [number.key for number in app.number_input]
    app.radio(key="ui_route_mode").set_value("Ręcznie")
    app.run(timeout=60)
    complete_route(app)
    assert "ui_has_ramp" not in [box.key for box in app.checkbox]
    complete_cargo(app)
    assert all(not vehicle["temperature_controlled"] for result in app.session_state["result_bundle"]["ranked"] for vehicle in result["vehicles"])
    click(app, "Edytuj ładunek i priorytety")
    assert app.number_input(key="ui_weight").value == 2600
    assert "ui_has_ramp" not in [box.key for box in app.checkbox]
    app.checkbox(key="ui_temperature").check()
    app.run(timeout=60)
    complete_cargo(app)
    assert all(vehicle["temperature_controlled"] for result in app.session_state["result_bundle"]["ranked"] for vehicle in result["vehicles"])
    assert app.session_state["scroll_sequence"] >= 7


def test_non_tariff_route_allows_default_partial_cost(application, monkeypatch):
    import src.routing_service
    calls = []

    def route(origin, destination):
        calls.append((origin, destination))
        return {
            "distance_km": 1600.0, "country_codes": ["PL", "DE", "FR"],
            "country_distance_km": {"PL": 450, "DE": 700, "FR": 450},
            "coordinates": [[21.0, 52.0], [2.4, 48.8]], "source": "Mock route",
        }

    monkeypatch.setattr(src.routing_service, "osrm_route", route)
    app = application
    app.text_input(key="ui_destination").set_value("Paryż, Francja")
    click(app, "Wyznacz trasę")
    assert calls == [("Warszawa, Polska", "Paryż, Francja")]
    assert app.number_input(key="ui_distance_km").value == 1600
    assert len(app.get("plotly_chart")) == 1
    complete_route(app)
    complete_cargo(app)
    assert not app.error
    assert app.warning
    ranked = app.session_state["result_bundle"]["ranked"]
    assert ranked
    assert all("FR" in result["missing_toll_countries"] for result in ranked)


def test_priority_edit_keeps_page_structure_and_does_not_request_scroll(application):
    app = application
    app.radio(key="ui_route_mode").set_value("Ręcznie")
    app.run(timeout=60)
    complete_route(app)
    click(app, "Potwierdź ładunek")
    click(app, "Potwierdź ograniczenia odbiorcy")
    root_elements = len(app.main)
    scroll_sequence = app.session_state["scroll_sequence"]
    app.slider(key="ui_cost_weight").set_value(60)
    app.run(timeout=60)
    assert not app.exception
    assert app.session_state["cargo_phase"] == 2
    assert app.session_state["scroll_sequence"] == scroll_sequence
    assert len(app.main) == root_elements
    assert app.slider(key="ui_cost_weight").value == 60


def test_failed_new_route_does_not_display_previous_route(application, monkeypatch):
    from src.routing_service import RoutingError
    import src.routing_service

    def route(origin, destination):
        if destination == "Awaria":
            raise RoutingError("Usługa jest chwilowo niedostępna")
        return {
            "distance_km": 450.0, "country_codes": ["PL", "CZ"],
            "country_distance_km": {}, "coordinates": [[21.0, 52.0], [14.4, 50.1]],
            "source": "Mock route",
        }

    monkeypatch.setattr(src.routing_service, "osrm_route", route)
    app = application
    app.text_input(key="ui_destination").set_value("Praga — test odświeżenia")
    click(app, "Wyznacz trasę")
    assert len(app.get("plotly_chart")) == 1
    app.text_input(key="ui_destination").set_value("Awaria")
    click(app, "Wyznacz trasę")
    assert len(app.get("plotly_chart")) == 0
    assert app.session_state["route_data"] is None
    assert not app.session_state["route_confirmed"]
    assert app.error



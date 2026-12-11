import json

import pytest
import requests

from src import routing_service as routing


@pytest.fixture(autouse=True)
def isolate_services(monkeypatch):
    routing._geocode.cache_clear()
    routing._reverse_country.cache_clear()
    clock = [100.0]
    monkeypatch.setattr(routing, "_last_nominatim_request", 0.0)
    monkeypatch.setattr(routing, "_nominatim_retry_at", 0.0)
    monkeypatch.setattr(routing.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(routing.time, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))
    return clock


def response(payload=None, status=200, raw=None, headers=None):
    result = requests.Response()
    result.status_code = status
    result._content = raw if raw is not None else json.dumps(payload).encode()
    result.headers.update(headers or {})
    return result


def test_html_response_retries_then_returns_json(monkeypatch):
    responses = iter([response(raw=b"\n<html>Temporary error</html>"), response({"code": "Ok"})])
    monkeypatch.setattr(routing.requests, "get", lambda *args, **kwargs: next(responses))
    assert routing._request_json("https://example.test", {}, "OSRM") == {"code": "Ok"}


def test_repeated_invalid_json_has_readable_error(monkeypatch):
    calls = []
    def get(*args, **kwargs):
        calls.append(1)
        return response(raw=b"\n<html>Temporary error</html>")
    monkeypatch.setattr(routing.requests, "get", get)
    with pytest.raises(routing.RoutingError, match="chwilowo niedostępna"):
        routing._request_json("https://example.test", {}, "OSRM")
    assert len(calls) == 3


@pytest.mark.parametrize("status", [403, 404])
def test_denied_requests_are_not_repeated(monkeypatch, status):
    calls = []
    def get(*args, **kwargs):
        calls.append(1)
        return response(status=status)
    monkeypatch.setattr(routing.requests, "get", get)
    with pytest.raises(routing.RoutingError, match=f"HTTP {status}"):
        routing._request_json("https://example.test", {}, "Nominatim")
    assert len(calls) == 1


def test_long_retry_after_does_not_retry_too_early(monkeypatch):
    calls = []
    def get(*args, **kwargs):
        calls.append(1)
        return response(status=429, headers={"Retry-After": "60"})
    monkeypatch.setattr(routing.requests, "get", get)
    with pytest.raises(routing.RoutingError):
        routing._request_json("https://example.test", {}, "Nominatim")
    assert len(calls) == 1


def test_geocoder_throttles_and_caches_all_queries(monkeypatch, isolate_services):
    calls = []
    def get(*args, **kwargs):
        calls.append(isolate_services[0])
        return response([{"lon": "21", "lat": "52", "address": {"country_code": "pl"}}])
    monkeypatch.setattr(routing.requests, "get", get)
    routing._geocode("Warszawa")
    routing._geocode("Berlin")
    routing._geocode("Warszawa")
    assert len(calls) == 2
    assert calls[1] - calls[0] >= 1.09


@pytest.mark.parametrize("payload", [{}, [None], [{"lon": "NaN", "lat": "52"}], [{"lon": "21", "lat": "200"}]])
def test_invalid_geocoder_data_is_handled(monkeypatch, payload):
    monkeypatch.setattr(routing, "_request_json", lambda *args, **kwargs: payload)
    with pytest.raises(routing.RoutingError):
        routing._geocode("Warszawa")


def prepare_route(monkeypatch, payload):
    monkeypatch.setattr(routing, "_geocode", lambda place: (21, 52, "PL") if place == "Warszawa" else (13, 52, "DE"))
    monkeypatch.setattr(routing, "_request_json", lambda *args, **kwargs: payload)


def test_auxiliary_country_failure_keeps_valid_route(monkeypatch):
    prepare_route(monkeypatch, {"code": "Ok", "routes": [{"distance": 600000, "geometry": {"coordinates": [[21, 52], [17, 52], [13, 52]]}}]})
    def unavailable(*args):
        raise routing.RoutingError("Usługa niedostępna")
    monkeypatch.setattr(routing, "_reverse_country", unavailable)
    result = routing.osrm_route("Warszawa", "Berlin")
    assert result["distance_km"] == 600
    assert result["country_codes"] == ["DE", "PL"]
    assert result["warnings"]
    assert result["country_distance_km"] == {}


@pytest.mark.parametrize("payload", [
    [], {"code": "NoRoute"}, {"code": "Ok", "routes": []},
    {"code": "Ok", "routes": [{"distance": float("inf"), "geometry": {"coordinates": [[21, 52], [13, 52]]}}]},
    {"code": "Ok", "routes": [{"distance": 10, "geometry": {"coordinates": [[21, 152], [13, 52]]}}]},
])
def test_invalid_route_data_cannot_reach_map(monkeypatch, payload):
    prepare_route(monkeypatch, payload)
    with pytest.raises(routing.RoutingError):
        routing.osrm_route("Warszawa", "Berlin")


def test_blank_search_does_not_call_services(monkeypatch):
    monkeypatch.setattr(routing, "_request_json", lambda *args, **kwargs: pytest.fail("No network call expected"))
    with pytest.raises(routing.RoutingError, match="Podaj"):
        routing.osrm_route("", "Berlin")


def test_backup_geocoder_preserves_query_and_coordinate_order(monkeypatch):
    calls = []
    def request(url, params, service, **kwargs):
        calls.append((url, params))
        if "nominatim" in url:
            raise routing.RoutingError("Awaria")
        return {"results": [{"longitude": 13.41, "latitude": 52.52, "country_code": "DE"}]}
    monkeypatch.setattr(routing, "_request_json", request)
    assert routing._geocode("Berlin, Niemcy") == (13.41, 52.52, "DE")
    assert calls[-1][1]["name"] == "Berlin, Niemcy"


def test_outage_cooldown_skips_repeated_nominatim_calls(monkeypatch):
    primary = []
    def unavailable(place):
        primary.append(place)
        raise routing.RoutingError("Awaria")
    monkeypatch.setattr(routing, "_geocode_nominatim", unavailable)
    monkeypatch.setattr(routing, "_geocode_open_meteo", lambda place: (21, 52, "PL"))
    routing._geocode("Warszawa")
    routing._geocode("Berlin")
    assert primary == ["Warszawa"]
    with pytest.raises(routing.RoutingError):
        routing._reverse_country(21, 52)


def test_no_backup_results_produces_location_message(monkeypatch):
    monkeypatch.setattr(routing, "_request_json", lambda *args, **kwargs: {})
    with pytest.raises(routing.LocationNotFound, match="Nie znaleziono lokalizacji"):
        routing._geocode_open_meteo("Nieistniejące miasto")


@pytest.mark.parametrize("data", [
    [], {"results": "bad"}, {"results": [None]},
    {"results": [{"longitude": float("inf"), "latitude": 52}]},
    {"error": True, "reason": "unavailable"},
])
def test_invalid_backup_response_is_handled(monkeypatch, data):
    monkeypatch.setattr(routing, "_request_json", lambda *args, **kwargs: data)
    with pytest.raises(routing.RoutingError):
        routing._geocode_open_meteo("Warszawa")


def test_both_geocoders_failing_has_combined_message(monkeypatch):
    def unavailable(*args):
        raise routing.RoutingError("Awaria")
    monkeypatch.setattr(routing, "_geocode_nominatim", unavailable)
    monkeypatch.setattr(routing, "_geocode_open_meteo", unavailable)
    with pytest.raises(routing.RoutingError, match="Wyszukiwarki miejsc"):
        routing._geocode("Warszawa")

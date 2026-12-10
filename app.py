from __future__ import annotations

import json
import hashlib
import math
from pathlib import Path
from datetime import date, datetime, time

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from src.cargo_calculator import Cargo
from src.delay_model import configurations_delay_risk, risk_level, train_delay_model
from src.fleet_optimizer import enumerate_feasible_configurations, validate_fleet
from src.recommender_engine import additional_services, apply_topsis, select_recommendations
from src.routing_service import osrm_route
from src.toll_calculator import vehicle_toll_quote


ROOT = Path(__file__).parent


def load_json(name: str) -> list[dict] | dict:
    """Read editable project data on every rerun, avoiding stale Streamlit cache."""
    with (ROOT / "data" / name).open(encoding="utf-8") as file:
        return json.load(file)


@st.cache_resource
def load_delay_model():
    """Train the small reproducible ML model once per Streamlit process."""
    data = pd.read_csv(ROOT / "data" / "synthetic_deliveries.csv")
    return train_delay_model(data)


def money(value: float) -> str:
    return f"{value:,.0f} PLN".replace(",", " ")


RECOMMENDATION_COPY = {
    "Smart Match": {
        "title": "Najlepsze dopasowanie",
        "description": "Najwyższy łączny wynik TOPSIS, zgodny z Twoimi wagami: koszt, czas, CO2e, wykorzystanie i ryzyko opóźnienia.",
    },
    "Economy": {
        "title": "Najtańsza alternatywa",
        "description": "Najniższy koszt spośród wariantów innych niż Najlepsze dopasowanie. Pokazuje kompromis cenowy.",
    },
    "Time-Critical": {
        "title": "Najszybsza alternatywa",
        "description": "Najkrótsze ETA spośród pozostałych wariantów. Przydatne, gdy termin jest ważniejszy niż koszt.",
    },
}

def render_recommendation(kind: str, result: dict) -> None:
    copy = RECOMMENDATION_COPY[kind]
    with st.container(border=True):
        st.subheader(copy["title"], help=copy["description"])

        st.markdown(f"**Wariant:** {result['label']}")
        st.metric("Koszt całkowity", money(result["total_cost_pln"]))
        primary = st.columns(2)
        primary[0].metric("Czas dostawy", f"{result['eta_hours']:.1f} h", help="Szacowany czas do dostawy, razem z przerwami i odpoczynkami w uproszczonym modelu.")
        primary[1].metric("CO₂e", f"{result['co2e_kg']:.0f} kg", help="Szacowana emisja z zużycia paliwa na odcinku ładownym i pustym.")
        secondary = st.columns(2)
        secondary[0].metric("Ryzyko opóźnienia", f"{result['delay_risk_pct']:.0f}%", help="Predykcja modelu Random Forest wytrenowanego na danych syntetycznych. To ryzyko operacyjne, nie gwarancja dotrzymania deadline.")
        secondary[1].metric("Dopasowanie", f"{result['topsis_score']:.0f}/100", help="TOPSIS: wynik od 0 do 100. Im wyższy, tym lepiej wariant pasuje do wag ustawionych w sekcji Priorytety użytkownika.")


def route_map(route: dict) -> go.Figure:
    coordinates = route["coordinates"]
    longitude = [point[0] for point in coordinates]
    latitude = [point[1] for point in coordinates]
    figure = go.Figure()
    figure.add_trace(go.Scattergeo(lon=longitude, lat=latitude, mode="lines", line={"width": 3, "color": "#0b6e99"}, hoverinfo="skip", name="Trasa OSRM"))
    figure.add_trace(go.Scattergeo(lon=[longitude[0], longitude[-1]], lat=[latitude[0], latitude[-1]], mode="markers", marker={"size": 9, "color": ["#16a34a", "#dc2626"]}, text=["Start", "Cel"], hovertemplate="%{text}<extra></extra>", name="Punkty trasy"))
    figure.update_geos(scope="europe", showland=True, landcolor="#edf2f7", countrycolor="#94a3b8", showcountries=True)
    figure.update_layout(height=380, margin={"l": 0, "r": 0, "t": 25, "b": 0}, title="Orientacyjny przebieg trasy")
    return figure


st.set_page_config(page_title="OptiFleet RecSys", page_icon="🚚", layout="wide")
st.title("OptiFleet RecSys")
st.caption("Dobierz pojazdy do ładunku i porównaj koszt, czas dostawy oraz ryzyko opóźnienia.")
st.markdown("""
<style>
    .block-container { max-width: 1440px; padding-top: 2rem; }
    [data-testid="stMetricValue"] { font-size: 1.65rem; }
    [data-testid="stMetricLabel"] { white-space: normal; }
    .stTabs [role="tab"] { font-size: 1rem; }
</style>
""", unsafe_allow_html=True)
if "wizard_step" not in st.session_state:
    st.session_state.wizard_step = 1
# Keep editable values when their widgets are absent on another wizard page.
for saved_key in list(st.session_state):
    if (saved_key.startswith("ui_") and not saved_key.startswith(("ui_segments_", "ui_quotes_"))) or saved_key in ("countries_on_route", "international_transport"):
        st.session_state[saved_key] = st.session_state[saved_key]
st.caption(f"Krok {st.session_state.wizard_step} z 3")

vehicles = st.session_state.get("fleet_values", load_json("fleet_catalog.json"))
specific_country_profiles = load_json("country_profiles.json")
european_countries = load_json("european_countries.json")
country_by_code = {
    country["code"]: {
        **country,
        "heavy_speed_cap_kph": 999,
        "light_speed_cap_kph": 999,
        "toll_note": "Brak zweryfikowanej taryfy w repozytorium — wpisz stawkę z oficjalnego kalkulatora dla daty i klasy pojazdu.",
        "restriction_note": "Brak zweryfikowanego lokalnego limitu prędkości w repozytorium — używany jest konserwatywny parametr pojazdu; sprawdź zakazy, strefy i HGV.",
        "toll_model": "Taryfa wymaga weryfikacji w krajowym systemie poboru opłat",
        "toll_url": "https://transport.ec.europa.eu/transport-modes/road/road-charging_en",
    }
    for country in european_countries
}
country_by_code.update({country["code"]: country for country in specific_country_profiles})
if "countries_on_route" not in st.session_state:
    st.session_state.countries_on_route = ["PL"]
if "international_transport" not in st.session_state:
    st.session_state.international_transport = False
if "route_data" not in st.session_state:
    st.session_state.route_data = None


def sync_international_transport() -> None:
    """Country choice is also the default legal scope of a cross-border order."""
    st.session_state.international_transport = len(st.session_state.countries_on_route) > 1


def country_help() -> str:
    return """Co dodaje ta zakładka do kalkulacji?

• wybiera profile krajowe: Polska ma zweryfikowany limit prędkości, a pozostałe profile nie nadpisują konserwatywnej prędkości eksploatacyjnej pojazdu bez danych trasowych;
• włącza zakres przewozu międzynarodowego dla pojazdów 2,5–3,5 t;
• pokazuje ostrzeżenia o opłatach, zakazach i strefach HGV;
• po trasie OSRM proponuje kraje tranzytowe;
• tworzy tabelę do wpisania kilometrów oraz stawek opłat osobno dla każdego kraju.

Wynik automatyczny jest propozycją — potwierdź kraje i dane taryfowe przed ofertą."""


if st.session_state.wizard_step == 1:
    route_column, economics_column = st.columns(2, gap="large")
    with route_column:
        st.header("Trasa")
        route_mode = st.radio("Źródło dystansu", ["OSRM + mapa", "Ręcznie"], horizontal=True, help="Ręczny dystans z planu przewozu albo trasa z OSRM. OSRM ma profil samochodowy, nie HGV.", key="ui_route_mode")
        route_data = None
        if route_mode == "Ręcznie":
            distance_km = st.number_input("Dystans drogowy [km]", min_value=1.0, value=850.0, step=10.0, help="Dystans od załadunku do rozładunku, bez pustego powrotu.", key="ui_distance_km")
            route_source = "Dystans podany przez użytkownika"
        else:
            origin = st.text_input("Punkt startu", "Warszawa, Polska", help="Miasto i państwo załadunku, np. „Warszawa, Polska”.", key="ui_origin")
            destination = st.text_input("Punkt docelowy", "Berlin, Niemcy", help="Miasto i państwo rozładunku, np. „Berlin, Niemcy”.", key="ui_destination")
            if st.button("Pobierz trasę, mapę i kraje", help="Pobiera geometrię trasy oraz próbkuje kraje na jej przebiegu."):
                try:
                    with st.spinner("Wyznaczanie trasy i wykrywanie krajów..."):
                        route_data = osrm_route(origin, destination)
                        route_data["query"] = (origin.strip(), destination.strip())
                        st.session_state.route_data = route_data
                        st.session_state["ui_distance_km"] = float(route_data["distance_km"])
                        known_codes = [code for code in route_data["country_codes"] if code in country_by_code]
                        if known_codes:
                            st.session_state.countries_on_route = known_codes
                            st.session_state.international_transport = len(known_codes) > 1
                except (requests.RequestException, ValueError) as error:
                    st.error(f"Nie udało się pobrać trasy: {error}")
            route_data = st.session_state.route_data
            if route_data and route_data.get("query") != (origin.strip(), destination.strip()):
                route_data = None
            route_distance = route_data["distance_km"] if route_data else 850.0
            distance_km = st.number_input("Dystans OSRM [km]", min_value=1.0, value=float(route_distance), step=10.0, help="Możesz poprawić dystans, gdy masz zweryfikowaną trasę HGV.", key="ui_distance_km")
            route_source = route_data["source"] if route_data else "Nie pobrano — użyto wartości domyślnej"

        selected_codes = st.multiselect("Kraje na trasie", options=list(country_by_code), key="countries_on_route", format_func=lambda code: f"{code} — {country_by_code[code]['name']}", on_change=sync_international_transport, help=country_help())
        if not selected_codes:
            st.warning("Wybierz co najmniej jeden kraj; tymczasowo użyto profilu Polski.")
            selected_codes = ["PL"]
        if route_data:
            st.caption(f"Wykryto automatycznie: {', '.join(route_data['country_codes']) or 'brak danych'}")
        international = st.checkbox("Przewóz międzynarodowy lub kabotaż", key="international_transport", help="Po wykryciu więcej niż jednego kraju opcja włącza się automatycznie. Wpływa m.in. na zakres przepisów dla pojazdów 2,5–3,5 t.")


    with economics_column:
        st.header("Ekonomia")
        fuel_price = st.number_input("Cena paliwa netto [PLN/l]", min_value=1.0, value=6.30, step=0.10, help="Wpisz cenę netto z wyceny lub faktury. Domyślne 6,30 to przykład. Taryfy AT i koszty katalogu stosuj na tej samej podstawie netto.", key="ui_fuel_price")
        driver_multiplier = st.number_input("Mnożnik stawek kierowców", min_value=0.1, value=1.0, step=0.05, help="1,00 używa stawek z katalogu. Busy i TIR-y mają osobne stawki bazowe; zmień mnożnik np. dla pracy nocnej.", key="ui_driver_multiplier")
        empty_distance = st.number_input("Puste km / pozycjonowanie [km]", min_value=0.0, value=0.0, step=10.0, help="Dojazd po pojazd lub powrót. Wpływa na koszt, emisję i czas pracy, ale nie na ETA dostawy.", key="ui_empty_distance")
        operation_hours = st.number_input("Łączny załadunek i rozładunek [h]", min_value=0.0, value=1.5, step=0.25, help="Suma czasu operacji dla jednego pojazdu, np. 0,75 h + 0,75 h.", key="ui_operation_hours")
        ten_hour_day = st.checkbox("Dopuść jednorazowy dzień jazdy 10 h", value=False, help="Uproszczenie. Przedłużenie do 10 h jest dozwolone maksymalnie dwa razy w tygodniu.", key="ui_ten_hour_day")


    if route_mode == "OSRM + mapa" and route_data:
        st.plotly_chart(route_map(route_data), width="stretch", config={"displayModeBar": False})
        st.caption("Trasa samochodowa OSRM. Kraje i kilometry są przybliżone. Przed przewozem sprawdź przebieg HGV.")
    elif route_mode == "OSRM + mapa":
        st.info("Wpisz punkty i pobierz trasę, aby wyświetlić mapę.")
    st.subheader("Odcinki płatne i data taryfy")
    travel_date = st.date_input("Data przejazdu", value=date.today(), help="Taryfy wbudowane zostały sprawdzone 10.12.2026. Po 2026 roku wymagają ponownej weryfikacji.", key="ui_travel_date")
    st.caption("Wpisz wyłącznie kilometry sieci płatnej, osobno z ładunkiem i na pusto. OSRM nie rozpoznaje odcinków płatnych. Dla Polski możesz dodać osobne wiersze A/S i G/GP. Kurs EUR jest parametrem wyceny.")
    segment_rows = [{"country": code, "road_class": "A/S", "paid_km": 0.0, "empty_paid_km": 0.0, "fx": 1.0 if code == "PL" else 4.25} for code in selected_codes]
    segment_storage_key = f"segments_{'_'.join(selected_codes)}"
    segment_rows = st.session_state.get(segment_storage_key, segment_rows)
    segment_frame = st.data_editor(pd.DataFrame(segment_rows), key=f"ui_{segment_storage_key}", hide_index=True, num_rows="dynamic", width="stretch",
        column_config={
            "country": st.column_config.SelectboxColumn("Kod kraju", options=selected_codes, required=True),
            "road_class": st.column_config.SelectboxColumn("Klasa drogi PL", options=["A/S", "G/GP"], required=True),
            "paid_km": st.column_config.NumberColumn("Płatne km z ładunkiem", min_value=0.0, required=True),
            "empty_paid_km": st.column_config.NumberColumn("Płatne km na pusto", min_value=0.0, required=True),
            "fx": st.column_config.NumberColumn("PLN za 1 EUR (PL = 1)", min_value=0.0001, required=True),
        })
    segments = segment_frame.to_dict("records")
    st.session_state[segment_storage_key] = segments
    toll_scope_confirmed = st.checkbox("Potwierdzam płatne kilometry i kursy, również gdy wynoszą zero", help="Sprawdź odcinki w krajowym kalkulatorze opłat. W kroku drugim dodasz winiety, koncesje i opłaty specjalne dla każdego pojazdu.", key="ui_toll_scope_confirmed")
    for code in selected_codes:
        tariff = load_json("toll_rates.json").get(code)
        source = tariff["source"] if tariff else country_by_code[code]["toll_url"]
        st.markdown(f"[{country_by_code[code]['name']} — źródło opłat]({source})")
    if st.button("Potwierdź trasę i przejdź do ładunku", type="primary"):
        segment_numbers = segment_frame[["paid_km", "empty_paid_km", "fx"]]
        if not selected_codes or segment_frame.empty or segment_frame.isna().any().any():
            st.error("Uzupełnij kraje i wszystkie wartości tabeli odcinków.")
        elif set(segment_frame["country"]) != set(selected_codes):
            st.error("Tabela musi obejmować wszystkie wybrane kraje.")
        elif (segment_numbers < 0).any().any() or (segment_frame["fx"] <= 0).any() or not all(segment_numbers.map(lambda x: float("-inf") < float(x) < float("inf")).all()):
            st.error("Kilometry muszą być nieujemne, a kursy dodatnie i skończone.")
        elif any(row["country"] == "PL" and row["fx"] != 1 for row in segments):
            st.error("Dla Polski kurs PLN musi wynosić 1.")
        elif segment_frame["paid_km"].sum() > distance_km + 1 or segment_frame["empty_paid_km"].sum() > empty_distance + 1:
            st.error("Kilometry płatne przekraczają dystans z ładunkiem lub dystans pusty.")
        elif not toll_scope_confirmed:
            st.error("Potwierdź podział kilometrów płatnych i kursy.")
        elif route_mode == "OSRM + mapa" and not route_data:
            st.error("Pobierz trasę albo wybierz ręczny dystans.")
        else:
            st.session_state.route_inputs = {name: value for name, value in {
                "distance_km": distance_km, "route_source": route_source, "route_mode": route_mode,
                "route_data": route_data, "selected_codes": selected_codes, "international": international,
                "fuel_price": fuel_price, "driver_multiplier": driver_multiplier, "empty_distance": empty_distance,
                "operation_hours": operation_hours, "ten_hour_day": ten_hour_day, "segments": segments, "travel_date": travel_date,
            }.items()}
            st.session_state.pop("result_bundle", None)
            st.session_state.wizard_step = 2
            st.rerun()
    st.stop()

distance_km = st.session_state.route_inputs["distance_km"]
route_source = st.session_state.route_inputs["route_source"]
route_mode = st.session_state.route_inputs["route_mode"]
route_data = st.session_state.route_inputs["route_data"]
selected_codes = st.session_state.route_inputs["selected_codes"]
international = st.session_state.route_inputs["international"]
fuel_price = st.session_state.route_inputs["fuel_price"]
driver_multiplier = st.session_state.route_inputs["driver_multiplier"]
empty_distance = st.session_state.route_inputs["empty_distance"]
operation_hours = st.session_state.route_inputs["operation_hours"]
ten_hour_day = st.session_state.route_inputs["ten_hour_day"]
segments = st.session_state.route_inputs["segments"]
travel_date = st.session_state.route_inputs["travel_date"]
toll_rate = 0.0
country_toll_segments = None

if st.session_state.wizard_step == 2:
    st.header("Dane zlecenia")
    st.caption("Uzupełnij ładunek i warunki dostawy. Po uzupełnieniu danych naciśnij Oblicz rekomendacje.")
    left, right = st.columns(2, gap="large")
    with left:
        st.header("Ładunek")
        weight = st.number_input("Łączna masa [kg]", min_value=1.0, value=2600.0, step=50.0, help="Masa całego ładunku razem z paletami i opakowaniem.", key="ui_weight")
        pallets = st.number_input("Palety EPAL 120 × 80 cm", min_value=0, value=18, step=1, help="Liczba palet EPAL. Jedna paleta to 0,4 LDM w modelu.", key="ui_pallets")
        pallet_height = st.number_input("Wysokość palety z ładunkiem [m]", min_value=0.144, value=1.2, step=0.1, help="Łączna wysokość razem z paletą. Służy do sprawdzenia wysokości i objętości.", key="ui_pallet_height")
        units = st.number_input("Dodatkowe jednostki niestandardowe", min_value=0, value=0, step=1, help="Skrzynie, maszyny lub inne jednostki poza paletami.", key="ui_units")
        dims = st.columns(3)
        unit_length = dims[0].number_input("Długość [m]", min_value=0.01, value=1.2, step=0.05, help="Długość jednej jednostki niestandardowej.", key="ui_unit_length")
        unit_width = dims[1].number_input("Szerokość [m]", min_value=0.01, value=0.8, step=0.05, help="Szerokość jednej jednostki niestandardowej.", key="ui_unit_width")
        unit_height = dims[2].number_input("Wysokość [m]", min_value=0.01, value=1.2, step=0.05, help="Wysokość jednej jednostki; musi zmieścić się w pojeździe.", key="ui_unit_height")
        stackable = st.checkbox("Jednostki niestandardowe są piętrowalne", value=False, help="Zaznacz tylko, gdy producent dopuszcza bezpieczne piętrowanie.", key="ui_stackable")
        cargo_value = st.number_input("Wartość ładunku [PLN]", min_value=0.0, value=120000.0, step=10000.0, help="Służy do rekomendacji Cargo; nie jest automatycznie doliczana do kosztu.", key="ui_cargo_value")
        temperature = st.checkbox("Kontrola temperatury", value=False, help="Zaznacz dla ładunku wymagającego kontrolowanej temperatury. Ranking pokaże wyłącznie pozycje oznaczone w katalogu jako „Chłodnia” — obecnie: solówkę chłodnię 18 t oraz ciągnik z naczepą chłodnią. Uzupełnij także wymiary, masę i palety; chłodnia musi pomieścić cały ładunek.", key="ui_temperature")

    with right:
        st.header("Ograniczenia odbiorcy")
        has_ramp = st.checkbox("Odbiorca ma rampę rozładunkową", value=False, help="Bez rampy system odrzuci pojazdy bez windy załadowczej.", key="ui_has_ramp")
        use_max_dmc = st.checkbox("Ograniczenie DMC przy odbiorcy", value=False, help="Włącz dla zakazu tonażowego drogi dojazdowej lub reguły zakładu.", key="ui_use_max_dmc")
        max_dmc = st.number_input("Maksymalna DMC [t]", min_value=1.0, value=12.0, step=0.5, disabled=not use_max_dmc, help="Maksymalna dopuszczalna masa całkowita pojazdu przy odbiorcy.", key="ui_max_dmc")
        max_vehicles = st.slider("Maksymalna liczba pojazdów w wariancie", 1, 4, 3, help="Ogranicza liczbę pojazdów w jednej konfiguracji.", key="ui_max_vehicles")
        use_budget = st.checkbox("Ustal maksymalny budżet", value=False, help="Włącz, jeśli rekomendacja ma zawierać wyłącznie warianty, których całkowity koszt nie przekracza wskazanej kwoty.", key="ui_use_budget")
        max_budget = st.number_input("Maksymalna cena [PLN]", min_value=0.0, value=5000.0, step=100.0, disabled=not use_budget, help="Łączny koszt akceptowany przez klienta. Aplikacja porówna go z paliwem, eksploatacją, kierowcą, podstawieniem i opłatami.", key="ui_max_budget")
        use_deadline = st.checkbox("Ustal deadline dostawy", value=False, help="Włącz, jeśli klient określił maksymalny czas od wyjazdu albo konkretną datę i godzinę, o której ładunek musi być u odbiorcy.", key="ui_use_deadline")
        deadline_mode = st.radio("Sposób określenia deadline", ["Limit czasu od wyjazdu", "Data i godzina przyjazdu"], horizontal=True, disabled=not use_deadline, help="Limit czasu jest wygodny dla symulacji. Data i godzina przyjazdu jest właściwa dla okna dostawy, np. odbiorca przyjmuje towar do 14:00 w piątek.", key="ui_deadline_mode")
        max_delivery_time = st.number_input("Maksymalny czas dostawy [h]", min_value=0.25, value=12.0, step=0.25, disabled=not use_deadline or deadline_mode != "Limit czasu od wyjazdu", help="Czas od rozpoczęcia operacji do dostawy. Model uwzględnia jazdę, przerwy, odpoczynek dzienny oraz załadunek i rozładunek.", key="ui_max_delivery_time")
        if use_deadline and deadline_mode == "Data i godzina przyjazdu":
            date_columns = st.columns(2)
            departure_date = travel_date
            date_columns[0].caption(f"Data wyjazdu z kroku 1 — {travel_date:%d.%m.%Y}")
            departure_time = date_columns[0].time_input("Godzina wyjazdu", value=time(8, 0), help="Godzina rozpoczęcia załadunku/operacji. W tej wersji strefa czasowa jest lokalna i nie obsługuje zmian czasu między państwami.", key="ui_departure_time")
            deadline_date = date_columns[1].date_input("Najpóźniejsza data dostawy", value=date.today(), help="Data, do której odbiorca musi otrzymać ładunek.", key="ui_deadline_date")
            deadline_time = date_columns[1].time_input("Najpóźniejsza godzina dostawy", value=time(20, 0), help="Koniec okna dostawy, np. 14:00 oznacza, że ETA musi być nie większe niż 14:00.", key="ui_deadline_time")
    with st.expander("Priorytety użytkownika", expanded=True):
        st.caption("Zwiększ wagę kryterium, które jest ważniejsze dla tego zlecenia.")
        cost_weight = st.slider("Koszt", 0, 100, 45, help="Wyższa wartość preferuje niższy koszt całkowity.", key="ui_cost_weight")
        time_weight = st.slider("Czas", 0, 100, 35, help="Wyższa wartość preferuje krótsze ETA.", key="ui_time_weight")
        co2_weight = st.slider("CO2e", 0, 100, 10, help="Wyższa wartość preferuje niższą estymowaną emisję.", key="ui_co2_weight")
        utilization_weight = st.slider("Wykorzystanie przestrzeni", 0, 100, 10, help="Wyższa wartość preferuje lepsze użycie masy, LDM lub objętości.", key="ui_utilization_weight")
        delay_risk_weight = st.slider("Ryzyko opóźnienia (ML)", 0, 100, 20, help="Wyższa wartość silniej premiuje warianty o niższym ryzyku opóźnienia przewidzianym przez model Random Forest. Model jest demonstracyjny i wytrenowany na danych syntetycznych.", key="ui_delay_risk_weight")

    with st.expander("Edytuj katalog pojazdów", expanded=False):
        st.caption("Katalog opisuje scenariusze pojazdów. Ładowność sprawdź po zabudowie i montażu windy, łącznie z kierowcą, paliwem oraz wyposażeniem. Koszty i spalanie zastąp danymi floty.")
        st.write("Zmiana dowolnej wartości w tej tabeli działa natychmiast w kolejnej kalkulacji. Parametry są przechowywane tylko w bieżącej sesji przeglądarki — plik `fleet_catalog.json` pozostaje niezmieniony.")
        st.caption("Przykład: dla własnej floty wpisz rzeczywiste spalanie z telematyki, koszt kierowcy z kalkulacji firmy oraz wewnętrzne wymiary zabudowy. Ładowność oznacza masę towaru, a DMC masę dopuszczalną pojazdu — nie są tym samym.")
        fleet_frame = pd.DataFrame(vehicles)
        if "temperature_controlled" not in fleet_frame:
            fleet_frame["temperature_controlled"] = False
        fleet_frame["temperature_controlled"] = fleet_frame["temperature_controlled"].astype("boolean").fillna(False).astype(bool)
        vehicle_columns = [
            "id", "name", "dmc_t", "technical_mass_t", "axles", "co2_class", "euro_class", "payload_kg", "pallet_capacity", "ldm_capacity", "interior_length_m", "interior_width_m", "interior_height_m",
            "volume_m3", "fuel_l_per_100km", "maintenance_pln_per_km", "driver_cost_pln_per_hour", "dispatch_fee_pln", "default_speed_kph", "tail_lift", "temperature_controlled", "co2e_kg_per_litre",
        ]
        column_names = {
            "id": "ID", "name": "Pojazd", "technical_mass_t": "Masa techniczna F.1 [t]", "axles": "Osie", "co2_class": "Klasa CO₂", "euro_class": "Euro", "dmc_t": "DMC [t]", "payload_kg": "Ładowność [kg]", "pallet_capacity": "Palety EPAL", "ldm_capacity": "LDM",
            "interior_length_m": "Dł. wew. [m]", "interior_width_m": "Szer. wew. [m]", "interior_height_m": "Wys. wew. [m]", "volume_m3": "Objętość [m³]",
            "fuel_l_per_100km": "Spalanie [l/100 km]", "maintenance_pln_per_km": "Eksploatacja [PLN/km]", "driver_cost_pln_per_hour": "Kierowca [PLN/h]",
            "dispatch_fee_pln": "Podstawienie [PLN]", "default_speed_kph": "Prędkość modelowa [km/h]", "tail_lift": "Winda", "temperature_controlled": "Chłodnia", "co2e_kg_per_litre": "CO2e [kg/l]",
        }
        fleet_editor = st.data_editor(
            fleet_frame[vehicle_columns].rename(columns=column_names), key=f"fleet_editor_v{len(fleet_frame)}", width="stretch", hide_index=True, disabled=["ID"],
            column_config={
                "Pojazd": st.column_config.TextColumn(help="Nazwa wyświetlana w rekomendacji, np. „Solówka 12 t z windą”."),
                "DMC [t]": st.column_config.NumberColumn(min_value=0.1, help="Dopuszczalna masa całkowita pojazdu; decyduje o ograniczeniach wjazdu i klasie opłaty."),
                "Ładowność [kg]": st.column_config.NumberColumn(min_value=1.0, help="Maksymalna masa towaru, którą pojazd może zabrać. Nie wpisuj tu DMC."),
                "Palety EPAL": st.column_config.NumberColumn(min_value=0, help="Maksymalna liczba standardowych palet 120 × 80 cm."),
                "LDM": st.column_config.NumberColumn(min_value=0.1, format="%.2f", help="Długość przestrzeni ładunkowej w metrach ładownych; kontroluje powierzchnię podłogi."),
                "Spalanie [l/100 km]": st.column_config.NumberColumn(min_value=0.0, format="%.1f", help="Średnie zużycie paliwa z telematyki lub kalkulacji firmowej; obejmij typową masę i trasę."),
                "Eksploatacja [PLN/km]": st.column_config.NumberColumn(min_value=0.0, format="%.2f", help="Koszt serwisu, opon i eksploatacji na kilometr, bez paliwa."),
                "Kierowca [PLN/h]": st.column_config.NumberColumn(min_value=0.0, format="%.2f", help="Efektywny koszt godziny zaangażowania kierowcy. Model mnoży go przez czas jazdy, operacji, przerw i odpoczynków. Wymaga kalibracji kosztami firmy."),
                "Podstawienie [PLN]": st.column_config.NumberColumn(min_value=0.0, help="Jednorazowy koszt uruchomienia pojazdu: planowanie, podjazd i obsługa."),
                "Prędkość modelowa [km/h]": st.column_config.NumberColumn(min_value=10.0, help="Realna średnia eksploatacyjna, nie limit na znaku. Dla ciężarówki na trasie krajowej zwykle będzie niższa niż 80 km/h."),
                "Winda": st.column_config.CheckboxColumn(help="Zaznacz, jeśli pojazd ma działającą windę i może obsłużyć odbiorcę bez rampy."),
                "Chłodnia": st.column_config.CheckboxColumn(help="Zaznacz wyłącznie, jeśli pojazd utrzymuje wymaganą temperaturę i jest dostępny dla tego zlecenia."),
            },
        )
        inverse_names = {display: field for field, display in column_names.items()}
        vehicles = fleet_editor.rename(columns=inverse_names).to_dict("records")
        st.session_state.fleet_values = vehicles



    st.subheader("Opłaty dla pojazdów")
    st.caption("Stawki PL, DE i AT dobierane są do parametrów każdego pojazdu. Dla pozostałych krajów, innych klas i dat wpisz pełną kwotę z kalkulatora. Uwzględnij winiety, koncesje, mosty i tunele także dla busów. Kwoty w PLN, na jeden pojazd, łącznie z przejazdem pustym.")
    try:
        validate_fleet(vehicles)
    except (ValueError, TypeError) as error:
        st.error(str(error))
        st.stop()
    available_vehicles = [vehicle for vehicle in vehicles if
        (not temperature or vehicle.get("temperature_controlled"))
        and (has_ramp or vehicle["tail_lift"])
        and (not use_max_dmc or vehicle["dmc_t"] <= max_dmc)]
    tariffs = load_json("toll_rates.json")
    quote_rows = []
    for vehicle in available_vehicles:
        quote = vehicle_toll_quote(vehicle, segments, travel_date, tariffs)
        quote_rows.append({
            "id": vehicle["id"], "Pojazd": vehicle["name"],
            "Taryfa bazowa [PLN]": quote["amount_pln"],
            "Dopłaty [PLN]": 0.0, "Pełna kwota z kalkulatora [PLN]": None,
            "Źródło kwoty ręcznej": "",
            "Zakres": " + ".join(quote["missing_countries"]) if quote["missing_countries"] else "PL/DE/AT — taryfa odcinków standardowych",
        })
    quote_signature = hashlib.sha256(json.dumps([vehicles, segments, str(travel_date), temperature, has_ramp, use_max_dmc, max_dmc], sort_keys=True).encode()).hexdigest()[:12]
    quote_rows = st.session_state.get(f"quotes_{quote_signature}", quote_rows)
    quote_frame = st.data_editor(pd.DataFrame(quote_rows, columns=["id", "Pojazd", "Taryfa bazowa [PLN]", "Dopłaty [PLN]", "Pełna kwota z kalkulatora [PLN]", "Źródło kwoty ręcznej", "Zakres"]),
        key=f"ui_quotes_{quote_signature}", width="stretch", hide_index=True,
        disabled=["id", "Pojazd", "Taryfa bazowa [PLN]", "Zakres"],
        column_config={
            "Dopłaty [PLN]": st.column_config.NumberColumn(min_value=0.0),
            "Pełna kwota z kalkulatora [PLN]": st.column_config.NumberColumn(min_value=0.0, help="Zastępuje taryfę bazową i dopłaty. Wpisz pełną kwotę za całą trasę tego pojazdu, w tym odcinki puste."),
        })
    st.session_state[f"quotes_{quote_signature}"] = quote_frame.to_dict("records")
    fees_confirmed = st.checkbox("Sprawdziłem opłaty dodatkowe i pełne kwoty dla krajów bez taryfy", help="W razie braku dodatkowych opłat pozostaw dopłatę zero. Przy ręcznej kwocie wpisz link lub nazwę kalkulatora.", key="ui_fees_confirmed")
    if st.button("Wróć do trasy"):
        st.session_state.wizard_step = 1
        st.rerun()
    if st.button("Oblicz rekomendacje", type="primary"):
        if not available_vehicles:
            st.error("Brak pojazdów zgodnych z temperaturą, rampą i DMC.")
            st.stop()
        try:
            validate_fleet(vehicles)
        except (ValueError, TypeError) as error:
            st.error(str(error))
            st.stop()
        if not fees_confirmed:
            st.error("Potwierdź sprawdzenie opłat dodatkowych.")
            st.stop()
        toll_by_vehicle = {vehicle["id"]: 0.0 for vehicle in vehicles}
        for row in quote_frame.to_dict("records"):
            override = row["Pełna kwota z kalkulatora [PLN]"]
            amount = None
            if pd.notna(override):
                amount = override
            elif pd.notna(row["Taryfa bazowa [PLN]"]):
                amount = row["Taryfa bazowa [PLN]"] + row["Dopłaty [PLN]"]
            if amount is None or not math.isfinite(float(amount)) or amount < 0:
                st.error(f"Uzupełnij pełną kwotę opłat dla pojazdu {row['Pojazd']}.")
                st.stop()
            if pd.notna(override) and (pd.isna(row["Źródło kwoty ręcznej"]) or not str(row["Źródło kwoty ręcznej"]).strip()):
                st.error("Podaj źródło ręcznie wprowadzonej kwoty.")
                st.stop()
            toll_by_vehicle[row["id"]] = float(amount)
        profiles = [country_by_code[code] for code in selected_codes]
        cargo = Cargo(weight, int(pallets), unit_length, unit_width, unit_height, int(units), stackable, cargo_value, temperature, pallet_height)
        deadline_eta_hours = None
        deadline_label = None
        if use_deadline:
            if deadline_mode == "Data i godzina przyjazdu":
                departure_at = datetime.combine(departure_date, departure_time)
                deadline_at = datetime.combine(deadline_date, deadline_time)
                deadline_eta_hours = (deadline_at - departure_at).total_seconds() / 3600
                deadline_label = deadline_at.strftime("%d.%m.%Y %H:%M")
                if deadline_eta_hours <= 0:
                    st.error("Deadline musi wypadać po planowanym wyjeździe.")
                    st.stop()
            else:
                deadline_eta_hours = max_delivery_time
                deadline_label = f"≤ {max_delivery_time:.2f} h od wyjazdu"
        total_weight = cost_weight + time_weight + co2_weight + utilization_weight + delay_risk_weight
        if total_weight == 0:
            st.error("Ustaw co najmniej jeden priorytet większy od zera.")
            st.stop()
        weights = {
            "cost": cost_weight / total_weight,
            "time": time_weight / total_weight,
            "co2": co2_weight / total_weight,
            "utilization": utilization_weight / total_weight,
            "delay_risk": delay_risk_weight / total_weight,
        }
        metric_inputs = {"distance_km": distance_km, "country_profiles": profiles, "international_or_cabotage": international, "fuel_price_pln": fuel_price, "driver_rate_multiplier": driver_multiplier, "toll_pln_per_heavy_km": toll_rate, "allow_ten_hour_day": ten_hour_day, "operation_hours": operation_hours, "empty_distance_km": empty_distance, "country_toll_segments": country_toll_segments, "toll_by_vehicle": toll_by_vehicle}
        all_configurations = enumerate_feasible_configurations(vehicles, cargo, max_dmc if use_max_dmc else None, not has_ramp, max_vehicles, metric_inputs)
        configurations = [
            configuration for configuration in all_configurations
            if (not use_budget or configuration["total_cost_pln"] <= max_budget)
            and (deadline_eta_hours is None or configuration["eta_hours"] <= deadline_eta_hours)
        ]
        delay_model = load_delay_model()
        risks = configurations_delay_risk(
            delay_model, configurations, distance_km=distance_km,
            country_count=len(selected_codes), international=international,
            operation_hours=operation_hours, empty_distance_km=empty_distance,
            temperature_controlled=temperature, month=travel_date.month,
        )
        configurations = [{**configuration, "delay_risk_pct": risk} for configuration, risk in zip(configurations, risks)]
        ranked = apply_topsis(configurations, weights)
        recommendations = select_recommendations(ranked)


        st.session_state.result_bundle = {
            "ranked": ranked,
            "recommendations": recommendations,
            "all_configurations": all_configurations,
            "delay_model": delay_model,
            "cargo": cargo,
            "vehicles": vehicles,
            "profiles": profiles,
            "use_budget": use_budget,
            "max_budget": max_budget,
            "use_deadline": use_deadline,
            "deadline_label": deadline_label,
            "deadline_eta_hours": deadline_eta_hours,
            "toll_by_vehicle": toll_by_vehicle,
        }
        st.session_state.wizard_step = 3
        st.rerun()
    st.stop()

ranked = st.session_state.result_bundle["ranked"]
recommendations = st.session_state.result_bundle["recommendations"]
all_configurations = st.session_state.result_bundle["all_configurations"]
delay_model = st.session_state.result_bundle["delay_model"]
cargo = st.session_state.result_bundle["cargo"]
vehicles = st.session_state.result_bundle["vehicles"]
profiles = st.session_state.result_bundle["profiles"]
use_budget = st.session_state.result_bundle["use_budget"]
max_budget = st.session_state.result_bundle["max_budget"]
use_deadline = st.session_state.result_bundle["use_deadline"]
deadline_label = st.session_state.result_bundle["deadline_label"]
deadline_eta_hours = st.session_state.result_bundle["deadline_eta_hours"]
toll_by_vehicle = st.session_state.result_bundle["toll_by_vehicle"]
navigation = st.columns(2)
if navigation[0].button("Edytuj trasę"):
    st.session_state.wizard_step = 1
    st.rerun()
if navigation[1].button("Edytuj ładunek i priorytety"):
    st.session_state.wizard_step = 2
    st.rerun()
results_tab, details_tab = st.tabs(["Rekomendacje", "Model AI i założenia"])

with results_tab:
    st.subheader("Wynik rekomendacji")
    limits_caption = []
    if use_budget:
        limits_caption.append(f"Budżet: ≤ {money(max_budget)}")
    if use_deadline:
        limits_caption.append(f"Deadline: {deadline_label}")
    st.caption(f"Dystans ładowny: {distance_km:.0f} km · Puste km: {empty_distance:.0f} · Źródło: {route_source} · LDM: {cargo.required_ldm:.2f} · Objętość: {cargo.required_volume_m3:.1f} m³" + (" · " + " · ".join(limits_caption) if limits_caption else ""))
    if not ranked:
        if all_configurations and (use_budget or use_deadline):
            cheapest = min(all_configurations, key=lambda item: item["total_cost_pln"])
            fastest = min(all_configurations, key=lambda item: item["eta_hours"])
            st.error("Nie znaleziono wariantu mieszczącego się jednocześnie w ustalonym budżecie i/lub deadline.")
            st.info(f"Najtańszy wykonalny wariant: **{cheapest['label']}** — {money(cheapest['total_cost_pln'])}. Najszybszy: **{fastest['label']}** — {fastest['eta_hours']:.1f} h.")
        else:
            st.error("Nie znaleziono wariantu spełniającego ograniczenia ładunku i odbiorcy. Zwiększ limit liczby pojazdów albo zmień ograniczenia odbiorcy.")
    else:
        with st.expander("Jak czytać rekomendacje i wskaźniki?", expanded=False):
            st.markdown("""
            - **Najlepsze dopasowanie** — wariant o najwyższym wyniku łącznym, zgodny z wagami ustawionymi w sekcji „Priorytety użytkownika”.
            - **Najtańsza alternatywa** — inny wariant o najniższym koszcie całkowitym; pozwala porównać oszczędność z kompromisami.
            - **Najszybsza alternatywa** — inny wariant o najkrótszym ETA; wybierz go, gdy najważniejszy jest termin dostawy.
            - **Koszt** obejmuje paliwo, eksploatację, pracę kierowcy, podstawienie i opłaty drogowe. **ETA** to szacowany czas do dostawy. **CO₂e** to estymowana emisja. **Ryzyko opóźnienia** pochodzi z modelu ML na danych syntetycznych. **Wynik dopasowania** (TOPSIS) łączy wszystkie kryteria — wyższy jest lepszy.
            """)
        recommendation_columns = st.columns(3)
        for column, (kind, result) in zip(recommendation_columns, recommendations.items()):
            with column:
                render_recommendation(kind, result)
        table = pd.DataFrame([{"Wariant": item["label"], "Koszt [PLN]": round(item["total_cost_pln"], 0), "ETA [h]": round(item["eta_hours"], 1), "CO2e [kg]": round(item["co2e_kg"], 0), "Ryzyko opóźnienia [%]": round(item["delay_risk_pct"], 1), "Poziom ryzyka": risk_level(item["delay_risk_pct"]), "Wykorzystanie": f"{item['utilization']:.0%}", "TOPSIS": round(item["topsis_score"], 1)} for item in ranked])
        st.subheader("Pełny ranking wariantów")
        st.caption("Tabela zawiera wszystkie wykonalne konfiguracje. Na węższym ekranie przewiń ją poziomo, aby zobaczyć pozostałe kolumny.")
        st.dataframe(
            table,
            width="stretch",
            hide_index=True,
            column_config={
                "Wariant": st.column_config.TextColumn(width="large"),
                "Koszt [PLN]": st.column_config.NumberColumn(format="%.0f"),
                "ETA [h]": st.column_config.NumberColumn(format="%.1f"),
                "CO2e [kg]": st.column_config.NumberColumn(format="%.0f"),
                "Ryzyko opóźnienia [%]": st.column_config.NumberColumn(format="%.1f"),
                "TOPSIS": st.column_config.NumberColumn(format="%.1f"),
            },
        )
        st.subheader("Porównanie wariantów")
        comparison_metrics = ["Koszt [PLN]", "ETA [h]", "CO2e [kg]", "Ryzyko opóźnienia [%]", "TOPSIS"]
        chart_table = table.head(30)
        comparison_chart = go.Figure()
        for index, metric in enumerate(comparison_metrics):
            comparison_chart.add_trace(go.Bar(x=chart_table[metric], y=chart_table["Wariant"], orientation="h",
                name=metric, visible=index == 0, marker_color="#0b6e99"))
        comparison_chart.update_layout(
            updatemenus=[{"buttons": [{"label": metric, "method": "update", "args": [
                {"visible": [index == selected_index for index in range(len(comparison_metrics))]},
                {"xaxis.title.text": metric},
            ]} for selected_index, metric in enumerate(comparison_metrics)], "x": 0, "y": 1.15, "xanchor": "left"}],
            xaxis_title=comparison_metrics[0], yaxis={"autorange": "reversed"}, showlegend=False,
            height=max(420, len(chart_table) * 32), margin={"t": 80})
        st.caption("Wykres pokazuje do 30 najwyżej ocenionych wariantów. Miary przełączają się lokalnie, bez ponownego liczenia rekomendacji.")
        st.plotly_chart(comparison_chart, width="stretch", config={"displayModeBar": False})
        selected = recommendations.get("Smart Match")
        with st.expander("Rozbicie kosztu Smart Match"):
            costs = pd.DataFrame({"Składnik": ["Paliwo", "Eksploatacja", "Kierowcy", "Podstawienie", "Opłaty drogowe"], "PLN": [selected["fuel_cost_pln"], selected["maintenance_cost_pln"], selected["driver_cost_pln"], selected["dispatch_cost_pln"], selected["toll_cost_pln"]]})
            st.dataframe(costs, width="stretch", hide_index=True)
        st.subheader("Usługi dodatkowe i wymagania")
        services = additional_services(cargo, selected, distance_km)
        if services:
            for service in services:
                st.info(f"**{service['type']}: {service['title']}** — {service['reason']}")
        else:
            st.success("Brak dodatkowych rekomendacji dla tego zlecenia.")


with details_tab:
    st.subheader("Wiarygodność danych")
    st.write("Taryfy standardowe PL, DE i AT sprawdzono 10.12.2026. Wynik opłat zależy od zadeklarowanych kilometrów płatnych, kursów, parametrów pojazdów oraz dopłat. Kwoty ręczne pochodzą ze źródeł wskazanych przez użytkownika.")
    st.write("Ładowność, spalanie, prędkość, koszty kierowcy i eksploatacji w katalogu są parametrami scenariusza. Przed ofertą zastąp je danymi floty. Współczynnik 3,15 kg CO₂e/l jest przykładowym założeniem emisji.")
    st.write("Dobór sumuje zdolności pojazdów. Podział sztuk, naciski osi, nadkola, drzwi, udźwig windy i wymagany zakres temperatury wymagają weryfikacji planu załadunku.")
    st.dataframe(pd.DataFrame([{"Pojazd": vehicle["name"], "Opłaty na 1 pojazd [PLN]": toll_by_vehicle[vehicle["id"]]} for vehicle in vehicles]), hide_index=True, width="stretch")
    with st.expander("Model AI: predykcja ryzyka opóźnienia", expanded=True):
        st.write("Model **Random Forest** szacuje ryzyko opóźnienia operacyjnego na podstawie dystansu, DMC, liczby państw, transportu międzynarodowego, odpoczynku, czasu operacji, pustych kilometrów, chłodni i miesiąca.")
        st.warning("Model jest wytrenowany na danych syntetycznych. Jego wynik służy wyłącznie demonstracji projektu AI i nie stanowi prognozy biznesowej bez walidacji na danych historycznych przewoźnika.")
        metric_columns = st.columns(5)
        for column, (name, value) in zip(metric_columns, delay_model.metrics.items()):
            column.metric(name.upper().replace("_", "-"), f"{value:.2f}", help="Wynik na odseparowanym zbiorze testowym danych syntetycznych.")
        st.caption(f"Zbiór: {delay_model.training_rows} rekordów syntetycznych · podział 75% trening / 25% test. Szczegóły: `docs/ML_DELAY_MODEL.md`.")
        importance = delay_model.feature_importance.copy()
        importance["Ważność"] = importance["Ważność"].map(lambda value: f"{value:.1%}")
        st.dataframe(importance, width="stretch", hide_index=True)

    with st.expander("Parametry floty użyte w kalkulacji"):
        fleet_table = pd.DataFrame([{"Pojazd": vehicle["name"], "Ładowność [kg]": vehicle["payload_kg"], "Palety": vehicle["pallet_capacity"], "Spalanie [l/100 km]": vehicle["fuel_l_per_100km"], "Kierowca [PLN/h]": vehicle["driver_cost_pln_per_hour"], "Prędkość modelowa [km/h]": vehicle["default_speed_kph"]} for vehicle in vehicles])
        st.dataframe(fleet_table, width="stretch", hide_index=True)
    with st.expander("Założenia i ostrzeżenia prawne"):
        st.write("Czas jazdy jest uproszczoną symulacją pojedynczego kierowcy; nie zastępuje analizy tygodniowego grafiku ani dyspozytora.")
        if ten_hour_day:
            st.warning("Model zastosował dzień 10 h. W rzeczywistości przedłużenie do 10 h wolno zastosować najwyżej dwa razy w tygodniu.")
        for profile in profiles:
            st.write(f"**{profile['name']}**: {profile['toll_note']} {profile['restriction_note']}")


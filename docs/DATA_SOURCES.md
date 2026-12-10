# Źródła danych i polityka aktualizacji

## Zasada projektu

Katalog floty jest przykładowy i jawnie oznaczony jako taki. Parametry konkretnego przewoźnika (ładowność, zużycie paliwa, koszt podstawienia, typ zabudowy) muszą zostać zastąpione danymi z jego floty. Aplikacja nigdy nie powinna przedstawiać estymacji jako taryfy obowiązującej na trasie.

## Przepisy i opłaty

| Zakres | Źródło referencyjne | Jak używane w MVP |
| --- | --- | --- |
| Czas jazdy, przerwy i odpoczynki w UE | [Rozporządzenie (WE) 561/2006](https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX%3A02006R0561-20241231) | Reguła 4,5 h / 45 min / 9 h; opcjonalny model jednego dnia 10 h. |
| Tachograf dla lekkich pojazdów w przewozie międzynarodowym | [Komisja Europejska](https://transport.ec.europa.eu/transport-modes/road/tachograph_en) | Od 1.07.2026 włącza do zakresu pojazdy ponad 2,5 t w transporcie międzynarodowym/kabotażu. |
| Polska — prędkość | [GDDKiA](https://www.gov.pl/web/gddkia/limity-predkosci-na-autostradach-i-drogach-ekspresowych2) | Limit 80 km/h dla pojazdów powyżej 3,5 t na A/S. |
| Polska — e-TOLL | [e-TOLL](https://etoll.gov.pl/system-e-toll/stawki-i-platnosci/) | Migawka od 01.02.2026 dla A/S i G/GP, grup DMC i Euro. Użytkownik potwierdza kilometry płatne. |
| Niemcy — Lkw-Maut | [Bundesministerium für Verkehr](https://www.bmv.de/SharedDocs/DE/Artikel/StV/Strassenverkehr/lkw-maut.html) | Migawka Toll Collect dla Euro 6 i CO₂ 1–4, z podziałem na masę techniczną i osie. |
| Czechy — e-myto | [MYTO CZ](https://myto.gov.cz/en/charged-vehicles/vehicles-subject-to-toll-payment) | Potwierdza, że taryfa zależy od dystansu, masy, osi i klas emisji; w MVP jest ostrzeżeniem dla kraju trasy. |
| Słowacja — e-myto | [National Motorway Company](https://ndsas.sk/public/en/charging/electronic-toll) | Potwierdza zależność od odcinków, kategorii pojazdu, klasy emisji i osi. |
| Emisje | [ISO 14083:2023](https://www.iso.org/standard/78864.html) | Docelowa metodyka. MVP liczy przejrzystą estymację z zużycia paliwa i współczynnika CO2e. |

## Aktualizacja danych

1. Przed demonstracją pobierz aktualne stawki dla daty przejazdu z oficjalnego kalkulatora danego państwa.
2. Zapisz w danych datę obowiązywania, walutę, kraj, klasę Euro/CO2, DMC, liczbę osi i klasę drogi.
3. Nie przeliczaj taryfy zagranicznej do PLN bez zapisania kursu i daty kursu.
4. Zakazy weekendowe, strefy LEZ/ZFE oraz ograniczenia tonażowe pobieraj z dostawcy routingu HGV albo weryfikuj ręcznie dla konkretnej daty.

## Profile krajów w aplikacji

Lista państw Europy służy do podziału trasy, ustawienia transportu międzynarodowego i zbierania taryf per kraj. Nie wszystkie państwa mają jeden ogólnokrajowy cennik, a taryfy zmieniają się w czasie. Dlatego repozytorium przechowuje tylko zweryfikowane opisy systemów dla Polski, Niemiec, Czech, Słowacji, Francji i Niderlandów oraz linki referencyjne. Pozostałe pozycje odsyłają do ram UE i wymagają wpisania stawki z krajowego źródła.

To jest bardziej rzetelne niż wpisanie jednej „prawdziwej” stawki dla kraju: według zasad UE opłaty dla pojazdów ciężkich są powiązane co najmniej z dystansem i typem pojazdu, a od 2024 r. są różnicowane również według emisji CO₂. [Komisja Europejska — road charging](https://transport.ec.europa.eu/transport-modes/road/road-charging_en).

## Dane routingu

Publiczny OSRM jest użyty wyłącznie do przybliżonego dystansu. Produkcyjny wariant wymaga API HGV, które przyjmuje co najmniej: DMC, liczbę osi, wysokość, szerokość, długość, klasę emisji, ADR i czas wyjazdu.

## Dane syntetyczne do modelu ML

`data/synthetic_deliveries.csv` nie pochodzi od przewoźnika ani z zewnętrznego źródła. Jest deterministycznie generowany przez `scripts/generate_synthetic_deliveries.py` (ziarno 42) wyłącznie na potrzeby demonstracji klasyfikacji opóźnień. Zawiera 2 500 rekordów i cechy operacyjne: dystans, DMC, liczbę krajów, transport międzynarodowy, odpoczynek, czas operacji, puste kilometry, chłodnię i miesiąc.

Etykieta opóźnienia jest probabilistyczna i opiera się na jawnie opisanych założeniach, a nie na rzeczywistych statystykach. Dlatego metryki modelu wolno interpretować tylko jako walidację eksperymentu syntetycznego. Pełny opis znajduje się w `docs/ML_DELAY_MODEL.md`.



## Weryfikacja 10.12.2026

Pełny przegląd każdej grupy parametrów, korekt geometrii floty i ograniczeń kosztów zawiera [PARAMETER_AUDIT.md](PARAMETER_AUDIT.md). Aktualną implementację opłat opisuje ta sekcja oraz przegląd.

- data/toll_rates.json przechowuje taryfy PL, DE i AT z datami i źródłami.
- Dla pozostałych krajów, klas i dat użytkownik może wprowadzić pełne kwoty z kalkulatora wraz ze źródłem. Bez tych danych koszt jest jawnie częściowy i nie blokuje demonstracji.
- Stawka taryfowa jest stosowana do zadeklarowanych kilometrów sieci płatnej, łącznie z odcinkami pustymi.
- OSRM nie dostarcza wiarygodnego podziału dróg płatnych.
- Niderlandy pobierają opłatę kilometrową od 01.07.2026. Profil ma link do aktualnych taryf operatora.
- Wszystkie wartości kosztowe katalogu i współczynnik emisji 3,15 kg/l mają status parametrów scenariusza.

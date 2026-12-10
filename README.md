# OptiFleet RecSys

Edukacyjny system rekomendacyjny dla doboru transportu drogowego w Polsce i Europie. Aplikacja porównuje wykonalne kombinacje pojazdów, np. dwa pojazdy lekkie, solówkę i zestaw z naczepą, a następnie wskazuje wariant **Smart Match**, **Economy** i **Time-Critical**.

> Projekt jest narzędziem demonstracyjnym, a nie systemem dyspozytorskim ani poradą prawną. Trasa z OSRM ma profil samochodowy; przed zleceniem przewozu należy zweryfikować rzeczywiste ograniczenia drogi, dostępność floty, opłaty i przepisy lokalne.

## Co potrafi MVP

- Waliduje masę, palety/LDM, objętość, wysokość oraz limit DMC u odbiorcy.
- Dobiera kombinacje maksymalnie czterech pojazdów z katalogu.
- Symuluje czas jazdy jednego kierowcy zgodnie z uproszczonym modelem 4,5 h / 45 min / 9 h (opcjonalnie 10 h) i odpoczynkiem dziennym.
- Pokazuje mapę z przebiegiem OSRM, proponuje kraje trasy oraz automatycznie zaznacza przewóz międzynarodowy; użytkownik zawsze może poprawić wynik.
- Uwzględnia różne spalanie i stawki kierowców dla każdego typu pojazdu, koszt zmienny, koszt podstawienia, puste kilometry oraz edytowalne oszacowanie opłat drogowych.
- Pozwala rozbić opłaty drogowe na kraje trasy: osobne kilometry, walutę, kurs, stawkę dla 3,5–<12 t i ≥12 t oraz status weryfikacji stawki.
- Zawiera 11 przykładowych pojazdów, w tym bus kontenerowy i plandekę, solówki 7,5/12/18 t, naczepy standard/firanka/Mega oraz chłodnie 18 t i 13,6 m. Katalog jest edytowalny w interfejsie dla bieżącej sesji.
- Oblicza emisję CO2e na podstawie zużycia paliwa oraz szereguje warianty metodą TOPSIS.
- Zawiera moduł ML: `RandomForestClassifier` przewiduje ryzyko opóźnienia operacyjnego dla każdego wariantu. Model jest uczony na reprodukowalnych danych syntetycznych i wynik ryzyka jest dodatkowym kryterium rankingu TOPSIS.
- Zgłasza niezbędne i opcjonalne usługi dodatkowe.
- Pozwala ustawić maksymalny budżet oraz deadline jako liczbę godzin od wyjazdu albo konkretną datę i godzinę dostawy.

## Szybki start

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python -m streamlit run app.py
```

## Interfejs

- **Planowanie przewozu** zawiera dane ładunku i ograniczenia dostawy. Priorytety, katalog pojazdów i opłaty per kraj są rozwijane na żądanie.
- **Rekomendacje** pokazują karty z kosztem, czasem, emisją, ryzykiem ML i wynikiem TOPSIS, pełny ranking oraz wykres z wyborem jednej miary. Mapa trasy OSRM znajduje się w rozwijanej sekcji.
- **Model AI i założenia** zawiera metryki modelu, ważność cech, parametry floty i ograniczenia kalkulacji.
- Trasa i ekonomia są dostępne w panelu bocznym. Wyniki przeliczają się automatycznie po zmianie parametrów, także po przejściu między zakładkami.

## Dane i źródła

- `data/fleet_catalog.json` zawiera jawne, przykładowe parametry konkretnych typów zabudów. DMC nie jest ładownością — algorytm używa pola `payload_kg`.
- `data/european_countries.json` zawiera wszystkie państwa Europy widoczne w formularzu. `data/country_profiles.json` zawiera obecnie zweryfikowane profile przykładowe dla wybranych państw; dla pozostałych używany jest ostrożny profil domyślny, który wymaga potwierdzenia.
- W Polsce e-TOLL zależy od klasy drogi, DMC i klasy Euro, dlatego w MVP użytkownik może nadpisać oszacowanie opłaty. Aktualne stawki: [e-TOLL](https://etoll.gov.pl/system-e-toll/stawki-i-platnosci/).
- Zasady czasu jazdy pochodzą z [rozporządzenia (WE) 561/2006](https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX%3A02006R0561-20241231). Od 1 lipca 2026 r. pojazdy powyżej 2,5 t do 3,5 t w przewozie międzynarodowym/kabotażu także są objęte jego zakresem.
- Dla pojazdów powyżej 3,5 t przyjęto w profilu PL limit 80 km/h na A/S, zgodnie z [GDDKiA](https://www.gov.pl/web/gddkia/limity-predkosci-na-autostradach-i-drogach-ekspresowych2). Każdy kraj i konkretna droga mogą wymagać osobnej weryfikacji.
- Emisje są raportowane jako estymacja CO2e z paliwa. Docelową metodologią do dalszego rozwoju jest [ISO 14083:2023](https://www.iso.org/standard/78864.html).
- Opcjonalne wyznaczanie dystansu korzysta z publicznego OSRM i ośmiu próbek Nominatim, aby zaproponować kraje tranzytowe oraz ich przybliżone kilometry. Wynik zostaje znormalizowany do całkowitego dystansu OSRM. W razie błędu użytkownik podaje dystans ręcznie. OSRM nie zastępuje komercyjnego routingu HGV, a wykryte kraje i kilometry trzeba potwierdzić.
- `data/synthetic_deliveries.csv` to 2 500 syntetycznych rekordów do demonstracji klasyfikacji opóźnień. Zbiór można odtworzyć poleceniem `python -m scripts.generate_synthetic_deliveries`. Zasady generowania, cechy, metryki i ograniczenia opisuje [dokumentacja modelu](docs/ML_DELAY_MODEL.md).

### Opłaty per kraj

Po włączeniu sekcji **Opłaty drogowe per kraj** wspólna stawka PLN/km przestaje być używana dla pojazdów powyżej 3,5 t. Aplikacja sumuje dla każdego pojazdu:

`km w kraju × stawka w walucie lokalnej × kurs PLN`

Wybiera kolumnę 3,5–<12 t albo ≥12 t na podstawie DMC pojazdu. Klasa Euro, klasa CO₂ i liczba osi są prezentowane jako kontekst do odczytania właściwej stawki z oficjalnego kalkulatora — użytkownik wprowadza już odczytaną stawkę. To celowe: jedna trwała stawka zaszyta w kodzie byłaby nieprawdziwa po zmianie taryfy, sieci dróg lub klasyfikacji pojazdu.

## Ograniczenia modelu

1. LDM jest miarą powierzchniową. Aplikacja waliduje też maksymalny wymiar jednostki, ale nie wykonuje pełnego trójwymiarowego bin packingu ani rozkładu nacisków osi.
2. Model czasu zakłada rozpoczęcie pracy po kwalifikowanym odpoczynku i nie zna historii tygodnia kierowcy. Opcja 10 h ma charakter jednorazowej symulacji; prawo ogranicza jej użycie do dwóch razy w tygodniu.
3. Podwójna obsada jest przedstawiana jako usługa wymagająca weryfikacji dyspozytorskiej, nie jako "20 godzin ciągłej jazdy". Każdy kierowca ma własne limity.
4. Opłaty, strefy miejskie, zakazy weekendowe i wymagania wjazdowe trzeba w produkcji pobierać z wyspecjalizowanego dostawcy danych trasowych dla pojazdów ciężarowych.
5. Wynik modelu ryzyka opóźnienia pochodzi z danych syntetycznych; może być wykorzystany tylko jako demonstracja ML. Nie wolno używać go do wyceny SLA ani deklaracji terminowości bez treningu na danych rzeczywistych.

## Struktura

```text
data/       katalog floty i profile krajów
src/        logika ładunku, czasu, kosztów i rekomendacji
scripts/    odtwarzalne generowanie syntetycznego zbioru danych
tests/      testy jednostkowe najważniejszych reguł
app.py      interfejs Streamlit
PLAN.md     zaktualizowany plan projektu
```

## Testy

```powershell
pytest -q
```


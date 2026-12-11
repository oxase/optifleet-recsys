# OptiFleet RecSys

**[Otwórz aplikację OptiFleet RecSys w przeglądarce](https://optifleet-recsys-gt5weldpergu6p252tjzm5.streamlit.app/)**

Aplikacja jest publiczna i dostępna bez logowania.

Edukacyjny system rekomendacyjny dla doboru transportu drogowego w Polsce i Europie. Aplikacja porównuje wykonalne kombinacje pojazdów, np. dwa pojazdy lekkie, solówkę i zestaw z naczepą, a następnie wskazuje wariant **Smart Match**, **Economy** i **Time-Critical**.

> Projekt jest narzędziem demonstracyjnym, a nie systemem dyspozytorskim ani poradą prawną. Trasa z OSRM ma profil samochodowy; przed zleceniem przewozu należy zweryfikować rzeczywiste ograniczenia drogi, dostępność floty, opłaty i przepisy lokalne.

## Co potrafi MVP

- Waliduje masę, palety/LDM, objętość, wysokość oraz limit DMC u odbiorcy.
- Dobiera kombinacje maksymalnie czterech pojazdów z katalogu.
- Symuluje czas jazdy jednego kierowcy zgodnie z uproszczonym modelem 4,5 h / 45 min / 9 h (opcjonalnie 10 h) i odpoczynkiem dziennym.
- Pokazuje mapę z przebiegiem OSRM, proponuje kraje trasy oraz automatycznie zaznacza przewóz międzynarodowy; użytkownik zawsze może poprawić wynik.
- Uwzględnia różne spalanie i stawki kierowców dla każdego typu pojazdu, koszt zmienny, koszt podstawienia, puste kilometry oraz edytowalne oszacowanie opłat drogowych.
- Rozlicza opłaty osobno dla każdego typu pojazdu, kraju, klasy drogi PL oraz płatnych kilometrów z ładunkiem i na pusto.
- Zawiera 15 przykładowych pojazdów, w tym furgon do małych ładunków, bus kontenerowy i plandekę, solówki 7,5/12/18 t, naczepy standard/firanka/Mega oraz chłodnie 18 t i 13,6 m. Katalog jest edytowalny w interfejsie dla bieżącej sesji.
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

1. Najpierw widoczna jest **Trasa**. Formularz miast wyszukuje po Enterze lub przycisku. Mapa zajmuje prawą kolumnę obok danych trasy. Po potwierdzeniu pod tym układem pojawiają się **Ekonomia** i odcinki płatne, a widok płynnie przewija do początku tych sekcji. Kurs EUR/PLN jest wspólny dla całej wyceny.
2. **Planowanie przewozu** odsłania kolejno ładunek, ograniczenia odbiorcy oraz rozwinięte priorytety i pozostałe ustawienia. Przejścia łagodnie przewijają na górę strony, a pierwsze odsłonięcie priorytetów przewija do tej sekcji. Zmiana suwaków priorytetów zachowuje położenie widoku. Zmiana wcześniejszych danych wymaga ponownego potwierdzenia ich sekcji.
3. Przycisk **Oblicz rekomendacje** uruchamia dobór i ML. Dopiero wtedy dostępne są **Rekomendacje** oraz **Model AI i założenia**. Przyciski edycji przywracają poprzednie dane.

Wyniki są przechowywane w sesji. Miary wykresu przełączają się w przeglądarce przez menu Plotly, bez ponownego uruchamiania doboru i predykcji. Wykres pokazuje do 30 najlepszych wariantów dla każdej wybranej miary, a tabela cały ranking. Koszt, czas, emisja i ryzyko są sortowane rosnąco, a TOPSIS malejąco. Lista wyboru ma jawnie ustawione jasne tło i ciemny tekst, także w ciemnym motywie strony.

## Dane i źródła

- `data/fleet_catalog.json` zawiera jawne, przykładowe parametry konkretnych typów zabudów. DMC nie jest ładownością — algorytm używa pola `payload_kg`.
- `data/european_countries.json` zawiera wszystkie państwa Europy widoczne w formularzu. `data/country_profiles.json` zawiera obecnie zweryfikowane profile przykładowe dla wybranych państw; dla pozostałych używany jest ostrożny profil domyślny, który wymaga potwierdzenia.
- W Polsce e-TOLL zależy od klasy drogi, DMC i klasy Euro, dlatego w MVP użytkownik może nadpisać oszacowanie opłaty. Źródło taryfy PL: [e-TOLL](https://etoll.gov.pl/system-e-toll/stawki-i-platnosci/).
- Zasady czasu jazdy pochodzą z [rozporządzenia (WE) 561/2006](https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX%3A02006R0561-20241231). Od 1 lipca 2026 r. pojazdy powyżej 2,5 t do 3,5 t w przewozie międzynarodowym/kabotażu także są objęte jego zakresem.
- Dla pojazdów powyżej 3,5 t przyjęto w profilu PL limit 80 km/h na A/S, zgodnie z [GDDKiA](https://www.gov.pl/web/gddkia/limity-predkosci-na-autostradach-i-drogach-ekspresowych2). Każdy kraj i konkretna droga mogą wymagać osobnej weryfikacji.
- Emisje są raportowane jako estymacja CO2e z paliwa. Docelową metodologią do dalszego rozwoju jest [ISO 14083:2023](https://www.iso.org/standard/78864.html).
- Opcjonalne wyznaczanie dystansu korzysta z publicznego OSRM i ośmiu próbek Nominatim, aby zaproponować kraje tranzytowe oraz ich przybliżone kilometry. Wynik zostaje znormalizowany do całkowitego dystansu OSRM. W razie błędu użytkownik podaje dystans ręcznie. OSRM nie zastępuje komercyjnego routingu HGV, a wykryte kraje i kilometry trzeba potwierdzić.
- `data/synthetic_deliveries.csv` to 2 500 syntetycznych rekordów do demonstracji klasyfikacji opóźnień. Zbiór można odtworzyć poleceniem `python -m scripts.generate_synthetic_deliveries`. Zasady generowania, cechy, metryki i ograniczenia opisuje [dokumentacja modelu](docs/ML_DELAY_MODEL.md).

### Opłaty per kraj

Migawka w data/toll_rates.json zawiera opublikowane taryfy PL, DE i AT, źródła i daty. Dobór stawki uwzględnia odpowiednio DMC lub masę techniczną F.1, osie, Euro, CO₂ i klasę drogi. Dystans opłat obejmuje osobno płatne kilometry z ładunkiem i na pusto. Użytkownik potwierdza ich zakres.

Kwota na pojazd obejmuje taryfę standardową i dopłaty. Pełna kwota z kalkulatora zastępuje oba składniki. Dla krajów, klas lub dat bez wbudowanej taryfy można wpisać pełną kwotę i źródło. Puste kilometry oraz brak taryfy pozwalają kontynuować z kosztem częściowym, oznaczonym na kartach i w rankingu. Budżet jest wtedy sprawdzany względem znanych kosztów i nie potwierdza pełnej wykonalności finansowej. Użytkownik uwzględnia także winiety, koncesje oraz przejazdy specjalne dla busów. Kurs 4,25 PLN/EUR jest edytowalnym przykładem.

Podstawowe taryfy Austrii są netto. Dane wyceny należy utrzymywać na spójnej podstawie netto. Aplikacja nie rozlicza podatków ani zaokrągleń poszczególnych odcinków operatorów. [Przegląd parametrów i źródeł](docs/PARAMETER_AUDIT.md) opisuje zakres taryf i ograniczenia.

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

Przegląd usterek z 11.12.2026 oraz wyniki testów opisuje [BUGFIX_AUDIT.md](docs/BUGFIX_AUDIT.md). Routing obsługuje błędne odpowiedzi usług, zachowuje poprawną mapę przy awarii rozpoznawania krajów i korzysta z pamięci podręcznej.

Wyszukiwanie miast korzysta z Nominatim oraz zapasowego Open-Meteo Geocoding API. Przy awarii pierwszej usługi druga otrzymuje pełną nazwę miasta z kwalifikatorem kraju. Niedostępny Nominatim jest pomijany przez co najmniej minutę, z uwzględnieniem dłuższego liczbowego Retry-After. Brak rozpoznania krajów tranzytowych daje ostrzeżenie przy zachowanej mapie i dystansie. Dane lokalizacji Open-Meteo pochodzą z GeoNames. Darmowa usługa jest używana w ramach edukacyjnego, niekomercyjnego projektu. [Dokumentacja i warunki usługi](https://open-meteo.com/en/docs/geocoding-api).

```powershell
pytest -q
```




## Uzupełnianie danych i zakres wyniku

Tabela opłat pokazuje stawki za kilometr dla każdego typu pojazdu. Pełna kwota taryfy bazowej pozostaje pusta do uzupełnienia wymaganych danych. Status rozróżnia brak płatnego dystansu oraz brak taryfy dla daty i klasy. W obliczeniu częściowym zachowywane są opłaty za już znane odcinki. Puste pola kwot są liczbowe i pozostają puste w edytorze.

OSRM nie rozpoznaje wiarygodnie płatnych kilometrów, dlatego pola startują puste. Jawne zero oznacza potwierdzony brak płatnego dystansu. Brak danych nie jest uznawany za potwierdzoną zerową opłatę. W wynikach widoczna jest lista krajów wymagających uzupełnienia. Ręczna pełna kwota z kalkulatora domyka zakres opłat danego pojazdu.

Zwykły ładunek korzysta wyłącznie z pojazdów bez chłodni. Kontrola temperatury wybiera wyłącznie chłodnie. Katalog zawiera chłodnie 3,5/7,5/12/18 t z windą oraz zestaw chłodniczy 40 t. Parametry nowych pozycji są scenariuszami edukacyjnymi i wymagają danych pojazdu.

Sekcje odsłaniają się z krótką animacją zanikania przezroczystości i przesunięcia. Ustawienie systemowe ograniczenia animacji wyłącza efekt oraz płynne przewijanie. Jednorazowe polecenie przewinięcia ma stały kontener, dzięki czemu zwykłe edycje nie przesuwają kolejnych sekcji.



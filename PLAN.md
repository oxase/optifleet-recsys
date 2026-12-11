# Plan projektu — wersja skorygowana

## Cel

OptiFleet RecSys to system wspomagania decyzji dla przewozu drogowego w Polsce i Europie. Nie rekomenduje "pojazdu w próżni", lecz ranking dopuszczalnych konfiguracji floty dla konkretnego ładunku, trasy i ograniczeń odbiorcy.

## Mapowanie na temat systemów rekomendacyjnych

| Wymaganie | Implementacja |
| --- | --- |
| Personalizacja dostaw | Wagi koszt/czas/CO2 oraz ograniczenia odbiorcy: limit DMC, rampa, termin, dostępna wysokość. |
| Optymalizacja asortymentu | Katalog pojazdów jest katalogiem "produktów logistycznych"; generator porównuje ich mieszanki. |
| Rekomendacje produktów | Knowledge-based recommender: ograniczenia twarde + TOPSIS dla cech koszt, ETA, wykorzystanie, CO2e i ryzyko opóźnienia. |
| Element AI / ML | Random Forest klasyfikuje ryzyko opóźnienia operacyjnego na podstawie syntetycznych danych historycznych; wynik jest wyjaśnialny przez ważność cech. |
| Cross-/up-selling | Reguły wyjaśnialne: winda jako wymaganie operacyjne, Cargo/GPS jako usługi opcjonalne, podwójna obsada jako wariant wymagający walidacji grafiku. |
| Analiza końcowa | Tabela porównawcza i wykres kosztu, czasu, emisji oraz wykorzystania. |

## Zasady decyzyjne

1. Najpierw odrzuć kombinacje niespełniające masy, palet/LDM, objętości, wymiaru, limitu DMC i wymaganej windy.
2. Dla pozostałych oblicz koszt, ETA, emisję i wykorzystanie oraz przewidź ryzyko opóźnienia modelem Random Forest.
3. Znormalizuj kryteria; koszt, ETA, CO2e i ryzyko opóźnienia są kosztami, wykorzystanie jest korzyścią.
4. Zastosuj TOPSIS z wagami użytkownika.
5. Pokaż maksymalnie trzy różne warianty: najwyższy wynik, najniższy koszt innej konfiguracji i najkrótsza ETA spośród pozostałych. Przy mniejszej liczbie wariantów karty nie powtarzają konfiguracji.

## Korekty prawne i techniczne

- Nie ma "jednolitego tachografu dla całej floty". Pojazdy powyżej 3,5 t są objęte rozporządzeniem 561/2006; od 1.07.2026 rozszerza się ono na pojazdy powyżej 2,5 t w transporcie międzynarodowym lub kabotażu.
- W Polsce 4,5 t nie może być modelowane z prędkością 95–100 km/h na A/S. Dla pojazdów powyżej 3,5 t limit wynosi 80 km/h.
- 850 km dla pojazdu 4,5 t przy 80 km/h nie jest standardowo dostawą "tego samego dnia" jednym kierowcą. Przykład może dotyczyć pojazdu do 3,5 t lub powinien uwzględniać odpoczynek/wariant załogowy.
- Podwójna obsada nie daje 20 h ciągłej jazdy. Każdy kierowca ma własne limity jazdy i przerw; odpoczynek załogi podlega regule 30 h/9 h.
- LDM jest warunkiem koniecznym, lecz nie wystarczającym. Pełna wersja powinna dodać bin packing 3D, naciski osi, mocowanie ładunku i kompatybilność towarów.
- OSRM służy jedynie do pobrania dystansu samochodowego. Nie potwierdza dostępności trasy dla HGV.

## Roadmapa

1. **MVP (obecnie):** dane przykładowe, ręczny lub OSRM dystans z mapą, wykrywanie krajów tranzytowych do ręcznego potwierdzenia, ładunek paletowy, TOPSIS, reguły usług i puste kilometry.
2. **Wersja akademicka (obecnie):** syntetyczny zbiór 2 500 dostaw, Random Forest, podział trening/test, Accuracy, Precision, Recall, F1, ROC-AUC oraz analiza ważności cech.
3. **Wersja produkcyjna:** trening modelu na historycznych zleceniach, routing HGV, aktualne opłaty per odcinek, dane o zakazach/strefach, dostępność kierowców i pełny packing.


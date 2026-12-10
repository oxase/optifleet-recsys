# Przegląd parametrów — 10.12.2026

## Wynik weryfikacji

Projekt zawiera dane o różnym stopniu wiarygodności. Taryfy odcinków standardowych PL, DE i AT mają zapisane źródła i daty. Katalog floty opisuje scenariusze zabudów. Spalanie, koszt eksploatacji, koszt kierowcy, podstawienie i współczynnik emisji wymagają danych przewoźnika. Predykcja opóźnienia jest eksperymentem na danych syntetycznych.

## Ładunek i geometria

| Parametr | Ocena i sposób użycia |
| --- | --- |
| EPAL 1, 120 × 80 cm | Wymiary potwierdzone przez EPAL. Pusta paleta ma wysokość 144 mm, masę około 25 kg i obciążenie robocze 1500 kg. Masa w formularzu obejmuje opakowanie i palety. |
| 0,4 LDM na EPAL | Poprawny przelicznik powierzchni przy umownej szerokości 2,4 m. Wąskie busy wymagają dodatkowej kontroli rzeczywistego układu palet. |
| Wysokość palet | Wprowadzana przez użytkownika razem z paletą. Poprzednio zawsze wynosiła 1,2 m. |
| Jednostki niestandardowe | Jeden wspólny wymiar, liczba i piętrowalność. Model zakłada maksymalnie dwie warstwy przy wysokości stosu do 2,6 m i sprawdza jego wysokość w pojeździe. |
| Sumowanie zdolności pojazdów | Filtr agregatowy. Wykonalność należy potwierdzić planem załadunku, podziałem mas poszczególnych sztuk i naciskami osi. Model nie przydziela każdej sztuki do konkretnego auta. |
| Winda i rampa | Reguła upraszczająca. Odbiorca bez rampy wymaga windy w każdym aucie. W praktyce możliwy jest np. wózek widłowy. Udźwig windy i wejście przez drzwi wymagają osobnego sprawdzenia. |

[Specyfikacja EPAL](https://www.epal-pallets.org/eu-en/load-carriers/epal-euro-pallet/)

## Katalog floty

Wszystkie pozycje są jawnymi konfiguracjami edukacyjnymi. Wartość ładowności odnosi się do kompletnego auta z zabudową. Należy ją ustalić na podstawie dokumentów i ważenia po uwzględnieniu kierowcy, paliwa, windy oraz wyposażenia. Producent podwozia nie gwarantuje identycznej ładowności dowolnej zabudowy.

| Konfiguracja | DMC t | Ładowność kg | EPAL | Przestrzeń wewnętrzna m | Ocena |
| --- | --- | --- | --- | --- | --- |
| Furgon | 3,5 | 1000 | 4 | 3,70 × 1,75 × 1,90 | Nowa opcja małego zlecenia. Sprawdzić nadkola i drzwi. |
| Kontener z windą | 3,5 | 900 | 8 | 4,20 × 2,05 × 2,05 | Zmniejszono wcześniejsze 1400 kg, które mogło zawyżać możliwości auta po zabudowie. Nadal scenariusz. |
| Plandeka | 3,5 | 1200 | 10 | 4,90 × 2,10 × 2,20 | Możliwy scenariusz lekkiej zabudowy. Weryfikacja masy własnej jest konieczna. |
| Kontener z windą | 4,5 | 1800 | 10 | 4,90 × 2,45 × 2,35 | Pojazd powyżej 3,5 t podlega innym regułom kosztów i czasu. |
| Solówka z windą | 7,5 | 3200 | 14 | 6,10 × 2,45 × 2,45 | Ładowność zależy od wyposażenia. Wersja z ciężką windą może mieć mniej. |
| Solówka z windą | 12 | 6000 | 18 | 7,30 × 2,45 × 2,55 | Scenariusz. W PL dokładnie 12 t należy do wyższej taryfy. |
| Solówka z windą | 18 | 9000 | 18 | 7,30 × 2,45 × 2,55 | Scenariusz. W DE dokładnie 18 t jest w klasie 12–18 t. |
| Solówka chłodnia | 18 | 8500 | 18 | 7,30 × 2,45 × 2,45 | Izolacja i agregat ograniczają masę i przestrzeń. |
| Zestaw standard | 40 | 24000 | 33 | 13,60 × 2,45 × 2,65 | Typowy scenariusz, sprawdzić masę ciągnika i naczepy. |
| Zestaw firanka | 40 | 24000 | 33 | 13,60 × 2,45 × 2,70 | Zachowano konserwatywne 33 miejsca. Producent oferuje także 34 w 13,62 m. |
| Zestaw chłodnia | 40 | 22000 | 33 | 13,40 × 2,45 × 2,60 | Poprawiono LDM z 13,6 na 13,4. Producent potwierdza rodzinę 13,4 m i 33 EPAL, dokładne wymiary zależą od wersji. |
| Zestaw Mega | 40 | 24000 | 33 | 13,60 × 2,45 × 3,00 | Wiarygodny scenariusz gabarytowy, sprawdzić wysokość sprzęgu, drzwi i prześwit. |

Objętości przeliczono z wymiarów i zaokrąglono w dół do 0,1 m³. Wcześniej część objętości była wyższa od iloczynu wymiarów. Edytor sprawdza też relację DMC–ładowność, powierzchnię LDM i palet oraz poprawność osi i klas emisji.

Katalog nie stanowi specyfikacji tych modeli producenta. Dane producentów służą sprawdzeniu skali i rodzin zabudów. Dokładne parametry dla solówek i lekkich zabudów pozostają niepotwierdzone dla konkretnego pojazdu.

[Schmitz S.CS](https://www.cargobull.com/pl/einsatz/general-cargo/s-cs-universal)

[Schmitz S.KO COOL](https://www.cargobull.com/en/products/box-body/box-semi-trailer/s-ko-cool)

[Renault Trucks Master — katalog](https://www.renault-trucks.pl/sites/default/files/2025-01/Katalog%20Renault%20Trucks%20Master%20XD_1.pdf)

## Taryfy

Plik data/toll_rates.json zapisuje daty, waluty, stawki i źródła. Migawka została sprawdzona 10.12.2026. Aplikacja używa jej najpóźniej do 31.12.2026, potem pozostawia opłatę nieuzupełnioną do podania kwoty z aktualnego kalkulatora. Ten zakres oznacza granicę utrzymywanej migawki projektu.

| Państwo | Obsługiwany zakres | Istotne warunki |
| --- | --- | --- |
| PL | e-TOLL od 01.02.2026, A/S i G/GP, wszystkie grupy Euro w tabeli | DMC powyżej 3,5 i poniżej 12 t oraz co najmniej 12 t. Dla Euro 5/6 odpowiednio A/S 0,41 i 0,56 PLN/km, G/GP 0,34 i 0,42 PLN/km. |
| DE | Tabela Toll Collect od 01.07.2024, Euro 6, klasy CO₂ 1–4 | Masa techniczna F.1. Klasy >3,5–<7,5, 7,5–<12, 12–18 t, następnie >18 t z podziałem na osie. Dla Euro 6 i CO₂ 1 odpowiednio 0,151 / 0,177 / 0,238 / 0,303 / 0,324 / 0,348 EUR/km. |
| AT | GO-Maut 2026, Euro VI, klasy CO₂ 1–4, 2/3/4+ osi | Stawki netto. Dla CO₂ 1 odpowiednio 0,2774 / 0,3856 / 0,5724 EUR/km. Odcinki specjalne, A12 i nocny Brenner wymagają kalkulatora operatora. |
| Pozostałe kraje i klasy | Pełna kwota na pojazd z kalkulatora operatora | Opcjonalna kwota w PLN obejmuje odcinki puste, walutę oraz wymagane winiety i opłaty specjalne. Zapisywane jest źródło użytkownika. Przy braku kwoty wynik pozostaje częściowy. |

Nie wolno traktować wszystkich kilometrów OSRM jako płatnych. Użytkownik podaje kilometry płatne z ładunkiem i na pusto osobno dla kraju i klasy drogi PL. Podział nie może przekraczać dystansów całej trasy. Pola płatnych kilometrów startują puste. Jawne zero wymaga potwierdzenia. Kurs EUR jest jednym wspólnym parametrem, domyślne 4,25 jest przykładem. Wewnętrzny kurs PLN wynosi 1.

Opłata jest ustalana osobno dla każdego typu pojazdu i mnożona przez liczbę aut. Zapisana masa techniczna odpowiada DMC wyłącznie w przykładowym katalogu. Można ją zmienić. Katalog zakłada 2 osie solówek i 5 osi zestawów oraz klasę CO₂ 1. Klasę należy potwierdzić dokumentami. Brak podpiętej taryfy pozostawia kwotę nieuzupełnioną. Ręczna pełna kwota zastępuje taryfę bazową oraz dopłaty.

Busy mogą płacić za autostrady koncesyjne, winiety i przejazdy specjalne. Kwota bazowa zero w taryfie HGV oznacza wyłącznie brak tej konkretnej opłaty dystansowej. Dopłaty lub pełna wycena obejmują pozostałe opłaty. Nie są modelowane ulgi, zwolnienia, konfiguracje z przyczepą, odcinkowe zaokrąglenia operatorów ani zmiany prawa po dacie sprawdzenia.

Profil Niderlandów zaktualizowano. Obowiązuje system opłaty kilometrowej od 1.07.2026, a operator publikuje także zmiany taryf w obrębie 2026 roku. Aplikacja wymaga kwoty z jego kalkulatora.

[Polska — KAS](https://www.gov.pl/web/kas/zmiany-w-systemie-e-toll-od-1-lutego-2026-r)

[Niemcy — Toll Collect](https://www.toll-collect.de/en/toll_collect/bezahlen/maut_tarife/p1745_mauttarife_07_2024.html)

[Austria — ASFINAG](https://go-maut.at/go-maut-bezahlen/tarife-go-maut/)

[Niderlandy — operator](https://www.vrachtwagenheffing.nl/dit-gaat-u-betalen)

## Pozostałe parametry i ograniczenia

| Parametry | Ocena |
| --- | --- |
| Cena paliwa 6,30 PLN/l | Przykład użytkownika, brak automatycznego źródła cen. Stosować spójną podstawę netto w całej kalkulacji. |
| Spalanie 10,5–34 l/100 km | Scenariusze. Zależą od masy, prędkości, warunków i agregatu. Dla chłodni przyjęto uproszczone większe zużycie bez osobnej zależności od godzin pracy agregatu. |
| Kierowcy 35–55 PLN/h i mnożnik | Założenia kosztowe. Nie są stawkami rynkowymi ani wyliczeniem płacy. Obecny koszt dotyczy całego modelowanego czasu zaangażowania, łącznie z odpoczynkami. Nie interpretuje się go jako ewidencji płatnych godzin pracy. |
| Eksploatacja i podstawienie | Założenia firmy. Nie zawierają pełnej amortyzacji, finansowania, marży, podatków i wszystkich kosztów pośrednich. |
| CO₂e 3,15 kg/l | Przykładowy wspólny współczynnik szacunkowy. Nie potwierdzono go jako aktualnego współczynnika ISO 14083 lub DESNZ. Wynik wymaga określenia granic TTW/WTW, mieszanki paliwowej i użycia aktualnych współczynników. |
| Prędkości katalogu | Średnie scenariuszowe. PL ogranicza ciężkie do 80 km/h w uproszczeniu trasy A/S. Wartość dla lekkich jest konserwatywnym parametrem, nie wykazem wszystkich limitów. Brak limitów zagranicznych oznacza brak korekty średniej, nie brak ograniczeń prawnych. |
| Jazda 4,5 h, przerwa 45 min, dzień 9 h, odpoczynek 11 h | Potwierdzone reguły bazowe UE. Opcja 10 h dotyczy jednego dnia tej kalkulacji. Brakuje historii tygodnia, dobowego okna pracy, limitów tygodniowych i pełnego harmonogramu. |
| Trasa, kraje, ETA | OSRM ma profil samochodowy. Kraje są próbkowane, krótkie tranzyty mogą zostać pominięte. Nie obsługuje ograniczeń HGV, promów, zdarzeń i pełnej kontroli zakazów. |
| Temperatura | Flaga chłodni, bez zakresu °C, ATP, potwierdzonej dostępności ani wydajności agregatu. |
| TOPSIS i wagi | Poprawna jawna metoda wielokryterialna. Wagi są preferencją użytkownika, wynik zależy od zestawu dostępnych wariantów. Wynik 0–100 jest oceną względną. |
| ML i progi 30/60% | Dane syntetyczne. Progi i generator są założeniami demonstracji. Brak kalibracji biznesowej, historycznych danych firmy i zewnętrznej walidacji. |
| Cargo od 100 tys. PLN, GPS od 500 km, obsada | Reguły rekomendacji edukacyjnych. Nie stanowią obowiązków prawnych ani standardu ubezpieczeniowego. |
| Maksymalnie 4 pojazdy | Ograniczenie przestrzeni wyszukiwania. Nie odzwierciedla dostępności floty. |
| Budżet i termin | Filtry szacunkowego kosztu i czasu. Nie zawierają gwarancji oferty ani okien załadunku. |

[Komisja Europejska — czas jazdy](https://transport.ec.europa.eu/transport-modes/road/social-provisions/driving-time-and-rest-periods_en)

[GDDKiA — limity na A/S](https://www.gov.pl/web/gddkia/droga-to-nie-tor-wyscigowy-pas-awaryjny-to-nie-parking)

[DESNZ — aktualne współczynniki emisji](https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2026)

## Wydajność i przebieg pracy

Krok pierwszy obejmuje trasę, mapę, ekonomię i płatne odcinki. Potwierdzenie otwiera ładunek, ograniczenia i domyślnie rozwinięte priorytety. Dopiero przycisk obliczenia wykonuje dobór floty i ML. Trzeci krok udostępnia rekomendacje oraz model i założenia.

Kombinacje floty są enumerowane jeden raz. Budżet i termin filtrują gotową listę. Random Forest otrzymuje wszystkie wiersze w jednym wywołaniu zamiast osobnych wywołań dla każdej kombinacji. Wynik przechowywany jest w sesji. Pięć serii wykresu ładowanych jest od razu. Menu Plotly przełącza ich widoczność w przeglądarce bez żądania do Streamlit. Wykres pokazuje pierwszych 30 pozycji, a tabela pełny ranking.


## Aktualizacja przebiegu formularza i brakujących danych

Sekcje zachowują wcześniejsze miejsca, a potwierdzenia odsłaniają kolejne części formularza. Widok przechodzi na górę po zmianie kroku. Po potwierdzeniu ograniczeń odbiorcy przewija do priorytetów. Formularz wyszukiwania miast obsługuje Enter. Wymaga Streamlit co najmniej 1.52 ze względu na przewijanie przez st.html.

Brak pełnej kwoty dla kraju bez taryfy wcześniej blokował rekomendację mimo zaznaczenia potwierdzenia. Obecnie wynik zawiera znaną część kosztu oraz listę brakujących krajów. Tak samo działa brak płatnych kilometrów. Pole potwierdzenia oznacza zapoznanie się z zakresem. Pełna kwota z kalkulatora z podanym źródłem pozwala uzupełnić brakujące opłaty. Przy koszcie częściowym budżet filtruje dolną granicę znanego kosztu.

Dodano trzy konfiguracje chłodnicze z windą. Bus 3,5 t ma scenariuszową ładowność 650 kg, 4 EPAL i wnętrze 3,8 × 2,05 × 2 m. Solówka 7,5 t ma 2500 kg, 14 EPAL i wnętrze 6,1 × 2,45 × 2,25 m. Solówka 12 t ma 5500 kg, 18 EPAL i wnętrze 7,3 × 2,45 × 2,45 m. Ich parametry wymagają potwierdzenia dla konkretnej zabudowy. Łącznie katalog ma 15 pozycji i 5 typów chłodni, z czego 4 z windą. Zwykłe przewozy wykluczają wszystkie chłodnie.

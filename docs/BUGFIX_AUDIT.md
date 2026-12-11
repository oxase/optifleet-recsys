# Przegląd usterek — 11.12.2026

Przegląd obejmował wszystkie moduły aplikacji, dane wejściowe, formularze i istniejące testy. Poprawiono odtworzone usterki oraz dodano testy regresji. Testy nie stanowią dowodu braku wszystkich możliwych błędów. Routing, regulacje i parametry kosztowe nadal mają zakres prototypu opisany w PARAMETER_AUDIT.md.

## Routing i formularz

| Usterka | Poprawka i sprawdzenie |
| --- | --- |
| Odpowiedź HTML lub pusta odpowiedź była odczytywana bezpośrednio jako JSON. Pojawiał się komunikat Expecting value. | Wspólna obsługa statusu HTTP, błędów połączenia i dekodowania. Maksymalnie trzy próby dla błędów przejściowych, czytelny komunikat z nazwą usługi. |
| Dwie pierwsze geolokalizacje mogły nastąpić bez wymaganej przerwy. | Wszystkie zapytania Nominatim mają wspólny limit między wątkami. Pamięć podręczna ogranicza powtarzanie geokodowania. |
| Nieprawidłowa odpowiedź pomocniczego rozpoznawania państw odrzucała całą trasę. | Poprawna geometria i dystans pozostają dostępne. Kraje wymagają wtedy ręcznego uzupełnienia, a aplikacja pokazuje ostrzeżenie. Nie podaje fałszywego podziału kilometrów na kraje. |
| Brak kontroli schematu odpowiedzi mógł powodować KeyError lub błędną mapę. | Kontrola kodu OSRM, listy tras, dystansu i zakresów współrzędnych. Osobna obsługa NoRoute. |
| Nieudana ponowna próba mogła pozostawić poprzednią trasę w sesji. | Przed wyszukiwaniem poprzedni wynik jest usuwany. Test formularza potwierdza brak starej mapy po awarii nowej trasy. |
| Ponowne wyznaczenie tego samego przebiegu ponawiało wiele zapytań. | Poprawne wyniki są przechowywane przez maksymalnie godzinę w ograniczonej pamięci podręcznej. Nieudane wywołania nie są zapisywane jako wyniki. |
| Edycja dynamicznej tabeli odcinków mogła ponownie nakładać operacje dodania lub usunięcia na już zmienione dane. | Niezmienna baza edytora podczas wyświetlania. Oddzielny zapis wyniku przywraca dane po powrocie do kroku. Nowy klucz edytora obsługuje migrację istniejących sesji. |

Odpowiedzi HTTP 403 i 404 nie są automatycznie ponawiane. Dla 429 respektowany jest Retry-After. Długi wymagany czas oczekiwania kończy wywołanie czytelnym komunikatem. Cache oraz odstępy dotyczą publicznego serwera Nominatim i jednego procesu aplikacji. Wdrożenie wieloprocesowe wymaga współdzielonego limitera lub własnego dostawcy.

[Zasady używania Nominatim](https://operations.osmfoundation.org/policies/nominatim/)

[Odpowiedzi API OSRM](https://project-osrm.org/docs/v26.6.1/http.html)

## Ładunek, ranking i koszty

| Usterka | Poprawka |
| --- | --- |
| Dla ładunku mieszanego sprawdzano wyłącznie wymiary jednostki niestandardowej. | Oddzielna kontrola wymiarów EPAL i jednostki niestandardowej. |
| Dopuszczenie piętrowania mogło wymuszać stos i odrzucać prawidłowy pojazd z niższą zabudową. | Przy zbyt małej wysokości model sprawdza wariant bez piętrowania i odpowiednio większe zapotrzebowanie LDM. |
| Model mógł rozdzielać jedną niepodzielną jednostkę między kilka aut. | Liczba pojazdów jest ograniczana liczbą zadeklarowanych palet i jednostek. Dla pojedynczej jednostki pojemność jednego pojazdu musi wystarczyć. |
| Pojedynczy wariant lub jednakowe warianty otrzymywały TOPSIS równy zero. | Przy braku różnic w aktywnych kryteriach wynik wynosi 100. Pozostaje oceną względną. |
| Przy jednej lub dwóch konfiguracjach karty powielały te same wyniki. | Pokazywanych jest maksymalnie do trzech różnych wariantów. Układ dopasowuje liczbę kolumn. |
| Ujemne kilometry w jednym segmencie mogły być kompensowane dodatnimi w drugim. | Walidacja każdego odcinka i kursu przed sumowaniem. |
| Zerowa prędkość, nieskończony dystans i pusta konfiguracja mogły powodować wyjątek lub zapętlenie. | Walidacja skończonych, nieujemnych wartości i liczników przed obliczeniami. |
| Edytor mógł zapisać pustą nazwę pojazdu. | Nazwy i identyfikatory podlegają kontroli. |
| Nieznana klasa drogi PL wywoływała wyjątek w tabeli taryf. | Brak odpowiedniej taryfy jest zwracany jako brak danych. |

Dobór nadal bazuje na agregatach masy, palet, LDM i objętości. Nie rozwiązuje pełnego przydziału każdej sztuki, nacisków osi ani pakowania 3D. Dla ładunku podanego samą masą bez liczby jednostek możliwe jest porównanie ładowności, bez udawania znanych wymiarów.

## Dane ML

Generator uwzględnia odpoczynki busów powyżej 2,5 t w zadeklarowanym przewozie międzynarodowym oraz kilka odpoczynków na długiej trasie. Zbiór 2500 rekordów odtworzono z tym samym ziarnem 42. Wyniki modelu mogą się różnić od wcześniejszej wersji. Test porównuje zapisany CSV z generatorem.

Walidowane są obecność kolumn, skończone cechy i obie klasy etykiety, z wystarczającą liczbą rekordów do podziału. Cache modelu uwzględnia modyfikację pliku danych. Nieprawidłowy plik daje komunikat w interfejsie.

## Sprawdzenie

- 71 testów zakończonych powodzeniem, obejmujących obliczenia, taryfy, ML, routing i formularz.
- Rzeczywiste wywołanie Warszawa, Polska → Berlin, Niemcy zwróciło 572,975 km, kody PL i DE oraz brak ostrzeżeń rozpoznawania krajów.
- Testy usług zewnętrznych odtwarzają HTML zamiast JSON, kolejne błędne odpowiedzi, odmowę HTTP, Retry-After, niepoprawne współrzędne, brak trasy i niedostępne rozpoznawanie krajów.

Dostępność publicznych serwerów może zmieniać się po teście. Aplikacja zachowuje tryb ręcznego dystansu. Kontrola wdrożonej strony w przeglądarce nie była częścią tego sprawdzenia.

## Niezależne wyszukiwanie zapasowe

Po zgłoszeniu dalszych przerw Nominatim dodano Open-Meteo Geocoding API, z danymi GeoNames. Po nieudanej próbie wyszukiwania Nominatim aplikacja korzysta z niezależnej usługi. Pierwsza awaria powoduje krótką przerwę w odpytywaniu Nominatim, także dla celu i rozpoznawania krajów. Kod respektuje dłuższy liczbowy Retry-After. Pamięć podręczna zachowuje poprawnie rozpoznane miejsca.

Zapasowa wyszukiwarka otrzymuje pełny tekst pola, np. Berlin, Niemcy. Weryfikowane są lista wyników, kolejność długości i szerokości geograficznej oraz zakresy współrzędnych. Nominatim pozostaje przydatny także dla szczegółowych adresów, a usługa zapasowa służy nazwom miejscowości i kodom pocztowym.

Sprawdzenie przy wymuszonej niedostępności Nominatim i rzeczywistych wywołaniach Open-Meteo oraz OSRM zwróciło 570,8414 km dla Warszawa, Polska → Berlin, Niemcy oraz kody PL i DE. Różnica względem wcześniejszej trasy wynika z innych punktów przypisanych do miast przez geokodery. Brak próbkowania krajów został jawnie oznaczony ostrzeżeniem. Zestaw testów po tej zmianie obejmuje 80 przypadków zakończonych powodzeniem.

[Open-Meteo — schemat API, kwalifikatory krajów i przypisanie GeoNames](https://open-meteo.com/en/docs/geocoding-api)

[Open-Meteo — warunki używania](https://open-meteo.com/en/terms)

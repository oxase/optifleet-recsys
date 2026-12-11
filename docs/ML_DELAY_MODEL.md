# Model ML: ryzyko opóźnienia dostawy

## Cel

Moduł przewiduje prawdopodobieństwo **opóźnienia operacyjnego** dla każdego wykonalnego wariantu floty. „Opóźnienie” oznacza przekroczenie planowanego ETA z powodu zdarzeń operacyjnych, a nie automatyczne naruszenie deadline wpisanego przez użytkownika.

## Dane

`data/synthetic_deliveries.csv` zawiera 2 500 deterministycznie wygenerowanych rekordów. Generator jest dostępny w `scripts/generate_synthetic_deliveries.py`, a ziarno losowe wynosi 42, więc zbiór można odtworzyć.

Każdy rekord opisuje: dystans, DMC pojazdu, liczbę krajów, transport międzynarodowy, obowiązkowy odpoczynek, czas operacji, puste kilometry, chłodnię, miesiąc i binarną etykietę `delayed`.

Etykieta powstała z jawnego modelu probabilistycznego: dłuższa trasa, większa liczba krajów, odpoczynek, chłodnia, puste kilometry i miesiące zimowe zwiększają ryzyko. Dodano losowy składnik, aby klasyfikator nie mógł odtworzyć jednej prostej reguły.

## Model i walidacja

Zastosowano `RandomForestClassifier` z 240 drzewami. Dane są dzielone na zbiór treningowy i testowy 75/25 ze stratyfikacją klas. Aplikacja podaje Accuracy, Precision, Recall, F1 i ROC-AUC obliczone wyłącznie na zbiorze testowym.

Ważność cech jest pokazywana w interfejsie, dlatego rekomendacja pozostaje częściowo wyjaśnialna.

## Ograniczenia

To demonstracja ML na danych syntetycznych, nie model produkcyjny. Wyniki walidacji potwierdzają tylko zdolność uczenia wzorca zaszytego w generatorze. Przed użyciem biznesowym model trzeba wytrenować na historycznych zleceniach z rzeczywistą definicją opóźnienia, datą odbioru, ruchem drogowym, pogodą, granicami i dostępnością kierowców.

# Obliczanie wsadowe — aktualizacja 10.12.2026

Interfejs przekazuje cechy wszystkich konfiguracji do jednego wywołania predict_proba. Test porównuje wynik z dotychczasową predykcją pojedynczej konfiguracji. Cechy i sposób treningu pozostają zgodne z opisem poniżej. Miesiąc pochodzi z daty przejazdu wskazanej w kroku pierwszym. Obliczenie odbywa się po potwierdzeniu zlecenia, a wynik jest przechowywany w sesji.

## Korekta generatora — 11.12.2026

Odpoczynek jest obliczany dla pojazdów powyżej 3,5 t oraz busów powyżej 2,5 t w zadeklarowanym transporcie międzynarodowym. Każde przekroczenie kolejnego dziewięciogodzinnego dnia jazdy dodaje odpoczynek, zamiast ograniczać cechę do maksymalnie 11 godzin. Zbiór 2500 rekordów odtworzono z tym samym ziarnem 42. Etykiety i metryki mogą zmienić się względem poprzedniej wersji.

Model jest przeuczany po zmianie pliku CSV. Dane z brakującymi lub nieskończonymi cechami oraz bez obu klas etykiety są odrzucane z czytelnym komunikatem.



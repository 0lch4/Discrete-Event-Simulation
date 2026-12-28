# language: pl
Właściwość: Łączność łazika marsjańskiego z Ziemią
  Jako kierownik misji
  chcę otrzymywać dane z łazika przez orbiter
  aby prowadzić badania i szybko reagować na awarie.

  @KA1
  Scenariusz: TA-01 Komplet danych w typowej dobie
    Zakładając misję w wariancie "nominalny"
    Gdy misja dobiegnie końca
    Wtedy Ziemia ma 100% danych każdej klasy
    Oraz żadna paczka nie została utracona

  @KA2
  Szablon scenariusza: TA-02 Alarmy docierają na czas
    Zakładając misję w wariancie "<wariant>"
    Gdy misja zostanie powtórzona 5 razy
    Wtedy 95% alarmów dociera w czasie do 150 minut
    Oraz mediana czasu dostarczenia alarmu jest krótsza niż danych naukowych

    Przykłady:
      | wariant     |
      | nominalny   |
      | szum        |
      | daleki-mars |

  @KA3
  Scenariusz: TA-03 Każda paczka trafia do odbiorcy dokładnie raz
    Zakładając misję w wariancie "szum"
    Gdy misja dobiegnie końca
    Wtedy sieć odrzuciła co najmniej 1 duplikat
    Oraz odbiorca nie dostał żadnej paczki dwukrotnie

  @KA4
  Szablon scenariusza: TA-04 Zakłócenia nie powodują utraty danych
    Zakładając misję w wariancie "nominalny"
    Oraz utratę <straty>% ramek na każdym łączu
    Gdy misja dobiegnie końca
    Wtedy Ziemia ma 100% danych każdej klasy

    Przykłady:
      | straty |
      | 0      |
      | 10     |
      | 25     |

  @KA5
  Scenariusz: TA-05 Powrót do pracy po rozbłysku słonecznym
    Zakładając misję w wariancie "rozblysk"
    Gdy misja dobiegnie końca
    Wtedy w czasie rozbłysku Ziemia nie odebrała żadnej paczki
    Oraz zaległe dane dotarły w ciągu 4 godzin od końca rozbłysku
    Oraz Ziemia ma 100% danych każdej klasy

  @KA6
  Scenariusz: TA-06 Przy braku pamięci przepadają tylko dane naukowe
    Zakładając misję w wariancie "mala-pamiec"
    Gdy misja dobiegnie końca
    Wtedy Ziemia ma 100% danych klasy "alarmy"
    Oraz Ziemia ma 100% danych klasy "telemetria"
    Oraz część danych klasy "nauka" została utracona
    Oraz los każdej paczki jest znany

  @KA7
  Scenariusz: TA-07 Łącze jest dobrze wykorzystane mimo opóźnienia
    Zakładając misję w wariancie "nominalny"
    Gdy misja dobiegnie końca
    Wtedy dostarcza co najmniej 10 razy więcej bajtów niż wariant "stop-and-wait"

  @KA8
  Szablon scenariusza: TA-08 Nadawanie tylko w oknach łączności
    Zakładając misję w wariancie "<wariant>"
    Gdy misja dobiegnie końca
    Wtedy każda transmisja łazika i orbitera mieści się w oknie łączności

    Przykłady:
      | wariant   |
      | nominalny |
      | rozblysk  |

  @KA9
  Scenariusz: TA-09 Wynik da się odtworzyć
    Zakładając misję w wariancie "szum"
    Gdy misja dobiegnie końca
    Wtedy powtórzenie z tym samym ziarnem daje identyczny wynik
    Oraz powtórzenie z innym numerem przebiegu daje inny wynik

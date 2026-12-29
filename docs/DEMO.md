# Plan demonstracji (około 10 minut)

Przed spotkaniem: aktywuj środowisko, uruchom raz `pytest`, powiększ czcionkę terminala.

| Czas | Co pokazać | Polecenie lub plik | Co powiedzieć |
|---|---|---|---|
| 1 min | Pomysł | rysunek 4 w raporcie | Łazik nie widzi Ziemi, a potwierdzenie wraca po 25 minutach |
| 2 min | Silnik | `src/des/simulator.py`, metoda `_process_one_event` | Zegar skacze do następnego zdarzenia. Równe czasy rozstrzyga numer zdarzenia |
| 1 min | Zgodność z teorią | `python examples/mm1.py` | Wynik kolejki M/M/1 zgadza się ze wzorem |
| 2 min | Scenariusz | `marslink`, potem `marslink --preset solar-flare` | Pamięć orbitera rośnie podczas rozbłysku, potem zaległości znikają |
| 1 min | Awaria pamięci | `marslink --preset small-memory` | Przepadają tylko dane naukowe |
| 1 min | Piramida | `python tools/run_tests.py` | Trzy poziomy, 100% pokrycia silnika |
| 2 min | Celowy błąd | patrz niżej | Test wykrywa błąd na każdym poziomie, na którym ma znaczenie |

## Celowy błąd

W `src/marslink/buffer.py`, w metodzie `peek`, zamień `for priority in Priority:` na
`for priority in reversed(Priority):`. Alarmy trafią wtedy na koniec kolejki.

```powershell
pytest -q tests/unit/marslink tests/acceptance -m "unit or KA2"
```

Po pokazie cofnij zmianę: `git checkout src/marslink/buffer.py` (plik musi być wcześniej zatwierdzony w Git).

## Możliwe pytania

- **Dlaczego czas jest liczbą całkowitą?** Suma tysiąca odcinków po 0,1 ms daje dokładnie 100 ms. Na liczbach `float` tak nie jest.
- **Czym `cancel` różni się od `remove`?** `cancel` tylko oznacza zdarzenie, w czasie stałym. `remove` od razu usuwa je z kolejki, ale musi je znaleźć.
- **Po co testy mutacyjne przy 100% pokrycia?** Pokrycie nie mówi, czy test zauważyłby błąd. Mutacje znalazły dwie luki.
- **Dlaczego testy integracyjne nie mają 100%?** Sprawdzają połączenia między modułami. Walidację argumentów taniej sprawdzić jednostkowo.
- **Co jest uproszczone?** Orbiter przelatuje nad łazikiem w każdym okrążeniu, a okna mają stałą długość.
- **Skąd limit 150 minut?** 106 minut czekania na przelot, 22 minuty lotu sygnału i 22 minuty zapasu.

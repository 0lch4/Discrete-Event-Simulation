# Miniaturowy silnik DES i scenariusz MarsLink

Projekt 2 z kursu „Testowanie i jakość oprogramowania”: port rdzenia symulatora ns-3 do Pythona, symulacja łączności łazika marsjańskiego z Ziemią i trzypoziomowa piramida testów.

## Szybki start

Wymagany Python 3.11 lub nowszy. Polecenia dla Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[test]"

marslink --wariant rozblysk    # scenariusz
python examples/mm1.py         # przykład użycia silnika
pytest                         # wszystkie testy
```

Kody symulatora i testów z archiwów `D2.2` i `D2.3` rozpakuj do tego samego katalogu.

## Struktura

| Katalog | Zawartość |
|---|---|
| `src/des` | silnik symulacji |
| `src/marslink` | scenariusz teleinformatyczny |
| `examples` | kolejka M/M/1 porównana z teorią |
| `tests/unit`, `tests/integration`, `tests/acceptance` | trzy poziomy piramidy testów |
| `tools` | pomiary, budowanie raportu, pakowanie |
| `report` | szablon raportu i dane na stronę tytułową |
| `docs/DEMO.md` | plan prezentacji na żywo |
| `deliverables` | gotowy raport PDF i archiwa |

## Odtworzenie raportu

Potrzebna jest przeglądarka Chrome lub Edge. Dane autorów wpisz w `report/metryczka.json`.

```powershell
pip install -e ".[test,report]"
python tools/run_tests.py
python tools/mutation.py
python tools/benchmark.py
python tools/build_report.py
python tools/package.py
```

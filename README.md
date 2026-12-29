# Mini DES engine and the MarsLink scenario

Project 2 of the course *Software testing and quality* (PWr): a port of the ns-3 simulator core to
Python, a simulation of a Mars rover talking to Earth through an orbiter, and a three-level test
pyramid. The report (`report/`) and the demo plan (`docs/DEMO.md`) are written in Polish for the
course; code and tooling are in English.

## Team
| Name | Student ID |
|---|---|
| Bartosz Olszewski | 294756 |
| Konrad Mauersberg | 263734 |
| Adam Ślusarski | 273144 |
| Maciej Ostojewski | 273190 |
| Aleksandra Czaińska | 273155 |

Group 2, instructor: dr inż. Michał Kucharzak.

## Quick start
Python 3.11 or newer. Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[test]"

marslink --wariant rozblysk    # the scenario (solar flare variant)
python examples/mm1.py         # engine example: M/M/1 queue vs. theory
pytest                         # all tests
```

## Layout
| Directory | Contents |
|---|---|
| `src/des` | simulation engine |
| `src/marslink` | telecommunication scenario |
| `examples` | M/M/1 queue compared with queueing theory |
| `tests/unit`, `tests/integration`, `tests/acceptance` | the three levels of the test pyramid |
| `tools` | test runs, mutation testing, benchmark, report build, packaging |
| `report` | report template and title page data (`metryczka.json`) |
| `docs/DEMO.md` | live demo plan |

## Deliverables
The **Deliverables** GitHub Actions workflow runs the tests, mutation testing and the benchmark,
builds the report and packs the sources. Download the artifacts from the latest run on `main`
(Actions → Deliverables):

| Artifact | Contents |
|---|---|
| `D2.1-raport` | report PDF |
| `D2.2-symulator` | simulator source code (`src`, `examples`) |
| `D2.3-testy` | test source code (`tests`, `tools`, `report`) |

Unpack D2.2 and D2.3 into the same directory to run the tests.

The **Tests** workflow (every push and pull request) uploads `test-reports`: unpack it and open
`index.html` – a summary of the three pyramid levels with links to the pytest-html reports
(`unit.html`, `integration.html`, `acceptance.html`) and HTML coverage reports (`htmlcov-*/`).
The same files are written locally to `reports/` by `python tools/run_tests.py`.

## Building the deliverables locally
Requires Chrome or Edge (headless printing to PDF); `CHROME` may point to the browser executable.
Title page data lives in `report/metryczka.json`.

```powershell
pip install -e ".[test,report]"
python tools/run_tests.py
python tools/mutation.py
python tools/benchmark.py
python tools/build_report.py   # -> deliverables/D2.1_raport.pdf
python tools/package.py        # -> deliverables/D2.2_symulator.zip, D2.3_testy.zip
```
`deliverables/` and `reports/` are git-ignored.

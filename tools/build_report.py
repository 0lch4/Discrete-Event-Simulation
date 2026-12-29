"""Buduje raport PDF z szablonu ``report/raport.html`` i wyników w ``reports/``.

Wymaga wcześniejszego uruchomienia run_tests.py, mutation.py i benchmark.py
oraz przeglądarki Chrome lub Edge, która zamienia HTML na PDF.
"""

from __future__ import annotations

import html
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402
import pymupdf  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from des import Simulator, Timer, seconds  # noqa: E402
from marslink import Mission  # noqa: E402
from marslink.bundle import Priority  # noqa: E402
from marslink.mission import MB  # noqa: E402
from marslink.presets import PRESETS  # noqa: E402

REPORTS = ROOT / "reports"
OUTPUT = ROOT / "deliverables/D2.1_raport.pdf"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update(
    {
        "font.family": "Segoe UI",
        "font.size": 9,
        "svg.fonttype": "path",
        "axes.edgecolor": "#bbbbbb",
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "legend.frameon": False,
    }
)


def number(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def load(name: str):
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


def cases(level: str) -> list[ElementTree.Element]:
    root = ElementTree.parse(REPORTS / f"{level}.xml").getroot()
    result = list(root.iter("testcase"))
    if any(case.find(tag) is not None for case in result for tag in ("failure", "error")):
        sys.exit(f"Poziom {level} zawiera niezaliczone testy, raport nie powstanie.")
    return result


def suite_time(level: str) -> float:
    return float(next(ElementTree.parse(REPORTS / f"{level}.xml").iter("testsuite")).get("time"))


def table(caption: str, header: list[str], rows: list[list[str]], numeric_from: int = 1) -> str:
    def row(tag: str, values: list[str]) -> str:
        cells = ""
        for index, value in enumerate(values):
            css = ' class="n"' if index >= numeric_from else ""
            cells += f"<{tag}{css}>{value}</{tag}>"
        return f"<tr>{cells}</tr>"

    body = "".join(row("td", r) for r in rows)
    return f"<table><caption>{caption}</caption>{row('th', header)}{body}</table>"


def svg(figure) -> str:
    buffer = io.StringIO()
    figure.savefig(buffer, format="svg", bbox_inches="tight")
    plt.close(figure)
    text = buffer.getvalue()
    # Identyfikatory muszą być unikalne, bo wszystkie wykresy trafiają do jednego dokumentu.
    prefix = f"f{figure.number}_"
    text = re.sub(r'(id="|href="#|url\(#)', lambda m: m[1] + prefix, text)
    return text[text.index("<svg") :]


# --- schematy ---------------------------------------------------------------


def box(x, y, w, h, title, subtitle="", fill="#fff"):
    middle = y + h / 2 + (4 if not subtitle else -3)
    text = (
        f'<text x="{x + w / 2}" y="{middle}" text-anchor="middle" font-weight="600">{title}</text>'
    )
    if subtitle:
        text += (
            f'<text x="{x + w / 2}" y="{middle + 15}" text-anchor="middle" '
            f'font-size="10.5" fill="{MUTED}">{subtitle}</text>'
        )
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}" stroke="#888"/>{text}'
    )


def arrow(points, dashed=False):
    path = " ".join(f"{x},{y}" for x, y in points)
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    return (
        f'<polyline points="{path}" fill="none" stroke="#555" stroke-width="1.3"{dash} '
        'marker-end="url(#arrow)"/>'
    )


def drawing(width, height, *parts):
    marker = (
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        'markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#555"/></marker></defs>'
    )
    return (
        f'<svg viewBox="0 0 {width} {height}" font-family="Segoe UI" font-size="12.5" '
        f'fill="{INK}">{marker}{"".join(parts)}</svg>'
    )


def pyramid(counts, times):
    parts = []
    names = [
        ("acceptance", "Akceptacyjne", "Czy klient dostaje to, czego potrzebuje?"),
        ("integration", "Integracyjne", "Czy moduły współpracują?"),
        ("unit", "Jednostkowe", "Czy każda klasa działa poprawnie?"),
    ]
    for i, (level, name, question) in enumerate(names):
        top, y = 45 * i, 4 + 50 * i
        parts.append(
            f'<polygon points="{150 - top},{y} {190 + top},{y} {190 + top + 40},{y + 44} '
            f'{150 - top - 40},{y + 44}" fill="#dbe9fb" stroke="{BLUE}"/>'
            f'<text x="170" y="{y + 28}" text-anchor="middle" font-size="16" '
            f'font-weight="600">{counts[level]}</text>'
            f'<text x="330" y="{y + 19}" font-weight="600">{name}</text>'
            f'<text x="330" y="{y + 36}" font-size="11" fill="{MUTED}">{question}</text>'
            f'<text x="640" y="{y + 28}" text-anchor="end">{number(times[level], 1)} s</text>'
        )
    return drawing(660, 156, *parts)


def class_diagram():
    return drawing(
        660,
        262,
        box(20, 10, 130, 44, "Timer", "licznik czasu"),
        box(20, 100, 130, 44, "SimObject", "agregacja, cykl życia"),
        box(265, 55, 130, 50, "Simulator", "zegar, pętla zdarzeń", "#dbe9fb"),
        box(510, 10, 130, 44, "Scheduler", "interfejs kolejki"),
        box(510, 110, 130, 44, "EventId", "klucz (czas, numer)"),
        box(420, 203, 100, 44, "EventImpl", "akcja"),
        box(265, 203, 130, 44, "Time", "nanosekundy"),
        box(5, 203, 125, 44, "RngSeedManager", "strumienie"),
        box(140, 203, 115, 44, "Traced*", "obserwatorzy"),
        arrow([(150, 32), (265, 70)]),
        arrow([(150, 122), (265, 92)]),
        arrow([(395, 70), (510, 32)]),
        arrow([(395, 92), (510, 132)]),
        arrow([(575, 54), (575, 110)]),
        arrow([(550, 154), (485, 203)]),
        arrow([(330, 105), (330, 203)]),
    )


def network():
    def label(x, y, *lines):
        return "".join(
            f'<text x="{x}" y="{y + 14 * i}" text-anchor="middle" font-size="10.5" '
            f'fill="{MUTED}">{line}</text>'
            for i, line in enumerate(lines)
        )

    return drawing(
        660,
        128,
        box(5, 38, 110, 56, "Łazik", "pamięć 500 MB"),
        box(265, 38, 110, 56, "Orbiter", "pamięć 1000 MB"),
        box(545, 38, 110, 56, "Ziemia", "odbiorca danych"),
        arrow([(115, 56), (265, 56)]),
        arrow([(265, 78), (115, 78)], True),
        arrow([(375, 56), (545, 56)]),
        arrow([(545, 78), (375, 78)], True),
        label(190, 14, "UHF: 2 Mb/s, 3 ms", "okno 12 min co 118 min", "dane"),
        label(460, 14, "pasmo X: 2 Mb/s, 12,5 min", "okno 78 min co 118 min", "dane"),
        label(190, 94, "potwierdzenia"),
        label(460, 94, "potwierdzenia"),
    )


# --- wykresy ----------------------------------------------------------------


def performance_chart(data):
    figure, axes = plt.subplots(figsize=(6.6, 2.5))
    for (name, row), color in zip(data.items(), (BLUE, ORANGE), strict=True):
        x, y = [int(k) for k in row], [v / 1000 for v in row.values()]
        axes.plot(x, y, color=color, lw=2, marker="o", ms=6)
        axes.annotate(
            f"{name}\n{number(y[-1])} tys./s",
            (x[-1], y[-1]),
            xytext=(9, 0),
            textcoords="offset points",
            va="center",
            color=INK,
        )
    axes.set_xscale("log")
    axes.set_xticks([100, 1000, 10_000, 100_000], ["100", "1 tys.", "10 tys.", "100 tys."])
    axes.minorticks_off()
    axes.set_ylim(0)
    axes.set_xlabel("zdarzenia oczekujące w kolejce")
    axes.set_ylabel("tys. zdarzeń na sekundę")
    return svg(figure)


def memory_chart(reports):
    figure, rows = plt.subplots(2, 1, figsize=(6.6, 3.3), sharex=True, sharey=True)
    for axes, (key, title) in zip(
        rows, (("nominalny", "Wariant nominalny"), ("rozblysk", "Rozbłysk")), strict=True
    ):
        samples = reports[key].occupancy["orbiter"]
        x = [at.to("h") for at, _ in samples]
        y = [used / MB for _, used in samples]
        axes.fill_between(x, y, step="post", color=BLUE, alpha=0.15, lw=0)
        axes.step(x, y, where="post", color=BLUE, lw=1.5)
        axes.set_title(title, loc="left", fontsize=9, color=INK)
        axes.set_ylabel("MB")
        if key == "rozblysk":
            axes.axvspan(6, 9, color="#999999", alpha=0.25, lw=0)
    axes.set_xlim(0, 30)
    axes.set_ylim(0)
    axes.set_xticks(range(0, 31, 3))
    axes.set_xlabel("godzina misji")
    figure.tight_layout()
    return svg(figure)


def alarm_chart(latencies):
    figure, axes = plt.subplots(figsize=(6.6, 2.7))
    for (name, values), color in zip(latencies.items(), (BLUE, ORANGE, AQUA), strict=True):
        share = [100 * (i + 1) / len(values) for i in range(len(values))]
        axes.step(values, share, where="post", color=color, lw=2, label=name)
    axes.axvline(150, color=INK, lw=1, ls="--")
    axes.annotate("limit 150 min", (150, 8), xytext=(4, 0), textcoords="offset points", color=INK)
    axes.set_xlim(0)
    axes.set_ylim(0, 102)
    axes.set_xlabel("czas od powstania alarmu do odbioru na Ziemi [min]")
    axes.set_ylabel("% dostarczonych alarmów")
    axes.legend(loc="upper left")
    return svg(figure)


# --- treść ------------------------------------------------------------------


def unit_rows(unit_cases, coverage, mutants):
    rows = []
    for path, data in coverage["files"].items():
        module = Path(path.replace("\\", "/")).stem
        if module == "__init__":
            continue
        count = sum(case.get("classname").endswith(f"des.test_{module}") for case in unit_cases)
        own = [m for m in mutants if m["file"] == f"{module}.py"]
        summary = data["summary"]
        rows.append(
            [
                f"<code>{module}</code>",
                str(count),
                f"{summary['covered_lines']}/{summary['num_statements']}",
                f"{summary['covered_branches']}/{summary['num_branches']}",
                f"{sum(not m['survived'] for m in own)}/{len(own)}",
            ]
        )
    totals = coverage["totals"]
    rows.append(
        [
            "<b>Razem</b>",
            str(sum(int(r[1]) for r in rows)),
            f"{totals['covered_lines']}/{totals['num_statements']}",
            f"{totals['covered_branches']}/{totals['num_branches']}",
            f"{sum(not m['survived'] for m in mutants)}/{len(mutants)}",
        ]
    )
    return rows


def acceptance_rows(acceptance_cases):
    descriptions = {
        "ta01": "Komplet danych w typowej dobie",
        "ta02": "Alarmy docierają na czas",
        "ta03": "Każda paczka dokładnie raz",
        "ta04": "Zakłócenia nie powodują utraty danych",
        "ta05": "Powrót do pracy po rozbłysku",
        "ta06": "Brak pamięci: tracone tylko dane naukowe",
        "ta07": "Wykorzystanie łącza mimo opóźnienia",
        "ta08": "Nadawanie tylko w oknach łączności",
        "ta09": "Powtarzalność wyniku",
        "ta10": "Raport bez danych zgłasza błąd",
    }
    groups = {key: [] for key in descriptions}
    for case in acceptance_cases:
        match = re.match(r"test_(ta\d\d)", case.get("name"))
        groups[match[1] if match else "ta10"].append(case)
    rows = []
    for key, members in groups.items():
        if not members:
            sys.exit(f"Brak wyniku testu {key}")
        parameters = [m[1] for c in members if (m := re.search(r"\[(.+)\]", c.get("name")))]
        if key == "ta04":
            parameters = [f"{p}%" for p in sorted(parameters, key=int)]
        rows.append(
            [
                f"TA-{key[2:]}",
                descriptions[key],
                ", ".join(parameters) or "-",
                f"{len(members)}/{len(members)}",
            ]
        )
    return rows


def variant_rows(reports):
    rows = []
    for name, report in reports.items():
        shares = [f"{number(100 * report.delivery_ratio(p))}%" for p in Priority]
        rows.append(
            [
                name,
                *shares,
                number(report.latency_percentile(Priority.ALARM, 95).to("min")),
                number(report.peak_memory("orbiter") / MB),
                str(report.lost_frames),
            ]
        )
    return rows


def example_output() -> str:
    lines = []
    sim = Simulator()
    timer = Timer(sim, lines.append, "brak odpowiedzi")
    timer.schedule(seconds(5))
    sim.schedule(seconds(2), lines.append, "zdarzenie po 2 s")
    sim.schedule(seconds(3), timer.cancel)
    sim.run()
    return "\n".join([*lines, f"koniec w chwili {sim.now}"])


def render() -> str:
    unit, integration, acceptance = (cases(x) for x in ("unit", "integration", "acceptance"))
    levels = {"unit": unit, "integration": integration, "acceptance": acceptance}
    unit_cov, int_cov = load("coverage-unit.json"), load("coverage-integration.json")
    acc_cov, mutants = load("coverage-acceptance.json"), load("mutation.json")
    interfaces, benchmark = load("interfaces.json"), load("benchmark.json")
    info = json.loads((ROOT / "report/metryczka.json").read_text(encoding="utf-8"))

    reports = {name: Mission(config).run() for name, (_, config) in PRESETS.items()}
    alarms = {}
    for name in ("nominalny", "szum", "daleki-mars"):
        config = PRESETS[name][1]
        runs = [Mission(replace(config, run=run)).run() for run in range(1, 6)]
        alarms[name] = sorted(t.to("min") for r in runs for t in r.latencies(Priority.ALARM))
    far = alarms["daleki-mars"]

    model = [
        data["summary"]
        for path, data in acc_cov["files"].items()
        if "marslink" in path and "__main__" not in path
    ]
    model_share = sum(s["covered_lines"] for s in model) / sum(s["num_statements"] for s in model)
    killed = sum(not m["survived"] for m in mutants)
    feature = (ROOT / "tests/acceptance/features/marslink.feature").read_text(encoding="utf-8")
    scenario = re.search(r"  Scenariusz: TA-05.*?(?=\n\n)", feature, re.S)[0]
    lines = sum(
        len(p.read_text(encoding="utf-8").splitlines()) for p in (ROOT / "src/des").glob("*.py")
    )
    int_rows = [
        [
            f"<code>{Path(p.replace(chr(92), '/')).stem}</code>",
            f"{number(d['summary']['percent_statements_covered'])}%",
            f"{number(d['summary']['percent_branches_covered'])}%",
        ]
        for p, d in int_cov["files"].items()
        if "__init__" not in p
    ]
    cpu = ""
    if platform.system() == "Windows":
        import winreg

        path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    elif Path("/proc/cpuinfo").exists():
        found = re.search(r"model name\s*:\s*(.+)", Path("/proc/cpuinfo").read_text())
        cpu = found.group(1).strip() if found else ""

    values = {
        "autorzy": "<br>".join(map(html.escape, info["autorzy"])),
        "grupa": html.escape(info["grupa"]),
        "prowadzacy": html.escape(info["prowadzacy"]),
        "data": date.today().strftime("%d.%m.%Y"),
        "loc": str(lines),
        "n_unit": str(len(unit)),
        "n_unit_mars": str(sum("marslink" in c.get("classname") for c in unit)),
        "n_int": str(len(integration)),
        "n_acc": str(len(acceptance)),
        "mut_k": str(killed),
        "mut_n": str(len(mutants)),
        "mut_s": str(len(mutants) - killed),
        "mut_p": number(100 * killed / len(mutants), 1),
        "if_k": str(len(interfaces["covered"])),
        "if_n": str(len(interfaces["defined"])),
        "perf": number(benchmark["HeapScheduler"]["1000"] / 1e6, 1),
        "cpu": cpu or platform.machine(),
        "py": platform.python_version(),
        "int_stmt": number(int_cov["totals"]["percent_statements_covered"]),
        "int_br": number(int_cov["totals"]["percent_branches_covered"]),
        "acc_model": number(100 * model_share),
        "acc_time": number(suite_time("acceptance")),
        "alarm_n": str(len(far)),
        "alarm_far": number(100 * sum(v <= 150 for v in far) / len(far), 1),
        "alarm_max": number(far[-1]),
        "gherkin": html.escape("\n".join(x[2:] for x in scenario.splitlines())),
        "przyklad": html.escape(example_output()),
        "lista_wariantow": ", ".join(f"<code>{name}</code>" for name in PRESETS),
        "fig_piramida": pyramid(
            {k: len(v) for k, v in levels.items()}, {k: suite_time(k) for k in levels}
        ),
        "fig_klasy": class_diagram(),
        "fig_siec": network(),
        "fig_wydajnosc": performance_chart(benchmark),
        "fig_pamiec": memory_chart(reports),
        "fig_alarmy": alarm_chart(alarms),
        "tab_unit": table(
            "Tabela 3. Testy jednostkowe silnika",
            ["Moduł", "Testy", "Instrukcje", "Gałęzie", "Wykryte mutanty"],
            unit_rows(unit, unit_cov, mutants),
        ),
        "tab_int": table(
            "Tabela 5. Pokrycie kodu silnika samymi testami integracyjnymi",
            ["Moduł", "Instrukcje", "Gałęzie"],
            int_rows,
        ),
        "tab_warianty": table(
            "Tabela 6. Wyniki wariantów (jeden przebieg)",
            [
                "Wariant",
                "Alarmy",
                "Telemetria",
                "Nauka",
                "95. percentyl alarmu [min]",
                "Maks. pamięć orbitera [MB]",
                "Utracone ramki",
            ],
            variant_rows(reports),
        ),
        "tab_acc": table(
            "Tabela 8. Wyniki testów akceptacyjnych",
            ["Test", "Nazwa", "Dane testowe", "Zaliczone"],
            acceptance_rows(acceptance),
            numeric_from=3,
        ),
    }
    text = (ROOT / "report/raport.html").read_text(encoding="utf-8")
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", value)
    return text


def print_pdf(text: str, target: Path) -> None:
    candidates = [
        os.environ.get("CHROME"),
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    browser = next((c for c in candidates if c and Path(c).exists()), None)
    if browser is None:
        sys.exit("Nie znaleziono przeglądarki Chrome ani Edge.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        page = Path(folder) / "raport.html"
        page.write_text(text, encoding="utf-8")
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                f"--user-data-dir={Path(folder) / 'profile'}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={target}",
                page.as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=90,
        )


def table_of_contents(text: str, pdf: Path | None) -> str:
    """Spis treści. Numery stron pochodzą z pierwszego wydruku."""
    pages = [page.get_text() for page in pymupdf.open(pdf)] if pdf else []
    items = []
    for level, title in re.findall(r"<h([12])>(.*?)</h\1>", text):
        if level == "2" and not re.match(r"\d", title):
            continue
        found = [
            i for i, content in enumerate(pages, 1) if i > 2 and title in " ".join(content.split())
        ]
        if pdf and not found:
            sys.exit(f"Nie znaleziono nagłówka w PDF: {title}")
        css = ' class="sub"' if level == "2" else ""
        page_number = found[0] if found else 0
        items.append(f'<li{css}>{title}<span class="d"></span>{page_number}</li>')
    return f'<ul class="toc">{"".join(items)}</ul>'


def main() -> None:
    text = render()
    OUTPUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        draft = Path(folder) / "draft.pdf"
        print_pdf(text.replace("{{spis}}", table_of_contents(text, None)), draft)
        final = text.replace("{{spis}}", table_of_contents(text, draft))
    leftover = re.findall(r"\{\{\w+\}\}", final)
    if leftover:
        sys.exit(f"Nieuzupełnione pola szablonu: {leftover}")
    print_pdf(final, OUTPUT)
    print(f"Zapisano {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

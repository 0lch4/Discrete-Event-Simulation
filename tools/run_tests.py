"""Uruchamia trzy poziomy piramidy równolegle i zapisuje wyniki w ``reports/``."""

from __future__ import annotations

import html
import json
import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
LEVELS = {
    "unit": ["--cov=des", "--cov-fail-under=100", "tests/unit/des", "tests/unit/marslink"],
    "integration": ["--cov=des", "tests/integration"],
    "acceptance": [
        "-n",
        "4",
        "--dist=worksteal",
        "--cov=des",
        "--cov=marslink",
        "tests/acceptance",
    ],
}


def main() -> int:
    REPORTS.mkdir(exist_ok=True)
    processes = {}
    for level, options in LEVELS.items():
        environment = os.environ | {
            "COVERAGE_FILE": str(REPORTS / f".coverage.{level}"),
            "INTERFACE_REPORT": str(REPORTS / "interfaces.json") if level == "integration" else "",
            "PYTHONIOENCODING": "utf-8",
        }
        command = [sys.executable, "-m", "pytest", "-q", *options]
        command += [
            f"--junitxml={REPORTS / f'{level}.xml'}",
            "--cov-report=term",
            f"--cov-report=json:{REPORTS / f'coverage-{level}.json'}",
            f"--cov-report=html:{REPORTS / f'htmlcov-{level}'}",
            f"--html={REPORTS / f'{level}.html'}",
            "--self-contained-html",
        ]
        processes[level] = subprocess.Popen(
            command,
            cwd=ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
        )
    failed = []
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for level, process in processes.items():
        output, _ = process.communicate()
        print(f"===== {level} =====\n{output}")
        if process.returncode:
            failed.append(level)
    print("NIEPOWODZENIE: " + ", ".join(failed) if failed else "Wszystkie poziomy zaliczone.")
    write_index()
    return 1 if failed else 0


def write_index() -> None:
    """Strona ``reports/index.html`` z podsumowaniem i odnośnikami do raportów HTML."""
    rows = []
    for level in LEVELS:
        try:
            suite = next(ElementTree.parse(REPORTS / f"{level}.xml").iter("testsuite"))
            tests, failures = int(suite.get("tests")), int(suite.get("failures"))
            errors, skipped = int(suite.get("errors")), int(suite.get("skipped"))
            time = float(suite.get("time"))
        except (OSError, ElementTree.ParseError, StopIteration):
            rows.append(f"<tr><td>{level}</td><td colspan='5'>no results</td></tr>")
            continue
        try:
            totals = json.loads((REPORTS / f"coverage-{level}.json").read_text())["totals"]
            coverage = f"{totals['percent_covered']:.1f}%"
        except (OSError, KeyError, ValueError):
            coverage = "n/a"
        passed = tests - failures - errors - skipped
        status = "ok" if failures == errors == 0 else "fail"
        rows.append(
            f"<tr class='{status}'><td>{html.escape(level)}</td><td>{tests}</td><td>{passed}</td>"
            f"<td>{failures + errors}</td><td>{coverage}</td><td>{time:.1f} s</td>"
            f"<td><a href='{level}.html'>tests</a> · "
            f"<a href='htmlcov-{level}/index.html'>coverage</a></td></tr>"
        )
    (REPORTS / "index.html").write_text(
        "<!DOCTYPE html><html lang='en'><meta charset='utf-8'><title>Test pyramid results</title>"
        "<style>body{font-family:sans-serif;margin:2em}table{border-collapse:collapse}"
        "td,th{border:1px solid #ccc;padding:.4em .8em}tr.ok td:first-child{color:#1a7f37}"
        "tr.fail td:first-child{color:#cf222e}</style>"
        "<h1>Test pyramid results</h1><table><tr><th>Level</th><th>Tests</th><th>Passed</th>"
        "<th>Failed</th><th>Branch coverage</th><th>Time</th><th>Reports</th></tr>"
        + "".join(rows)
        + "</table><p>Raw data: JUnit XML (<code>*.xml</code>) and coverage JSON "
        "(<code>coverage-*.json</code>).</p></html>",
        encoding="utf-8",
    )


if __name__ == "__main__":
    sys.exit(main())

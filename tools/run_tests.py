"""Uruchamia trzy poziomy piramidy równolegle i zapisuje wyniki w ``reports/``."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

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
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

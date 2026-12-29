"""Pomiar wydajności silnika: model hold, porównanie obu kolejek zdarzeń.

W modelu hold każde wykonane zdarzenie planuje następne, więc w kolejce stale
jest tyle samo zdarzeń. Podawana jest mediana z powtórzeń.
"""

from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from des import HeapScheduler, ListScheduler, Simulator, Time  # noqa: E402

EVENTS = 100_000
REPEATS = 5


def events_per_second(scheduler_type, pending: int) -> float:
    rng = random.Random(1)
    delays = [Time(rng.randrange(1, 1_000_000)) for _ in range(4096)]
    sim = Simulator(scheduler_type())

    def hold() -> None:
        count = sim.executed_events
        if count >= EVENTS:
            sim.stop()
        sim.schedule(delays[count % 4096], hold)

    for index in range(pending):
        sim.schedule(delays[index % 4096], hold)
    started = time.perf_counter()
    sim.run()
    return EVENTS / (time.perf_counter() - started)


def main() -> None:
    results = {}
    for scheduler in (HeapScheduler, ListScheduler):
        results[scheduler.__name__] = {
            pending: median(events_per_second(scheduler, pending) for _ in range(REPEATS))
            for pending in (100, 1_000, 10_000, 100_000)
        }
    for name, row in results.items():
        print(name, {k: f"{v:,.0f}/s" for k, v in row.items()})
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports/benchmark.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

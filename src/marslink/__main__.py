"""Wiersz poleceń: ``python -m marslink --wariant szum``."""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence
from dataclasses import replace

from des import Time
from marslink.bundle import Priority
from marslink.mission import MB, Mission, MissionConfig, MissionReport
from marslink.presets import PRESETS

_LABELS = {
    Priority.ALARM: "alarmy",
    Priority.TELEMETRY: "telemetria",
    Priority.SCIENCE: "nauka",
}
_BLOCKS = " ▁▂▃▄▅▆▇█"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="marslink", description=__doc__)
    parser.add_argument("--wariant", choices=PRESETS, default="nominalny")
    parser.add_argument("--straty", type=float, help="prawdopodobieństwo utraty ramki, 0..1")
    parser.add_argument(
        "--opoznienie", type=Time.parse, help="Mars-Ziemia w jedną stronę, np. 4min"
    )
    parser.add_argument("--okno", type=int, help="okno nadawcze w paczkach")
    parser.add_argument("--run", type=int, help="numer powtórzenia (inne liczby losowe)")
    parser.add_argument("--log", action="store_true", help="wypisz dostarczone alarmy")
    return parser


def _configure(args: argparse.Namespace) -> MissionConfig:
    changes = {
        "loss": args.straty,
        "earth_delay": args.opoznienie,
        "window": args.okno,
        "run": args.run,
    }
    chosen = {name: value for name, value in changes.items() if value is not None}
    return replace(PRESETS[args.wariant][1], **chosen)


def _sparkline(samples: list[tuple[Time, int]], end: Time, columns: int = 72) -> str:
    """Wykres zajętości pamięci: największa wartość w każdej kolumnie."""
    peaks = [0] * columns
    level = 0
    position = 0
    for at, used in samples:
        column = min(columns - 1, int(at / end * columns))
        for index in range(position + 1, column + 1):
            peaks[index] = level
        position = column
        level = used
        peaks[column] = max(peaks[column], used)
    for index in range(position + 1, columns):
        peaks[index] = level
    top = max(max(peaks), 1)
    return "".join(_BLOCKS[-(-peak * (len(_BLOCKS) - 1) // top)] for peak in peaks)


def render(report: MissionReport, config: MissionConfig) -> str:
    """Tekstowe podsumowanie misji."""
    lines = [
        f"{'klasa':<12}{'utworzone':>10}{'dostarczone':>13}{'utracone':>10}"
        f"{'w drodze':>10}{'mediana':>11}{'95 perc.':>11}"
    ]
    for priority, label in _LABELS.items():
        delivered = report.count(report.delivered_ids, priority)
        times = ["-", "-"]
        if delivered:
            times = [
                f"{report.latency_percentile(priority, p).to('min'):.1f} min" for p in (50, 95)
            ]
        lines.append(
            f"{label:<12}{report.generated_count(priority):>10}{delivered:>13}"
            f"{report.count(report.lost_ids, priority):>10}"
            f"{report.count(report.in_transit_ids, priority):>10}{times[0]:>11}{times[1]:>11}"
        )
    lines += [
        "",
        f"utracone ramki: {report.lost_frames}   przekroczenia czasu: {report.timeouts}   "
        f"odrzucone duplikaty: {report.duplicates}",
        "",
        "Zajętość pamięci w czasie misji:",
    ]
    end = config.generation_time + config.drain_time
    for node, samples in report.occupancy.items():
        peak = report.peak_memory(node) / MB
        lines.append(f"{node:<8} |{_sparkline(samples, end)}| maks. {peak:.0f} MB")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    config = _configure(args)
    mission = Mission(config)
    if args.log:
        mission.delivered.connect(
            lambda bundle: (
                print(
                    f"[{mission.sim.now.to('h'):6.2f} h] Ziemia odebrała alarm #{bundle.id} "
                    f"sprzed {(mission.sim.now - bundle.created).to('min'):.1f} min"
                )
                if bundle.priority is Priority.ALARM
                else None
            )
        )
    print(f"MarsLink, wariant {args.wariant}: {PRESETS[args.wariant][0]}\n")
    started = time.perf_counter()
    report = mission.run()
    elapsed = time.perf_counter() - started
    print(render(report, config))
    total = config.generation_time + config.drain_time
    print(
        f"\nZasymulowano {total.to('h'):g} h w {elapsed:.2f} s ({report.executed_events} zdarzeń)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

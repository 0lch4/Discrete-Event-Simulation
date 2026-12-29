"""Command line: ``python -m marslink --preset noise``."""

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
    Priority.ALARM: "alarms",
    Priority.TELEMETRY: "telemetry",
    Priority.SCIENCE: "science",
}
_BLOCKS = " ▁▂▃▄▅▆▇█"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="marslink", description=__doc__)
    parser.add_argument("--preset", choices=PRESETS, default="nominal")
    parser.add_argument("--loss", type=float, help="frame loss probability, 0..1")
    parser.add_argument("--delay", type=Time.parse, help="one-way Mars-Earth delay, e.g. 4min")
    parser.add_argument("--window", type=int, help="send window in bundles")
    parser.add_argument("--run", type=int, help="replication number (other random numbers)")
    parser.add_argument("--log", action="store_true", help="print the delivered alarms")
    return parser


def _configure(args: argparse.Namespace) -> MissionConfig:
    changes = {
        "loss": args.loss,
        "earth_delay": args.delay,
        "window": args.window,
        "run": args.run,
    }
    chosen = {name: value for name, value in changes.items() if value is not None}
    return replace(PRESETS[args.preset][1], **chosen)


def _sparkline(samples: list[tuple[Time, int]], end: Time, columns: int = 72) -> str:
    """Memory occupancy chart: the largest value in every column."""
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
    """A text summary of the mission."""
    lines = [
        f"{'class':<12}{'generated':>10}{'delivered':>13}{'lost':>10}"
        f"{'in transit':>12}{'median':>11}{'95th perc.':>12}"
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
            f"{report.count(report.in_transit_ids, priority):>12}{times[0]:>11}{times[1]:>12}"
        )
    lines += [
        "",
        f"lost frames: {report.lost_frames}   timeouts: {report.timeouts}   "
        f"discarded duplicates: {report.duplicates}",
        "",
        "Memory occupancy during the mission:",
    ]
    end = config.generation_time + config.drain_time
    for node, samples in report.occupancy.items():
        peak = report.peak_memory(node) / MB
        lines.append(f"{node:<8} |{_sparkline(samples, end)}| max {peak:.0f} MB")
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
                    f"[{mission.sim.now.to('h'):6.2f} h] Earth received alarm #{bundle.id} "
                    f"created {(mission.sim.now - bundle.created).to('min'):.1f} min ago"
                )
                if bundle.priority is Priority.ALARM
                else None
            )
        )
    print(f"MarsLink, preset {args.preset}: {PRESETS[args.preset][0]}\n")
    started = time.perf_counter()
    report = mission.run()
    elapsed = time.perf_counter() - started
    print(render(report, config))
    total = config.generation_time + config.drain_time
    print(f"\nSimulated {total.to('h'):g} h in {elapsed:.2f} s ({report.executed_events} events).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

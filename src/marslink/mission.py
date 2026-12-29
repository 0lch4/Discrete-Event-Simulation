"""Scenario assembly: rover -> orbiter -> Earth."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from des import (
    ConstantRandomVariable,
    ExponentialRandomVariable,
    RandomVariableStream,
    RngSeedManager,
    SimObject,
    Simulator,
    Time,
    TracedCallback,
    UniformRandomVariable,
    hours,
    milliseconds,
    minutes,
    seconds,
)
from marslink.arq import ArqReceiver, ArqSender
from marslink.buffer import PriorityBuffer
from marslink.bundle import Bundle, Priority
from marslink.contact import ContactPlan
from marslink.link import Link

MB = 1_000_000


@dataclass(frozen=True)
class MissionConfig:
    """Mission parameters. The defaults describe a nominal run."""

    generation_time: Time = hours(24)
    drain_time: Time = hours(12)
    seed: int = 1
    run: int = 1
    # Traffic
    science_interval_s: float = 60
    science_size: int = 1 * MB
    telemetry_interval_s: float = 30
    telemetry_size: int = 10_000
    alarm_mean_interval_s: float = 3600
    alarm_size: int = 2_000
    # Orbit and links
    orbit: Time = minutes(118)
    rover_pass: Time = minutes(12)
    earth_visible: Time = minutes(78)
    earth_delay: Time = minutes(12.5)
    data_rate_bps: float = 2e6
    ack_rate_bps: float = 16e3
    loss: float = 0.01
    flares: tuple[tuple[Time, Time], ...] = ()
    # Nodes
    rover_memory: int = 500 * MB
    orbiter_memory: int = 1000 * MB
    window: int = 1024


class Node(SimObject):
    """A network node. The buffer and the transmitter are attached by aggregation."""

    def __init__(self, sim: Simulator, name: str) -> None:
        super().__init__(sim)
        self.name = name


class TrafficSource:
    """Creates bundles of one class at intervals from a given distribution (in seconds)."""

    def __init__(
        self,
        sim: Simulator,
        priority: Priority,
        size: int,
        interval_s: RandomVariableStream,
        until: Time,
        emit: Callable[[Priority, int], None],
    ) -> None:
        self._sim = sim
        self._priority = priority
        self._size = size
        self._interval_s = interval_s
        self._until = until
        self._emit = emit

    def start(self) -> None:
        self._sim.schedule(seconds(self._interval_s.get_value()), self._fire)

    def _fire(self) -> None:
        if self._sim.now < self._until:
            self._emit(self._priority, self._size)
            self.start()


@dataclass
class MissionReport:
    """Mission result: what was created, what arrived and what was lost."""

    generated: dict[int, Bundle] = field(default_factory=dict)
    deliveries: list[tuple[Time, Bundle]] = field(default_factory=list)
    dropped: list[tuple[str, Bundle]] = field(default_factory=list)
    held: set[int] = field(default_factory=set)
    timeouts: int = 0
    duplicates: int = 0
    lost_frames: int = 0
    executed_events: int = 0
    occupancy: dict[str, list[tuple[Time, int]]] = field(default_factory=dict)

    @property
    def delivered_ids(self) -> set[int]:
        return {bundle.id for _, bundle in self.deliveries}

    @property
    def lost_ids(self) -> set[int]:
        """Bundles removed from the network that Earth will never receive."""
        return {bundle.id for _, bundle in self.dropped} - self.delivered_ids - self.held

    @property
    def in_transit_ids(self) -> set[int]:
        return self.held - self.delivered_ids

    def count(self, ids: set[int], priority: Priority) -> int:
        return sum(self.generated[i].priority is priority for i in ids)

    def generated_count(self, priority: Priority) -> int:
        return self.count(set(self.generated), priority)

    def delivery_ratio(self, priority: Priority | None = None) -> float:
        """The share of delivered bundles of a class (all bundles by default)."""
        if priority is None:
            total, delivered = len(self.generated), len(self.delivered_ids)
        else:
            total = self.generated_count(priority)
            delivered = self.count(self.delivered_ids, priority)
        return delivered / total if total else 1.0

    def latencies(self, priority: Priority) -> list[Time]:
        """Sorted times from creation to delivery."""
        return sorted(at - b.created for at, b in self.deliveries if b.priority is priority)

    def latency_percentile(self, priority: Priority, percent: float) -> Time:
        """Percentile by the nearest-rank method."""
        values = self.latencies(priority)
        if not values:
            raise ValueError("no delivered bundles of this class")
        return values[max(1, math.ceil(percent / 100 * len(values))) - 1]

    def peak_memory(self, node: str) -> int:
        return max((used for _, used in self.occupancy[node]), default=0)


class Mission:
    """Builds the network, runs the simulation and collects results through trace sources."""

    def __init__(self, config: MissionConfig | None = None) -> None:
        self.config = cfg = config if config is not None else MissionConfig()
        self.sim = sim = Simulator()
        self.report = MissionReport()
        self.delivered = TracedCallback()
        self._rng = RngSeedManager(cfg.seed, cfg.run)
        self._next_id = 1

        rover_plan = ContactPlan(cfg.orbit, cfg.rover_pass)
        earth_plan = ContactPlan(cfg.orbit, cfg.earth_visible, cfg.rover_pass)
        near = milliseconds(3)
        # Earth transmits early so that the signal hits the orbiter's visibility window.
        uplink_plan = earth_plan.shifted(-cfg.earth_delay)
        self.uhf = self._link(cfg.data_rate_bps, near, rover_plan)
        self.uhf_ack = self._link(cfg.ack_rate_bps, near, rover_plan)
        self.downlink = self._link(cfg.data_rate_bps, cfg.earth_delay, earth_plan, cfg.flares)
        self.uplink = self._link(cfg.ack_rate_bps, cfg.earth_delay, uplink_plan, cfg.flares)

        self.rover = self._relay("rover", cfg.rover_memory, self.uhf, self.uhf_ack, seconds(2))
        self.orbiter = self._relay(
            "orbiter", cfg.orbiter_memory, self.downlink, self.uplink, seconds(30)
        )
        for link, ack_link, accept in (
            (self.uhf, self.uhf_ack, self._accept_at_orbiter),
            (self.downlink, self.uplink, self._accept_on_earth),
        ):
            receiver = ArqReceiver(sim, link, ack_link, accept)
            receiver.duplicate.connect(self._count_duplicate)

        self._sources = [
            TrafficSource(sim, priority, size, interval, cfg.generation_time, self._generate)
            for priority, size, interval in (
                (
                    Priority.SCIENCE,
                    cfg.science_size,
                    ConstantRandomVariable(cfg.science_interval_s),
                ),
                (
                    Priority.TELEMETRY,
                    cfg.telemetry_size,
                    ConstantRandomVariable(cfg.telemetry_interval_s),
                ),
                (
                    Priority.ALARM,
                    cfg.alarm_size,
                    ExponentialRandomVariable(self._rng, cfg.alarm_mean_interval_s),
                ),
            )
        ]

    # --- network construction -------------------------------------------

    def _link(self, rate: float, delay: Time, plan: ContactPlan, outages=()) -> Link:
        random = UniformRandomVariable(self._rng)
        link = Link(self.sim, rate, delay, plan, random, self.config.loss, outages)
        link.lost.connect(self._count_lost_frame)
        return link

    def _relay(self, name: str, memory: int, link: Link, ack_link: Link, margin: Time) -> Node:
        node = Node(self.sim, name)
        buffer = PriorityBuffer(self.sim, memory)
        sender = ArqSender(self.sim, buffer, link, ack_link, self.config.window, margin)
        node.aggregate(buffer)
        node.aggregate(sender)

        samples: list[tuple[Time, int]] = [(Time(0), 0)]
        self.report.occupancy[name] = samples
        buffer.used.changed.connect(lambda _old, new: samples.append((self.sim.now, new)))
        buffer.dropped.connect(lambda bundle: self.report.dropped.append((name, bundle)))
        sender.timed_out.connect(self._count_timeout)
        return node

    # --- data flow ------------------------------------------------------

    def _generate(self, priority: Priority, size: int) -> None:
        bundle = Bundle(self._next_id, priority, size, self.sim.now)
        self._next_id += 1
        self.report.generated[bundle.id] = bundle
        if not self._store(self.rover, bundle):
            self.report.dropped.append((self.rover.name, bundle))

    def _accept_at_orbiter(self, bundle: Bundle) -> bool:
        return self._store(self.orbiter, bundle)

    def _accept_on_earth(self, bundle: Bundle) -> bool:
        self.report.deliveries.append((self.sim.now, bundle))
        self.delivered(bundle)
        return True

    @staticmethod
    def _store(node: Node, bundle: Bundle) -> bool:
        accepted = node.get_object(PriorityBuffer).offer(bundle)
        node.get_object(ArqSender).pump()
        return accepted

    # --- statistics -----------------------------------------------------

    def _count_duplicate(self, _bundle: Bundle) -> None:
        self.report.duplicates += 1

    def _count_timeout(self, _bundle: Bundle) -> None:
        self.report.timeouts += 1

    def _count_lost_frame(self, _frame: object) -> None:
        self.report.lost_frames += 1

    # --- running --------------------------------------------------------

    def run(self) -> MissionReport:
        for source in self._sources:
            source.start()
        self.sim.stop(self.config.generation_time + self.config.drain_time)
        self.sim.run()
        for node in (self.rover, self.orbiter):
            self.report.held |= node.get_object(PriorityBuffer).held_ids()
        self.report.executed_events = self.sim.executed_events
        self.sim.destroy()
        return self.report

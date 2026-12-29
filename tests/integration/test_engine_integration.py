"""Integration of the DES engine modules, without test doubles."""

import random

import pytest
from mm1 import simulate

from des import (
    ExponentialRandomVariable,
    HeapScheduler,
    ListScheduler,
    RngSeedManager,
    SimObject,
    Simulator,
    Time,
    Timer,
    TimerState,
    TracedCallback,
    TracedValue,
    milliseconds,
    seconds,
)


@pytest.fixture(params=[HeapScheduler, ListScheduler])
def sim(request):
    return Simulator(request.param())


# --- IT-1: Simulator + Scheduler + Event ------------------------------------


def test_random_workload_runs_in_key_order(sim):
    rng = random.Random(1)
    executed = []
    expected = []
    for number in range(500):
        delay = rng.randrange(50)
        expected.append((delay, number))
        sim.schedule(Time(delay), lambda n=number: executed.append((sim.now.ns, n)))
    sim.run()
    assert executed == sorted(expected)


def test_both_schedulers_give_identical_history():
    def history(scheduler):
        sim = Simulator(scheduler)
        rng = random.Random(7)
        pending, log = [], []

        def step(number):
            log.append((sim.now.ns, number))
            for child in range(rng.randrange(3)):
                delay = Time(rng.randrange(20))
                pending.append(sim.schedule(delay, step, number * 3 + child))
            if pending and rng.random() < 0.3:
                victim = pending.pop(rng.randrange(len(pending)))
                rng.choice([sim.cancel, sim.remove])(victim)

        for number in range(30):
            sim.schedule(Time(rng.randrange(20)), step, number)
        sim.stop(Time(200))
        sim.run()
        return log

    heap, ordered = history(HeapScheduler()), history(ListScheduler())
    assert len(heap) > 100
    assert heap == ordered


def test_cancel_and_remove_from_real_queue(sim):
    log = []
    events = [sim.schedule(Time(t), log.append, t) for t in range(1, 7)]
    sim.cancel(events[1])
    sim.remove(events[3])
    assert sim.queued_events == 5
    sim.run()
    assert log == [1, 3, 5, 6]


def test_scheduler_can_be_replaced_during_simulation():
    sim = Simulator()
    log = []
    for t in (5, 1, 3):
        sim.schedule(Time(t), log.append, t)
    sim.schedule(Time(2), lambda: sim.set_scheduler(ListScheduler()))
    sim.run()
    assert log == [1, 3, 5]


def test_delayed_stop_and_resume(sim):
    log = []
    for t in (1, 2, 3):
        sim.schedule(seconds(t), log.append, t)
    sim.stop(seconds(2))
    sim.run()
    assert log == [1, 2]
    sim.run()
    assert log == [1, 2, 3]


# --- IT-2: Timer + Simulator ------------------------------------------------


def test_periodic_timer_restarts_itself(sim):
    ticks = []

    def tick():
        ticks.append(sim.now)
        if len(ticks) < 3:
            timer.schedule(milliseconds(10))

    timer = Timer(sim, tick)
    timer.schedule(milliseconds(10))
    sim.run()
    assert ticks == [milliseconds(10), milliseconds(20), milliseconds(30)]


def test_timeout_is_cancelled_by_reply(sim):
    timeouts = []
    timer = Timer(sim, timeouts.append, "no reply")
    timer.schedule(seconds(5))
    sim.schedule(seconds(4), timer.cancel)
    sim.run()
    assert timeouts == []
    assert timer.state is TimerState.IDLE
    assert timer.delay_left == Time(0)


def test_suspended_timer_ignores_passing_time(sim):
    fired = []
    timer = Timer(sim, lambda: fired.append(sim.now))
    timer.schedule(seconds(10))
    sim.schedule(seconds(4), timer.suspend)
    sim.schedule(seconds(20), timer.resume)
    sim.run()
    assert fired == [seconds(26)]
    assert timer.delay_left == Time(0)


# --- IT-3: RNG + Simulator --------------------------------------------------


def poisson_arrivals(run):
    sim = Simulator()
    gap = ExponentialRandomVariable(RngSeedManager(run=run), mean=0.1)
    arrivals = []

    def arrive():
        arrivals.append(sim.now)
        sim.schedule(seconds(gap.get_value()), arrive)

    sim.schedule_now(arrive)
    sim.stop(seconds(1000))
    sim.run()
    return arrivals


def test_poisson_process_has_expected_intensity_and_is_repeatable():
    arrivals = poisson_arrivals(run=1)
    # 10,000 events on average, standard deviation 100. The tolerance is 4 deviations.
    assert len(arrivals) == pytest.approx(10_000, abs=400)
    assert arrivals == poisson_arrivals(run=1)
    assert arrivals != poisson_arrivals(run=2)


# --- IT-4: SimObject + Simulator + Trace ------------------------------------


class Heater(SimObject):
    """Heats from initialization on and announces its state through trace sources."""

    def __init__(self, sim):
        super().__init__(sim)
        self.temperature = TracedValue(0)
        self.disposed = TracedCallback()

    def do_initialize(self):
        self.sim.schedule(seconds(1), self._heat)

    def _heat(self):
        self.temperature.value += 10
        self.sim.schedule(seconds(1), self._heat)

    def do_dispose(self):
        self.disposed(self.sim.now)


class Thermostat(SimObject):
    """Finds the heater in its group and stops the simulation at 30 degrees."""

    def do_initialize(self):
        self.get_object(Heater).temperature.changed.connect(self._check)

    def _check(self, _old, new):
        if new >= 30:
            self.sim.stop()


def test_aggregated_objects_cooperate_through_trace_and_simulator(sim):
    heater, thermostat = Heater(sim), Thermostat(sim)
    heater.aggregate(thermostat)
    disposals = []
    heater.disposed.connect(disposals.append)
    sim.schedule_destroy(heater.dispose)
    thermostat.initialize()
    sim.run()
    assert (sim.now, heater.temperature.value) == (seconds(3), 30)
    sim.destroy()
    assert disposals == [seconds(3)]
    assert sim.queued_events == 0


def test_context_follows_message_between_nodes(sim):
    log = []

    def receive(text):
        log.append((sim.context, text, sim.now))
        if text == "ping":
            sim.schedule_with_context(1, milliseconds(5), receive, "pong")

    sim.schedule_with_context(2, milliseconds(5), receive, "ping")
    sim.run()
    assert log == [(2, "ping", milliseconds(5)), (1, "pong", milliseconds(10))]


# --- IT-5: the whole engine against theory ---------------------------------


def test_mm1_queue_matches_theory():
    """The mean time in an M/M/1 system is 1 / (mu - lambda)."""
    runs = [simulate(5, 10, seconds(2_000), run=run) for run in range(1, 6)]
    average = sum(r.mean_time_in_system for r in runs) / len(runs)
    assert average == pytest.approx(1 / (10 - 5), rel=0.05)

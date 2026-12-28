"""Simulator w izolacji: prawdziwą kolejkę zastępuje prosta atrapa."""

import pytest

from des.nstime import Time
from des.simulator import Simulator


class FakeScheduler:
    def __init__(self):
        self.events = []

    def insert(self, event):
        self.events.append(event)

    def remove_next(self):
        first = min(self.events, key=lambda e: e.key)
        self.events.remove(first)
        return first

    def remove(self, event):
        self.events.remove(event)

    def is_empty(self):
        return not self.events

    def __len__(self):
        return len(self.events)


@pytest.fixture
def sim():
    return Simulator(FakeScheduler())


@pytest.fixture
def log():
    return []


def test_initial_state(sim):
    assert sim.now == Time(0)
    assert sim.context is None
    assert sim.executed_events == 0
    assert sim.queued_events == 0
    assert sim.is_finished()


def test_default_scheduler_is_created():
    sim = Simulator()
    sim.schedule(Time(1), lambda: None)
    assert sim.queued_events == 1


def test_clock_jumps_to_event_times(sim, log):
    sim.schedule(Time(20), lambda: log.append(sim.now))
    sim.schedule(Time(10), lambda: log.append(sim.now))
    assert not sim.is_finished()
    sim.run()
    assert log == [Time(10), Time(20)]
    assert sim.executed_events == 2
    assert sim.is_finished()


def test_delay_is_relative_to_current_time(sim, log):
    def first():
        sim.schedule(Time(5), lambda: log.append(sim.now))

    sim.schedule(Time(10), first)
    sim.run()
    assert log == [Time(15)]


def test_simultaneous_events_run_in_scheduling_order(sim, log):
    for name in "abc":
        sim.schedule(Time(1), log.append, name)
    sim.run()
    assert log == ["a", "b", "c"]


def test_schedule_now_runs_after_pending_events_of_the_same_time(sim, log):
    sim.schedule(Time(1), lambda: sim.schedule_now(log.append, "teraz"))
    sim.schedule(Time(1), log.append, "wcześniej zaplanowane")
    sim.schedule(Time(2), log.append, "później")
    sim.run()
    assert log == ["wcześniej zaplanowane", "teraz", "później"]


def test_scheduling_in_the_past_is_rejected(sim):
    with pytest.raises(ValueError):
        sim.schedule(Time(-1), lambda: None)


def test_context_is_set_inherited_and_cleared(sim, log):
    def handler():
        log.append(sim.context)
        sim.schedule(Time(1), lambda: log.append(sim.context))
        sim.schedule_now(lambda: log.append(sim.context))

    sim.schedule_with_context(7, Time(1), handler)
    sim.schedule(Time(3), lambda: log.append(sim.context))
    sim.run()
    assert log == [7, 7, 7, None]
    assert sim.context is None


def test_context_is_cleared_after_run(sim):
    sim.schedule_with_context(7, Time(1), lambda: None)
    sim.run()
    assert sim.context is None


def test_cancelled_event_stays_queued_but_does_not_run(sim, log):
    event = sim.schedule(Time(1), log.append, "x")
    sim.cancel(event)
    assert sim.queued_events == 1
    assert sim.is_expired(event)
    sim.run()
    assert log == []
    assert sim.executed_events == 0


def test_removed_event_leaves_the_queue(sim, log):
    event = sim.schedule(Time(1), log.append, "x")
    sim.remove(event)
    assert sim.queued_events == 0
    assert sim.is_expired(event)
    sim.remove(event)  # ponowne usunięcie jest nieszkodliwe
    sim.run()
    assert log == []


def test_event_expires_when_it_starts(sim, log):
    events = {}

    def probe():
        log.append((sim.is_expired(events["self"]), sim.is_expired(events["next"])))

    events["self"] = sim.schedule(Time(1), probe)
    events["next"] = sim.schedule(Time(1), lambda: None)
    assert not sim.is_expired(events["self"])
    sim.run()
    assert log == [(True, False)]
    assert sim.is_expired(events["next"])


def test_cancelling_executed_event_changes_nothing(sim):
    event = sim.schedule(Time(1), lambda: None)
    sim.run()
    sim.cancel(event)
    assert not event.impl.cancelled


def test_delay_left(sim, log):
    event = sim.schedule(Time(10), lambda: None)
    sim.schedule(Time(4), lambda: log.append(sim.get_delay_left(event)))
    assert sim.get_delay_left(event) == Time(10)
    sim.run()
    assert log == [Time(6)]
    assert sim.get_delay_left(event) == Time(0)


def test_immediate_stop_keeps_remaining_events(sim, log):
    sim.schedule(Time(1), sim.stop)
    sim.schedule(Time(2), log.append, "x")
    sim.run()
    assert log == []
    assert sim.is_finished()
    assert sim.queued_events == 1


def test_simulation_can_be_resumed_after_stop(sim, log):
    sim.schedule(Time(1), log.append, "przed")
    sim.stop(Time(5))
    sim.schedule(Time(9), log.append, "po")
    sim.run()
    assert (log, sim.now) == (["przed"], Time(5))
    sim.run()
    assert (log, sim.now) == (["przed", "po"], Time(9))


def test_run_is_not_reentrant(sim):
    sim.schedule(Time(1), sim.run)
    with pytest.raises(RuntimeError):
        sim.run()


def test_simulator_is_usable_after_callback_error(sim, log):
    def fail():
        raise ZeroDivisionError

    sim.schedule_with_context(3, Time(1), fail)
    sim.schedule(Time(2), log.append, "dalej")
    with pytest.raises(ZeroDivisionError):
        sim.run()
    assert sim.context is None
    sim.run()
    assert log == ["dalej"]


def test_destroy_runs_final_actions_in_order_and_drops_events(sim, log):
    pending = sim.schedule(Time(1), log.append, "nigdy")
    sim.schedule_destroy(log.append, "pierwsza")
    sim.schedule_destroy(log.append, "druga")
    sim.destroy()
    assert log == ["pierwsza", "druga"]
    assert sim.queued_events == 0
    assert sim.is_expired(pending)
    sim.destroy()
    assert log == ["pierwsza", "druga"]


@pytest.mark.parametrize("method", ["cancel", "remove"])
def test_final_action_can_be_withdrawn(sim, log, method):
    event = sim.schedule_destroy(log.append, "x")
    sim.schedule(Time(1), lambda: None)
    sim.run()
    assert not sim.is_expired(event)
    getattr(sim, method)(event)
    assert sim.is_expired(event)
    sim.destroy()
    assert log == []


def test_set_scheduler_moves_pending_events(sim, log):
    sim.schedule(Time(2), log.append, "b")
    sim.schedule(Time(1), log.append, "a")
    replacement = FakeScheduler()
    sim.set_scheduler(replacement)
    assert len(replacement) == 2
    sim.run()
    assert log == ["a", "b"]
    assert replacement.is_empty()


def test_event_at_time_zero_is_pending_before_run(sim, log):
    event = sim.schedule_now(log.append, "x")
    assert not sim.is_expired(event)
    sim.cancel(event)
    sim.run()
    assert log == []

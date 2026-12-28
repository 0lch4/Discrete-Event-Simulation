"""Timer w izolacji: symulator zastępuje atrapa z ręcznie przesuwanym zegarem."""

import pytest

from des.nstime import Time
from des.timer import Timer, TimerState


class FakeEvent:
    def __init__(self, at, action):
        self.at = at
        self.action = action
        self.expired = False


class FakeSimulator:
    def __init__(self):
        self.now = Time(0)
        self.events = []

    def schedule(self, delay, callback, *args):
        event = FakeEvent(self.now + delay, lambda: callback(*args))
        self.events.append(event)
        return event

    def is_expired(self, event):
        return event.expired

    def cancel(self, event):
        event.expired = True

    def get_delay_left(self, event):
        return Time(0) if event.expired else event.at - self.now

    def advance(self, delta):
        self.now += delta
        for event in self.events:
            if not event.expired and event.at <= self.now:
                event.expired = True
                event.action()


@pytest.fixture
def sim():
    return FakeSimulator()


@pytest.fixture
def log():
    return []


@pytest.fixture
def timer(sim, log):
    return Timer(sim, log.append, "alarm")


def test_new_timer_is_idle(timer):
    assert timer.state is TimerState.IDLE
    assert timer.delay_left == Time(0)


def test_timer_fires_once_with_arguments(sim, timer, log):
    timer.schedule(Time(10))
    assert timer.state is TimerState.RUNNING
    sim.advance(Time(4))
    assert timer.delay_left == Time(6)
    assert log == []
    sim.advance(Time(6))
    assert log == ["alarm"]
    assert timer.state is TimerState.IDLE


def test_timer_can_be_reused_after_firing(sim, timer, log):
    timer.schedule(Time(1))
    sim.advance(Time(1))
    timer.schedule(Time(1))
    sim.advance(Time(1))
    assert log == ["alarm", "alarm"]


def test_running_timer_cannot_be_started_again(timer):
    timer.schedule(Time(1))
    with pytest.raises(RuntimeError):
        timer.schedule(Time(1))


def test_cancelled_timer_does_not_fire(sim, timer, log):
    timer.cancel()  # anulowanie bezczynnego licznika jest nieszkodliwe
    timer.schedule(Time(1))
    timer.cancel()
    assert timer.state is TimerState.IDLE
    sim.advance(Time(5))
    assert log == []


def test_suspend_freezes_remaining_time(sim, timer, log):
    timer.schedule(Time(10))
    sim.advance(Time(3))
    timer.suspend()
    assert timer.state is TimerState.SUSPENDED
    sim.advance(Time(100))
    assert timer.delay_left == Time(7)
    timer.resume()
    assert timer.state is TimerState.RUNNING
    sim.advance(Time(6))
    assert log == []
    sim.advance(Time(1))
    assert log == ["alarm"]


def test_suspended_timer_can_be_cancelled(timer):
    timer.schedule(Time(10))
    timer.suspend()
    timer.cancel()
    assert timer.state is TimerState.IDLE


def test_suspended_timer_cannot_be_scheduled(timer):
    timer.schedule(Time(10))
    timer.suspend()
    with pytest.raises(RuntimeError):
        timer.schedule(Time(1))


@pytest.mark.parametrize("method", ["suspend", "resume"])
def test_idle_timer_cannot_be_suspended_or_resumed(timer, method):
    with pytest.raises(RuntimeError):
        getattr(timer, method)()

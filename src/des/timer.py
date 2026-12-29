"""Licznik czasu (odpowiednik ``ns3::Timer``)."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import Any

from des.event import EventId
from des.nstime import Time
from des.simulator import Simulator


class TimerState(Enum):
    IDLE = "idle"
    RUNNING = "running"
    SUSPENDED = "suspended"


class Timer:
    """Jednorazowy licznik, który można uruchamiać ponownie, wstrzymać i anulować."""

    def __init__(self, sim: Simulator, callback: Callable[..., Any], *args: Any) -> None:
        self._sim = sim
        self._callback = callback
        self._args = args
        self._event: EventId | None = None
        self._suspended_left: Time | None = None

    @property
    def state(self) -> TimerState:
        if self._suspended_left is not None:
            return TimerState.SUSPENDED
        if self._event is not None and not self._sim.is_expired(self._event):
            return TimerState.RUNNING
        return TimerState.IDLE

    @property
    def delay_left(self) -> Time:
        if self._suspended_left is not None:
            return self._suspended_left
        if self._event is None:
            return Time(0)
        return self._sim.get_delay_left(self._event)

    def schedule(self, delay: Time) -> None:
        if self.state is not TimerState.IDLE:
            raise RuntimeError("licznik jest już uruchomiony")
        self._event = self._sim.schedule(delay, self._callback, *self._args)

    def cancel(self) -> None:
        self._suspended_left = None
        if self._event is not None:
            self._sim.cancel(self._event)
            self._event = None

    def suspend(self) -> None:
        if self.state is not TimerState.RUNNING:
            raise RuntimeError("wstrzymać można tylko działający licznik")
        left = self.delay_left
        self.cancel()
        self._suspended_left = left

    def resume(self) -> None:
        if self._suspended_left is None:
            raise RuntimeError("licznik nie jest wstrzymany")
        left, self._suspended_left = self._suspended_left, None
        self.schedule(left)

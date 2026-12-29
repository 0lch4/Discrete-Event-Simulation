"""The event loop (counterpart of ``ns3::Simulator`` and ``ns3::DefaultSimulatorImpl``).

In ns-3 ``Simulator`` is a static facade over a single global object. Here the
simulator is an ordinary instance: tests do not share state, and one process can
run many independent simulations.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from des.event import EventId, EventImpl
from des.nstime import Time
from des.scheduler import HeapScheduler, Scheduler


class Simulator:
    """Manages the clock and runs events in ``(ts, uid)`` order."""

    def __init__(self, scheduler: Scheduler | None = None) -> None:
        self._events = scheduler if scheduler is not None else HeapScheduler()
        self._destroy_events: list[EventId] = []
        self._now = 0
        self._current_uid = 0
        self._next_uid = 1
        self._context: int | None = None
        self._stopped = False
        self._running = False
        self._executed = 0

    # --- state ----------------------------------------------------------

    @property
    def now(self) -> Time:
        return Time(self._now)

    @property
    def context(self) -> int | None:
        """The id of the node on whose behalf the current event runs."""
        return self._context

    @property
    def executed_events(self) -> int:
        """The number of executed events (excluding cancelled ones)."""
        return self._executed

    @property
    def queued_events(self) -> int:
        """The number of queued events, including cancelled but not removed ones."""
        return len(self._events)

    def is_finished(self) -> bool:
        return self._stopped or self._events.is_empty()

    # --- scheduling -----------------------------------------------------

    def schedule(self, delay: Time, callback: Callable[..., Any], *args: Any) -> EventId:
        """Schedules a call to ``callback(*args)`` after ``delay``."""
        return self._insert(self._context, delay, callback, args)

    def schedule_now(self, callback: Callable[..., Any], *args: Any) -> EventId:
        """Schedules a call at the current time, after events already scheduled."""
        return self._insert(self._context, Time(0), callback, args)

    def schedule_with_context(
        self, context: int, delay: Time, callback: Callable[..., Any], *args: Any
    ) -> EventId:
        """Schedules an event on behalf of another node (e.g. a frame reception)."""
        return self._insert(context, delay, callback, args)

    def schedule_destroy(self, callback: Callable[..., Any], *args: Any) -> EventId:
        """Registers an action that runs only in ``destroy()``."""
        event = EventId(EventImpl(callback, args), self._now, self._take_uid(), None)
        self._destroy_events.append(event)
        return event

    def _insert(
        self, context: int | None, delay: Time, callback: Callable[..., Any], args: tuple
    ) -> EventId:
        if delay.ns < 0:
            raise ValueError("cannot schedule events in the past")
        event = EventId(EventImpl(callback, args), self._now + delay.ns, self._take_uid(), context)
        self._events.insert(event)
        return event

    def _take_uid(self) -> int:
        uid = self._next_uid
        self._next_uid += 1
        return uid

    # --- event management -----------------------------------------------

    def is_expired(self, event: EventId) -> bool:
        """Whether the event has already run, is running or was cancelled."""
        if event.impl.cancelled:
            return True
        if event in self._destroy_events:
            return False
        return event.key <= (self._now, self._current_uid)

    def cancel(self, event: EventId) -> None:
        """Marks the event as cancelled, O(1). It stays in the queue."""
        if not self.is_expired(event):
            event.impl.cancel()

    def remove(self, event: EventId) -> None:
        """Cancels the event and removes it from the queue at once (slower than ``cancel``)."""
        if self.is_expired(event):
            return
        event.impl.cancel()
        if event in self._destroy_events:
            self._destroy_events.remove(event)
        else:
            self._events.remove(event)

    def get_delay_left(self, event: EventId) -> Time:
        """Time until the event runs. Zero for an expired event."""
        if self.is_expired(event):
            return Time(0)
        return Time(event.ts - self._now)

    def set_scheduler(self, scheduler: Scheduler) -> None:
        """Replaces the queue and moves the pending events into it."""
        while not self._events.is_empty():
            scheduler.insert(self._events.remove_next())
        self._events = scheduler

    # --- execution ------------------------------------------------------

    def run(self) -> None:
        """Runs events until the queue is empty or ``stop()`` is called."""
        if self._running:
            raise RuntimeError("the simulator is already running")
        self._running = True
        self._stopped = False
        try:
            while not self._stopped and not self._events.is_empty():
                self._process_one_event()
        finally:
            self._running = False
            self._context = None

    def _process_one_event(self) -> None:
        event = self._events.remove_next()
        self._now = event.ts
        self._current_uid = event.uid
        self._context = event.context
        if not event.impl.cancelled:
            self._executed += 1
            event.impl.invoke()

    def stop(self, delay: Time | None = None) -> None:
        """Stops the loop: at once or (with an argument) after ``delay``."""
        if delay is None:
            self._stopped = True
        else:
            self.schedule(delay, self.stop)

    def destroy(self) -> None:
        """Ends the simulation: runs the destroy actions and drops the remaining events."""
        while self._destroy_events:
            self._destroy_events.pop(0).impl.invoke()
        while not self._events.is_empty():
            self._events.remove_next().impl.cancel()

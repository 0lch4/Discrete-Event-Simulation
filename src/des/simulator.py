"""Pętla zdarzeń (odpowiednik ``ns3::Simulator`` i ``ns3::DefaultSimulatorImpl``).

W ns-3 ``Simulator`` jest statyczną fasadą nad jednym globalnym obiektem.
Tutaj symulator jest zwykłą instancją: testy nie dzielą stanu, a w jednym
procesie można uruchomić wiele niezależnych symulacji.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from des.event import EventId, EventImpl
from des.nstime import Time
from des.scheduler import HeapScheduler, Scheduler


class Simulator:
    """Zarządza zegarem i wykonuje zdarzenia w kolejności ``(ts, uid)``."""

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

    # --- stan -----------------------------------------------------------

    @property
    def now(self) -> Time:
        return Time(self._now)

    @property
    def context(self) -> int | None:
        """Identyfikator węzła, w imieniu którego działa bieżące zdarzenie."""
        return self._context

    @property
    def executed_events(self) -> int:
        """Liczba wykonanych zdarzeń (bez anulowanych)."""
        return self._executed

    @property
    def queued_events(self) -> int:
        """Liczba zdarzeń w kolejce, razem z anulowanymi, lecz nieusuniętymi."""
        return len(self._events)

    def is_finished(self) -> bool:
        return self._stopped or self._events.is_empty()

    # --- planowanie -----------------------------------------------------

    def schedule(self, delay: Time, callback: Callable[..., Any], *args: Any) -> EventId:
        """Planuje wywołanie ``callback(*args)`` za ``delay``."""
        return self._insert(self._context, delay, callback, args)

    def schedule_now(self, callback: Callable[..., Any], *args: Any) -> EventId:
        """Planuje wywołanie w bieżącej chwili, po zdarzeniach już zaplanowanych."""
        return self._insert(self._context, Time(0), callback, args)

    def schedule_with_context(
        self, context: int, delay: Time, callback: Callable[..., Any], *args: Any
    ) -> EventId:
        """Planuje zdarzenie w imieniu innego węzła (np. odbiór ramki)."""
        return self._insert(context, delay, callback, args)

    def schedule_destroy(self, callback: Callable[..., Any], *args: Any) -> EventId:
        """Rejestruje akcję wykonywaną dopiero w ``destroy()``."""
        event = EventId(EventImpl(callback, args), self._now, self._take_uid(), None)
        self._destroy_events.append(event)
        return event

    def _insert(
        self, context: int | None, delay: Time, callback: Callable[..., Any], args: tuple
    ) -> EventId:
        if delay.ns < 0:
            raise ValueError("nie można planować zdarzeń w przeszłości")
        event = EventId(EventImpl(callback, args), self._now + delay.ns, self._take_uid(), context)
        self._events.insert(event)
        return event

    def _take_uid(self) -> int:
        uid = self._next_uid
        self._next_uid += 1
        return uid

    # --- zarządzanie zdarzeniami ----------------------------------------

    def is_expired(self, event: EventId) -> bool:
        """Czy zdarzenie już się wykonało, trwa albo zostało anulowane."""
        if event.impl.cancelled:
            return True
        if event in self._destroy_events:
            return False
        return event.key <= (self._now, self._current_uid)

    def cancel(self, event: EventId) -> None:
        """Oznacza zdarzenie jako anulowane, O(1). Zostaje ono w kolejce."""
        if not self.is_expired(event):
            event.impl.cancel()

    def remove(self, event: EventId) -> None:
        """Anuluje zdarzenie i od razu usuwa je z kolejki (wolniejsze niż ``cancel``)."""
        if self.is_expired(event):
            return
        event.impl.cancel()
        if event in self._destroy_events:
            self._destroy_events.remove(event)
        else:
            self._events.remove(event)

    def get_delay_left(self, event: EventId) -> Time:
        """Czas do wykonania zdarzenia. Dla wygasłego wynosi zero."""
        if self.is_expired(event):
            return Time(0)
        return Time(event.ts - self._now)

    def set_scheduler(self, scheduler: Scheduler) -> None:
        """Podmienia kolejkę i przenosi do niej oczekujące zdarzenia."""
        while not self._events.is_empty():
            scheduler.insert(self._events.remove_next())
        self._events = scheduler

    # --- wykonanie ------------------------------------------------------

    def run(self) -> None:
        """Wykonuje zdarzenia do opróżnienia kolejki lub wywołania ``stop()``."""
        if self._running:
            raise RuntimeError("symulator już działa")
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
        """Zatrzymuje pętlę: od razu albo (z argumentem) za ``delay``."""
        if delay is None:
            self._stopped = True
        else:
            self.schedule(delay, self.stop)

    def destroy(self) -> None:
        """Kończy symulację: wykonuje akcje końcowe i porzuca resztę zdarzeń."""
        while self._destroy_events:
            self._destroy_events.pop(0).impl.invoke()
        while not self._events.is_empty():
            self._events.remove_next().impl.cancel()

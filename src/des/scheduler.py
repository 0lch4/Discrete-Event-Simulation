"""Kolejki zdarzeń (odpowiednik hierarchii ``ns3::Scheduler``).

Silnik zna tylko interfejs ``Scheduler``, więc strukturę danych można wymienić
bez zmian w pozostałym kodzie (wzorzec Strategia).
"""

from __future__ import annotations

import heapq
from abc import ABC, abstractmethod
from bisect import bisect_left, insort

from des.event import EventId


class Scheduler(ABC):
    """Kolejka priorytetowa zdarzeń uporządkowana według ``(ts, uid)``."""

    @abstractmethod
    def insert(self, event: EventId) -> None:
        """Dodaje zdarzenie."""

    @abstractmethod
    def peek_next(self) -> EventId:
        """Zwraca najwcześniejsze zdarzenie bez usuwania."""

    @abstractmethod
    def remove_next(self) -> EventId:
        """Usuwa i zwraca najwcześniejsze zdarzenie."""

    @abstractmethod
    def remove(self, event: EventId) -> None:
        """Usuwa wskazane zdarzenie. Brak zdarzenia to ``KeyError``."""

    @abstractmethod
    def __len__(self) -> int:
        """Liczba zdarzeń w kolejce."""

    def is_empty(self) -> bool:
        return len(self) == 0


class HeapScheduler(Scheduler):
    """Kopiec binarny: wstawianie i pobieranie O(log n), usuwanie dowolnego O(n)."""

    def __init__(self) -> None:
        # Krotki porównuje kod w C, co jest szybsze niż EventId.__lt__.
        self._heap: list[tuple[int, int, EventId]] = []

    def insert(self, event: EventId) -> None:
        heapq.heappush(self._heap, (event.ts, event.uid, event))

    def peek_next(self) -> EventId:
        if not self._heap:
            raise IndexError("kolejka zdarzeń jest pusta")
        return self._heap[0][2]

    def remove_next(self) -> EventId:
        if not self._heap:
            raise IndexError("kolejka zdarzeń jest pusta")
        return heapq.heappop(self._heap)[2]

    def remove(self, event: EventId) -> None:
        try:
            self._heap.remove((event.ts, event.uid, event))
        except ValueError:
            raise KeyError(event) from None
        heapq.heapify(self._heap)

    def __len__(self) -> int:
        return len(self._heap)


class ListScheduler(Scheduler):
    """Lista posortowana: wstawianie O(n), usuwanie dowolnego z wyszukiwaniem O(log n)."""

    def __init__(self) -> None:
        self._events: list[EventId] = []

    def insert(self, event: EventId) -> None:
        insort(self._events, event)

    def peek_next(self) -> EventId:
        if not self._events:
            raise IndexError("kolejka zdarzeń jest pusta")
        return self._events[0]

    def remove_next(self) -> EventId:
        if not self._events:
            raise IndexError("kolejka zdarzeń jest pusta")
        return self._events.pop(0)

    def remove(self, event: EventId) -> None:
        index = bisect_left(self._events, event)
        if index == len(self._events) or self._events[index] is not event:
            raise KeyError(event)
        del self._events[index]

    def __len__(self) -> int:
        return len(self._events)

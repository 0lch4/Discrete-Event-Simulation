"""Event queues (counterpart of the ``ns3::Scheduler`` hierarchy).

The engine only knows the ``Scheduler`` interface, so the data structure can be
replaced without changing the rest of the code (the Strategy pattern).
"""

from __future__ import annotations

import heapq
from abc import ABC, abstractmethod
from bisect import bisect_left, insort

from des.event import EventId


class Scheduler(ABC):
    """A priority queue of events ordered by ``(ts, uid)``."""

    @abstractmethod
    def insert(self, event: EventId) -> None:
        """Adds an event."""

    @abstractmethod
    def peek_next(self) -> EventId:
        """Returns the earliest event without removing it."""

    @abstractmethod
    def remove_next(self) -> EventId:
        """Removes and returns the earliest event."""

    @abstractmethod
    def remove(self, event: EventId) -> None:
        """Removes the given event. A missing event raises ``KeyError``."""

    @abstractmethod
    def __len__(self) -> int:
        """The number of events in the queue."""

    def is_empty(self) -> bool:
        return len(self) == 0


class HeapScheduler(Scheduler):
    """Binary heap: insert and pop O(log n), removing an arbitrary event O(n)."""

    def __init__(self) -> None:
        # Tuples are compared in C, which is faster than EventId.__lt__.
        self._heap: list[tuple[int, int, EventId]] = []

    def insert(self, event: EventId) -> None:
        heapq.heappush(self._heap, (event.ts, event.uid, event))

    def peek_next(self) -> EventId:
        if not self._heap:
            raise IndexError("the event queue is empty")
        return self._heap[0][2]

    def remove_next(self) -> EventId:
        if not self._heap:
            raise IndexError("the event queue is empty")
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
    """Sorted list: insert O(n), finding an arbitrary event to remove O(log n)."""

    def __init__(self) -> None:
        self._events: list[EventId] = []

    def insert(self, event: EventId) -> None:
        insort(self._events, event)

    def peek_next(self) -> EventId:
        if not self._events:
            raise IndexError("the event queue is empty")
        return self._events[0]

    def remove_next(self) -> EventId:
        if not self._events:
            raise IndexError("the event queue is empty")
        return self._events.pop(0)

    def remove(self, event: EventId) -> None:
        index = bisect_left(self._events, event)
        if index == len(self._events) or self._events[index] is not event:
            raise KeyError(event)
        del self._events[index]

    def __len__(self) -> int:
        return len(self._events)

"""Node memory with priorities."""

from __future__ import annotations

from collections import OrderedDict

from des import SimObject, Simulator, TracedCallback, TracedValue
from marslink.bundle import Bundle, Priority


class PriorityBuffer(SimObject):
    """Memory with a limited capacity.

    A bundle stays in memory until the next node acknowledges it. When there is
    no room, a new bundle evicts waiting bundles of lower priority, starting with
    the least important and oldest ones.
    """

    def __init__(self, sim: Simulator, capacity: int) -> None:
        super().__init__(sim)
        self.capacity = capacity
        self.used = TracedValue(0)
        self.dropped = TracedCallback()
        self._waiting: dict[Priority, OrderedDict[int, Bundle]] = {
            priority: OrderedDict() for priority in Priority
        }
        self._in_flight: dict[int, Bundle] = {}

    def offer(self, bundle: Bundle) -> bool:
        """Tries to accept a bundle. Returns ``False`` when there is no room for it."""
        missing = self.used.value + bundle.size - self.capacity
        victims: list[Bundle] = []
        for priority in sorted(Priority, reverse=True):
            if priority <= bundle.priority:
                break
            for candidate in self._waiting[priority].values():
                if missing <= 0:
                    break
                victims.append(candidate)
                missing -= candidate.size
        if missing > 0:
            return False
        for victim in victims:
            self.release(victim.id)
            self.dropped(victim)
        self._waiting[bundle.priority][bundle.id] = bundle
        self.used.value += bundle.size
        return True

    def peek(self) -> Bundle | None:
        """The most important, and among equals the oldest, bundle waiting to be sent."""
        for priority in Priority:
            if self._waiting[priority]:
                return next(iter(self._waiting[priority].values()))
        return None

    def checkout(self, bundle: Bundle) -> None:
        """Marks the bundle as sent. It still takes up room."""
        self._in_flight[bundle.id] = self._waiting[bundle.priority].pop(bundle.id)

    def requeue(self, bundle: Bundle) -> None:
        """Puts an unacknowledged bundle back at the front of its class."""
        del self._in_flight[bundle.id]
        waiting = self._waiting[bundle.priority]
        waiting[bundle.id] = bundle
        waiting.move_to_end(bundle.id, last=False)

    def release(self, bundle_id: int) -> None:
        """Frees the room taken by a bundle. An unknown id is ignored."""
        for store in (self._in_flight, *self._waiting.values()):
            bundle = store.pop(bundle_id, None)
            if bundle is not None:
                self.used.value -= bundle.size

    def held_ids(self) -> set[int]:
        """The ids of all stored bundles."""
        return set(self._in_flight).union(*self._waiting.values())

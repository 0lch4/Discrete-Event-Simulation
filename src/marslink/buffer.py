"""Pamięć węzła z priorytetami."""

from __future__ import annotations

from collections import OrderedDict

from des import SimObject, Simulator, TracedCallback, TracedValue
from marslink.bundle import Bundle, Priority


class PriorityBuffer(SimObject):
    """Pamięć o ograniczonej pojemności.

    Paczka pozostaje w pamięci aż do potwierdzenia przez następny węzeł. Gdy
    brakuje miejsca, nowa paczka wypiera oczekujące paczki o niższym
    priorytecie, zaczynając od najmniej ważnych i najstarszych.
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
        """Próbuje przyjąć paczkę. Zwraca ``False``, gdy nie ma na nią miejsca."""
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
        """Najważniejsza, a wśród równych najstarsza paczka czekająca na wysłanie."""
        for priority in Priority:
            if self._waiting[priority]:
                return next(iter(self._waiting[priority].values()))
        return None

    def checkout(self, bundle: Bundle) -> None:
        """Oznacza paczkę jako wysłaną. Nadal zajmuje ona miejsce."""
        self._in_flight[bundle.id] = self._waiting[bundle.priority].pop(bundle.id)

    def requeue(self, bundle: Bundle) -> None:
        """Przywraca niepotwierdzoną paczkę na początek jej klasy."""
        del self._in_flight[bundle.id]
        waiting = self._waiting[bundle.priority]
        waiting[bundle.id] = bundle
        waiting.move_to_end(bundle.id, last=False)

    def release(self, bundle_id: int) -> None:
        """Zwalnia miejsce po paczce. Nieznany identyfikator jest ignorowany."""
        for store in (self._in_flight, *self._waiting.values()):
            bundle = store.pop(bundle_id, None)
            if bundle is not None:
                self.used.value -= bundle.size

    def held_ids(self) -> set[int]:
        """Identyfikatory wszystkich przechowywanych paczek."""
        return set(self._in_flight).union(*self._waiting.values())

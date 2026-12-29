"""Śledzenie (odpowiedniki ``ns3::TracedCallback`` i ``ns3::TracedValue``).

Model ogłasza, co się stało, i nie wie, kto słucha. Statystyki, logi i testy
podłączają się z zewnątrz (wzorzec Obserwator).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

V = TypeVar("V")


class TracedCallback:
    """Lista odbiorców wywoływanych w kolejności podłączenia."""

    __slots__ = ("_sinks",)

    def __init__(self) -> None:
        self._sinks: list[Callable[..., Any]] = []

    def connect(self, sink: Callable[..., Any]) -> None:
        self._sinks.append(sink)

    def disconnect(self, sink: Callable[..., Any]) -> None:
        self._sinks.remove(sink)

    def __call__(self, *args: Any) -> None:
        # Kopia pozwala odbiorcy odłączyć się w trakcie powiadamiania.
        for sink in tuple(self._sinks):
            sink(*args)

    def __len__(self) -> int:
        return len(self._sinks)


class TracedValue(Generic[V]):
    """Wartość, która przy zmianie powiadamia odbiorców ``(stara, nowa)``."""

    __slots__ = ("_value", "changed")

    def __init__(self, value: V) -> None:
        self._value = value
        self.changed = TracedCallback()

    @property
    def value(self) -> V:
        return self._value

    @value.setter
    def value(self, new: V) -> None:
        old = self._value
        if new != old:
            self._value = new
            self.changed(old, new)

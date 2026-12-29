"""Tracing (counterparts of ``ns3::TracedCallback`` and ``ns3::TracedValue``).

A model announces what happened and does not know who is listening. Statistics,
logs and tests connect from the outside (the Observer pattern).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

V = TypeVar("V")


class TracedCallback:
    """A list of sinks called in the order they were connected."""

    __slots__ = ("_sinks",)

    def __init__(self) -> None:
        self._sinks: list[Callable[..., Any]] = []

    def connect(self, sink: Callable[..., Any]) -> None:
        self._sinks.append(sink)

    def disconnect(self, sink: Callable[..., Any]) -> None:
        self._sinks.remove(sink)

    def __call__(self, *args: Any) -> None:
        # The copy lets a sink disconnect itself while being notified.
        for sink in tuple(self._sinks):
            sink(*args)

    def __len__(self) -> int:
        return len(self._sinks)


class TracedValue(Generic[V]):
    """A value that notifies its sinks with ``(old, new)`` when it changes."""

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

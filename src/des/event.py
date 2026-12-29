"""Zdarzenie i jego uchwyt (odpowiedniki ``ns3::EventImpl`` i ``ns3::EventId``)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class EventImpl:
    """Akcja do wykonania w przyszłości. Anulowana akcja nic nie robi."""

    __slots__ = ("_args", "_callback", "_cancelled")

    def __init__(self, callback: Callable[..., Any], args: tuple = ()) -> None:
        if not callable(callback):
            raise TypeError("zdarzenie wymaga obiektu wywoływalnego")
        self._callback = callback
        self._args = args
        self._cancelled = False

    @property
    def cancelled(self) -> bool:
        return self._cancelled

    def cancel(self) -> None:
        self._cancelled = True

    def invoke(self) -> None:
        if not self._cancelled:
            self._callback(*self._args)


class EventId:
    """Uchwyt zdarzenia: klucz porządkujący ``(ts, uid)``, kontekst i akcja.

    ``uid`` rośnie z każdym zaplanowanym zdarzeniem, więc zdarzenia o tym samym
    czasie wykonują się w kolejności planowania (FIFO).
    """

    __slots__ = ("context", "impl", "ts", "uid")

    def __init__(self, impl: EventImpl, ts: int, uid: int, context: int | None) -> None:
        self.impl = impl
        self.ts = ts
        self.uid = uid
        self.context = context

    @property
    def key(self) -> tuple[int, int]:
        return (self.ts, self.uid)

    def __lt__(self, other: EventId) -> bool:
        return self.key < other.key

    def __repr__(self) -> str:
        return f"EventId(ts={self.ts}, uid={self.uid}, context={self.context})"

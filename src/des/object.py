"""Obiekt bazowy modeli (odpowiednik ``ns3::Object``)."""

from __future__ import annotations

from typing import TypeVar

from des.simulator import Simulator

T = TypeVar("T", bound="SimObject")


class SimObject:
    """Obiekt z cyklem życia i agregacją.

    Agregacja łączy obiekty w jedną grupę, np. węzeł z buforem i nadajnikiem.
    Każdy członek grupy może odnaleźć pozostałych po typie, więc funkcje węzła
    rozszerza się bez dziedziczenia.
    """

    def __init__(self, sim: Simulator) -> None:
        self.sim = sim
        self._aggregates: list[SimObject] = [self]
        self._initialized = False
        self._disposed = False

    def aggregate(self, other: SimObject) -> None:
        """Łączy grupę tego obiektu z grupą ``other``."""
        if other in self._aggregates:
            raise ValueError("obiekty są już połączone")
        own_types = {type(member) for member in self._aggregates}
        for member in other._aggregates:
            if type(member) in own_types:
                raise ValueError(f"grupa ma już obiekt typu {type(member).__name__}")
        merged = self._aggregates + other._aggregates
        for member in merged:
            member._aggregates = merged

    def get_object(self, kind: type[T]) -> T | None:
        """Zwraca członka grupy o podanym typie albo ``None``."""
        for member in self._aggregates:
            if isinstance(member, kind):
                return member
        return None

    def initialize(self) -> None:
        """Inicjalizuje całą grupę. Każdy obiekt dokładnie raz."""
        for member in list(self._aggregates):
            if not member._initialized:
                member._initialized = True
                member.do_initialize()

    def dispose(self) -> None:
        """Zwalnia całą grupę. Każdy obiekt dokładnie raz."""
        for member in list(self._aggregates):
            if not member._disposed:
                member._disposed = True
                member.do_dispose()

    def do_initialize(self) -> None:
        """Punkt rozszerzenia dla klas pochodnych."""

    def do_dispose(self) -> None:
        """Punkt rozszerzenia dla klas pochodnych."""

"""Base object of models (counterpart of ``ns3::Object``)."""

from __future__ import annotations

from typing import TypeVar

from des.simulator import Simulator

T = TypeVar("T", bound="SimObject")


class SimObject:
    """An object with a life cycle and aggregation.

    Aggregation joins objects into one group, e.g. a node with a buffer and a
    transmitter. Every member of the group can find the others by type, so node
    features are added without inheritance.
    """

    def __init__(self, sim: Simulator) -> None:
        self.sim = sim
        self._aggregates: list[SimObject] = [self]
        self._initialized = False
        self._disposed = False

    def aggregate(self, other: SimObject) -> None:
        """Merges the group of this object with the group of ``other``."""
        if other in self._aggregates:
            raise ValueError("the objects are already aggregated")
        own_types = {type(member) for member in self._aggregates}
        for member in other._aggregates:
            if type(member) in own_types:
                raise ValueError(f"the group already has an object of type {type(member).__name__}")
        merged = self._aggregates + other._aggregates
        for member in merged:
            member._aggregates = merged

    def get_object(self, kind: type[T]) -> T | None:
        """Returns the group member of the given type or ``None``."""
        for member in self._aggregates:
            if isinstance(member, kind):
                return member
        return None

    def initialize(self) -> None:
        """Initializes the whole group, every object exactly once."""
        for member in list(self._aggregates):
            if not member._initialized:
                member._initialized = True
                member.do_initialize()

    def dispose(self) -> None:
        """Disposes of the whole group, every object exactly once."""
        for member in list(self._aggregates):
            if not member._disposed:
                member._disposed = True
                member.do_dispose()

    def do_initialize(self) -> None:
        """Extension point for subclasses."""

    def do_dispose(self) -> None:
        """Extension point for subclasses."""

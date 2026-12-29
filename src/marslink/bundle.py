"""Data units sent over the network."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from des import Time


class Priority(IntEnum):
    """Data class. A smaller number means more important data."""

    ALARM = 0
    TELEMETRY = 1
    SCIENCE = 2


@dataclass(frozen=True)
class Bundle:
    """A bundle of user data created by the rover."""

    id: int
    priority: Priority
    size: int
    created: Time


@dataclass(frozen=True)
class Ack:
    """An acknowledgement that custody of a bundle was taken over."""

    bundle_id: int
    size: int = 32

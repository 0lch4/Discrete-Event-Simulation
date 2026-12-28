"""Jednostki danych przesyłane w sieci."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from des import Time


class Priority(IntEnum):
    """Klasa danych. Mniejsza liczba oznacza ważniejsze dane."""

    ALARM = 0
    TELEMETRY = 1
    SCIENCE = 2


@dataclass(frozen=True)
class Bundle:
    """Paczka danych użytkowych utworzona przez łazik."""

    id: int
    priority: Priority
    size: int
    created: Time


@dataclass(frozen=True)
class Ack:
    """Potwierdzenie przejęcia odpowiedzialności za paczkę."""

    bundle_id: int
    size: int = 32

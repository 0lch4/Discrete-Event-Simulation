"""Liczby losowe (odpowiedniki ``RngSeedManager`` i ``RandomVariableStream``).

Każda zmienna losowa ma własny strumień wyznaczony przez ``(seed, run, stream)``.
Nowa zmienna w modelu nie zaburza więc wartości pozostałych, a zmiana ``run``
daje niezależne powtórzenie eksperymentu.
"""

from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from collections.abc import Iterable


class RngSeedManager:
    """Przydziela strumienie i pilnuje powtarzalności eksperymentu."""

    def __init__(self, seed: int = 1, run: int = 1) -> None:
        self.seed = seed
        self.run = run
        self._next_stream = 0

    def next_generator(self) -> random.Random:
        """Zwraca generator dla kolejnego wolnego strumienia."""
        stream = self._next_stream
        self._next_stream += 1
        # Ziarno tekstowe jest haszowane SHA-512, czyli identycznie w każdym procesie.
        return random.Random(f"{self.seed}/{self.run}/{stream}")


class RandomVariableStream(ABC):
    """Źródło kolejnych wartości zmiennej losowej."""

    @abstractmethod
    def get_value(self) -> float:
        """Zwraca następną wartość."""

    def get_integer(self) -> int:
        """Zwraca następną wartość uciętą do liczby całkowitej."""
        return int(self.get_value())


class ConstantRandomVariable(RandomVariableStream):
    """Zawsze ta sama wartość."""

    def __init__(self, value: float) -> None:
        self._value = value

    def get_value(self) -> float:
        return self._value


class DeterministicRandomVariable(RandomVariableStream):
    """Podany ciąg wartości, powtarzany cyklicznie. Przydatny w testach."""

    def __init__(self, values: Iterable[float]) -> None:
        self._values = tuple(values)
        if not self._values:
            raise ValueError("ciąg wartości nie może być pusty")
        self._index = 0

    def get_value(self) -> float:
        value = self._values[self._index]
        self._index = (self._index + 1) % len(self._values)
        return value


class UniformRandomVariable(RandomVariableStream):
    """Rozkład jednostajny na przedziale ``[low, high)``."""

    def __init__(self, rng: RngSeedManager, low: float = 0.0, high: float = 1.0) -> None:
        if low > high:
            raise ValueError("low nie może być większe od high")
        self._random = rng.next_generator()
        self._low = low
        self._high = high

    def get_value(self) -> float:
        return self._low + (self._high - self._low) * self._random.random()


class ExponentialRandomVariable(RandomVariableStream):
    """Rozkład wykładniczy o zadanej średniej (odstępy w procesie Poissona)."""

    def __init__(self, rng: RngSeedManager, mean: float) -> None:
        if mean <= 0:
            raise ValueError("średnia musi być dodatnia")
        self._random = rng.next_generator()
        self._mean = mean

    def get_value(self) -> float:
        return -self._mean * math.log(1.0 - self._random.random())

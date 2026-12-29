"""Random numbers (counterparts of ``RngSeedManager`` and ``RandomVariableStream``).

Every random variable has its own stream determined by ``(seed, run, stream)``.
A new variable in a model therefore does not disturb the values of the others,
and changing ``run`` gives an independent replication of the experiment.
"""

from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from collections.abc import Iterable


class RngSeedManager:
    """Assigns streams and keeps the experiment reproducible."""

    def __init__(self, seed: int = 1, run: int = 1) -> None:
        self.seed = seed
        self.run = run
        self._next_stream = 0

    def next_generator(self) -> random.Random:
        """Returns a generator for the next free stream."""
        stream = self._next_stream
        self._next_stream += 1
        # A string seed is hashed with SHA-512, so it is identical in every process.
        return random.Random(f"{self.seed}/{self.run}/{stream}")


class RandomVariableStream(ABC):
    """A source of successive values of a random variable."""

    @abstractmethod
    def get_value(self) -> float:
        """Returns the next value."""

    def get_integer(self) -> int:
        """Returns the next value truncated to an integer."""
        return int(self.get_value())


class ConstantRandomVariable(RandomVariableStream):
    """Always the same value."""

    def __init__(self, value: float) -> None:
        self._value = value

    def get_value(self) -> float:
        return self._value


class DeterministicRandomVariable(RandomVariableStream):
    """A given sequence of values, repeated cyclically. Useful in tests."""

    def __init__(self, values: Iterable[float]) -> None:
        self._values = tuple(values)
        if not self._values:
            raise ValueError("the sequence of values must not be empty")
        self._index = 0

    def get_value(self) -> float:
        value = self._values[self._index]
        self._index = (self._index + 1) % len(self._values)
        return value


class UniformRandomVariable(RandomVariableStream):
    """Uniform distribution on the interval ``[low, high)``."""

    def __init__(self, rng: RngSeedManager, low: float = 0.0, high: float = 1.0) -> None:
        if low > high:
            raise ValueError("low must not be greater than high")
        self._random = rng.next_generator()
        self._low = low
        self._high = high

    def get_value(self) -> float:
        return self._low + (self._high - self._low) * self._random.random()


class ExponentialRandomVariable(RandomVariableStream):
    """Exponential distribution with a given mean (gaps in a Poisson process)."""

    def __init__(self, rng: RngSeedManager, mean: float) -> None:
        if mean <= 0:
            raise ValueError("the mean must be positive")
        self._random = rng.next_generator()
        self._mean = mean

    def get_value(self) -> float:
        return -self._mean * math.log(1.0 - self._random.random())

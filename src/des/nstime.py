"""Simulation time (counterpart of ``ns3::Time``).

Time is an integer number of nanoseconds. Adding many small intervals therefore
does not accumulate rounding errors, as it would with ``float``.
"""

from __future__ import annotations

import re
from functools import total_ordering

_UNITS_NS = {
    "ns": 1,
    "us": 1_000,
    "ms": 1_000_000,
    "s": 1_000_000_000,
    "min": 60 * 1_000_000_000,
    "h": 3_600 * 1_000_000_000,
}
_TIME_PATTERN = re.compile(r"\s*([+-]?\d+(?:\.\d+)?)\s*(ns|us|ms|s|min|h)\s*")


@total_ordering
class Time:
    """An immutable point or interval in time with 1 ns resolution."""

    __slots__ = ("_ns",)

    def __init__(self, ns: int = 0) -> None:
        if not isinstance(ns, int):
            raise TypeError("Time takes an integer number of nanoseconds")
        self._ns = ns

    @classmethod
    def of(cls, value: float, unit: str) -> Time:
        """Creates a time from a value and a unit, e.g. ``Time.of(1.5, "ms")``."""
        if unit not in _UNITS_NS:
            raise ValueError(f"unknown time unit: {unit!r}")
        return cls(round(value * _UNITS_NS[unit]))

    @classmethod
    def parse(cls, text: str) -> Time:
        """Creates a time from a string, e.g. ``"12.5min"``."""
        match = _TIME_PATTERN.fullmatch(text)
        if match is None:
            raise ValueError(f"invalid time string: {text!r}")
        return cls.of(float(match[1]), match[2])

    @property
    def ns(self) -> int:
        return self._ns

    def to(self, unit: str) -> float:
        """Returns the value converted to the given unit."""
        if unit not in _UNITS_NS:
            raise ValueError(f"unknown time unit: {unit!r}")
        return self._ns / _UNITS_NS[unit]

    def __add__(self, other: Time) -> Time:
        if not isinstance(other, Time):
            return NotImplemented
        return Time(self._ns + other._ns)

    def __sub__(self, other: Time) -> Time:
        if not isinstance(other, Time):
            return NotImplemented
        return Time(self._ns - other._ns)

    def __neg__(self) -> Time:
        return Time(-self._ns)

    def __mul__(self, factor: float) -> Time:
        if not isinstance(factor, (int, float)):
            return NotImplemented
        return Time(round(self._ns * factor))

    __rmul__ = __mul__

    def __truediv__(self, other: Time) -> float:
        """The ratio of two time intervals (a dimensionless number)."""
        if not isinstance(other, Time):
            return NotImplemented
        return self._ns / other._ns

    def __mod__(self, other: Time) -> Time:
        if not isinstance(other, Time):
            return NotImplemented
        return Time(self._ns % other._ns)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Time):
            return NotImplemented
        return self._ns == other._ns

    def __lt__(self, other: Time) -> bool:
        if not isinstance(other, Time):
            return NotImplemented
        return self._ns < other._ns

    def __hash__(self) -> int:
        return hash(self._ns)

    def __bool__(self) -> bool:
        return self._ns != 0

    def __repr__(self) -> str:
        return f"Time({self._ns})"

    def __str__(self) -> str:
        return f"{self.to('s'):g}s"


def nanoseconds(value: float) -> Time:
    return Time.of(value, "ns")


def microseconds(value: float) -> Time:
    return Time.of(value, "us")


def milliseconds(value: float) -> Time:
    return Time.of(value, "ms")


def seconds(value: float) -> Time:
    return Time.of(value, "s")


def minutes(value: float) -> Time:
    return Time.of(value, "min")


def hours(value: float) -> Time:
    return Time.of(value, "h")

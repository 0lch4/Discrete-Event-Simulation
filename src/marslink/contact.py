"""Contact plan: when two nodes can see each other."""

from __future__ import annotations

from des import Time

_ZERO = Time(0)


class ContactPlan:
    """Contact windows repeated every ``period``, each ``duration`` long.

    The windows start at ``offset + k * period`` for every integer ``k``.
    """

    def __init__(self, period: Time, duration: Time, offset: Time = _ZERO) -> None:
        if not _ZERO < duration <= period:
            raise ValueError("the window must be positive and not longer than the period")
        self.period = period
        self.duration = duration
        self.offset = offset

    def is_open(self, at: Time) -> bool:
        return (at - self.offset) % self.period < self.duration

    def next_fit(self, at: Time, length: Time) -> Time:
        """The earliest time from ``at`` at which a transmission fits in a window."""
        if length > self.duration:
            raise ValueError("the transmission is longer than the contact window")
        phase = (at - self.offset) % self.period
        if phase + length <= self.duration:
            return at
        return at - phase + self.period

    def shifted(self, delta: Time) -> ContactPlan:
        """The same plan shifted in time."""
        return ContactPlan(self.period, self.duration, self.offset + delta)

"""Plan kontaktów: kiedy dwa węzły się widzą."""

from __future__ import annotations

from des import Time

_ZERO = Time(0)


class ContactPlan:
    """Okna łączności powtarzane co ``period``, każde o długości ``duration``.

    Okna trwają od ``offset + k * period`` dla każdego całkowitego ``k``.
    """

    def __init__(self, period: Time, duration: Time, offset: Time = _ZERO) -> None:
        if not _ZERO < duration <= period:
            raise ValueError("okno musi być dodatnie i nie dłuższe niż okres")
        self.period = period
        self.duration = duration
        self.offset = offset

    def is_open(self, at: Time) -> bool:
        return (at - self.offset) % self.period < self.duration

    def next_fit(self, at: Time, length: Time) -> Time:
        """Najwcześniejsza chwila od ``at``, w której nadawanie zmieści się w oknie."""
        if length > self.duration:
            raise ValueError("transmisja jest dłuższa niż okno łączności")
        phase = (at - self.offset) % self.period
        if phase + length <= self.duration:
            return at
        return at - phase + self.period

    def shifted(self, delta: Time) -> ContactPlan:
        """Ten sam plan przesunięty w czasie."""
        return ContactPlan(self.period, self.duration, self.offset + delta)

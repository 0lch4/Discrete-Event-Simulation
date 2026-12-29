"""A one-way radio link."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Sequence

from des import RandomVariableStream, SimObject, Simulator, Time, TracedCallback, seconds
from marslink.bundle import Ack, Bundle
from marslink.contact import ContactPlan

Frame = Bundle | Ack


class Link(SimObject):
    """A link with a finite data rate, a delay, contact windows and losses.

    It sends one frame at a time. A frame is lost at random with probability
    ``loss``, or always when it arrives during an outage from ``outages``.
    """

    def __init__(
        self,
        sim: Simulator,
        rate_bps: float,
        delay: Time,
        plan: ContactPlan,
        rng: RandomVariableStream,
        loss: float = 0.0,
        outages: Sequence[tuple[Time, Time]] = (),
    ) -> None:
        super().__init__(sim)
        if not 0 <= loss <= 1:
            raise ValueError("the loss probability must be in 0..1")
        self.rate_bps = rate_bps
        self.delay = delay
        self.plan = plan
        self.sent = TracedCallback()
        self.lost = TracedCallback()
        self.received = TracedCallback()
        self.idle = TracedCallback()
        self._rng = rng
        self._loss = loss
        self._outages = tuple(outages)
        self._queue: deque[Frame] = deque()
        self._busy = False

    def tx_time(self, size: int) -> Time:
        return seconds(size * 8 / self.rate_bps)

    def next_start(self, size: int, at: Time) -> Time:
        """The earliest possible start of sending a frame of the given size."""
        return self.plan.next_fit(at, self.tx_time(size))

    @property
    def is_idle(self) -> bool:
        return not self._busy

    def send(self, frame: Frame) -> None:
        """Queues a frame. Sending starts when the window allows it."""
        self._queue.append(frame)
        if not self._busy:
            self._start_next()

    def _start_next(self) -> None:
        self._busy = True
        frame = self._queue.popleft()
        wait = self.next_start(frame.size, self.sim.now) - self.sim.now
        self.sim.schedule(wait, self._transmit, frame)

    def _transmit(self, frame: Frame) -> None:
        self.sent(frame)
        tx_time = self.tx_time(frame.size)
        self.sim.schedule(tx_time + self.delay, self._arrive, frame)
        self.sim.schedule(tx_time, self._finish)

    def _finish(self) -> None:
        self._busy = False
        if self._queue:
            self._start_next()
        else:
            self.idle()

    def _arrive(self, frame: Frame) -> None:
        now = self.sim.now
        jammed = any(start <= now < end for start, end in self._outages)
        if jammed or self._rng.get_value() < self._loss:
            self.lost(frame)
        else:
            self.received(frame)

    def connect_receiver(self, receiver: Callable[[Frame], None]) -> None:
        self.received.connect(receiver)

"""Reliable bundle transfer between neighbouring nodes.

A selective-repeat protocol. The sender knows the contact plan, so the
retransmission timer accounts for gaps in connectivity (similar to LTP, RFC 5326).
"""

from __future__ import annotations

from collections.abc import Callable

from des import EventId, SimObject, Simulator, Time, Timer, TracedCallback
from marslink.buffer import PriorityBuffer
from marslink.bundle import Ack, Bundle
from marslink.link import Link


class ArqSender(SimObject):
    """Sends bundles from the buffer and resends those not acknowledged in time."""

    def __init__(
        self,
        sim: Simulator,
        buffer: PriorityBuffer,
        link: Link,
        ack_link: Link,
        window: int,
        margin: Time,
    ) -> None:
        super().__init__(sim)
        if window < 1:
            raise ValueError("the send window must hold at least 1 bundle")
        self.timed_out = TracedCallback()
        self._buffer = buffer
        self._link = link
        self._ack_link = ack_link
        self._window = window
        self._margin = margin
        self._timers: dict[int, Timer] = {}
        self._wakeup: EventId | None = None
        link.idle.connect(self.pump)
        ack_link.connect_receiver(self._on_ack)

    @property
    def outstanding(self) -> int:
        """The number of bundles sent and not yet acknowledged."""
        return len(self._timers)

    def pump(self) -> None:
        """Sends the next bundle if the link, the window and the plan allow it."""
        bundle = self._buffer.peek()
        if bundle is None or not self._link.is_idle or self.outstanding >= self._window:
            return
        now = self.sim.now
        start = self._link.next_start(bundle.size, now)
        if start > now:
            # The bundle waits in the buffer so that a more urgent one can still overtake it.
            if self._wakeup is not None:
                self.sim.cancel(self._wakeup)
            self._wakeup = self.sim.schedule(start - now, self.pump)
            return
        self._buffer.checkout(bundle)
        timer = Timer(self.sim, self._on_timeout, bundle)
        timer.schedule(self._ack_deadline(bundle) - now)
        self._timers[bundle.id] = timer
        self._link.send(bundle)

    def _ack_deadline(self, bundle: Bundle) -> Time:
        arrival = self.sim.now + self._link.tx_time(bundle.size) + self._link.delay
        ack = Ack(bundle.id)
        ack_start = self._ack_link.next_start(ack.size, arrival)
        return ack_start + self._ack_link.tx_time(ack.size) + self._ack_link.delay + self._margin

    def _on_ack(self, ack: Ack) -> None:
        timer = self._timers.pop(ack.bundle_id, None)
        if timer is not None:
            timer.cancel()
        self._buffer.release(ack.bundle_id)
        self.pump()

    def _on_timeout(self, bundle: Bundle) -> None:
        del self._timers[bundle.id]
        self._buffer.requeue(bundle)
        self.timed_out(bundle)
        self.pump()


class ArqReceiver(SimObject):
    """Acknowledges bundles and forwards each of them only once."""

    def __init__(
        self, sim: Simulator, link: Link, ack_link: Link, accept: Callable[[Bundle], bool]
    ) -> None:
        super().__init__(sim)
        self.duplicate = TracedCallback()
        self._ack_link = ack_link
        self._accept = accept
        self._seen: set[int] = set()
        link.connect_receiver(self._on_bundle)

    def _on_bundle(self, bundle: Bundle) -> None:
        if bundle.id in self._seen:
            self.duplicate(bundle)
        elif self._accept(bundle):
            self._seen.add(bundle.id)
        else:
            return  # No room: without an acknowledgement the sender keeps the bundle.
        self._ack_link.send(Ack(bundle.id))

"""Przykład użycia silnika: kolejka M/M/1 porównana ze wzorem teoretycznym."""

from __future__ import annotations

from collections import deque

from des import ExponentialRandomVariable, RngSeedManager, Simulator, Time, seconds


class MM1Queue:
    """Jedno stanowisko obsługi, wejście Poissona, wykładniczy czas obsługi."""

    def __init__(
        self, sim: Simulator, rng: RngSeedManager, arrival_rate: float, service_rate: float
    ):
        self.sim = sim
        self._interarrival = ExponentialRandomVariable(rng, 1 / arrival_rate)
        self._service = ExponentialRandomVariable(rng, 1 / service_rate)
        self._waiting: deque[Time] = deque()
        self._total_time = 0.0
        self.served = 0

    def start(self) -> None:
        self.sim.schedule(seconds(self._interarrival.get_value()), self._arrive)

    def _arrive(self) -> None:
        self._waiting.append(self.sim.now)
        if len(self._waiting) == 1:
            self._serve()
        self.start()

    def _serve(self) -> None:
        self.sim.schedule(seconds(self._service.get_value()), self._depart)

    def _depart(self) -> None:
        self._total_time += (self.sim.now - self._waiting.popleft()).to("s")
        self.served += 1
        if self._waiting:
            self._serve()

    @property
    def mean_time_in_system(self) -> float:
        return self._total_time / self.served


def simulate(arrival_rate: float, service_rate: float, duration: Time, run: int = 1) -> MM1Queue:
    sim = Simulator()
    queue = MM1Queue(sim, RngSeedManager(run=run), arrival_rate, service_rate)
    queue.start()
    sim.stop(duration)
    sim.run()
    return queue


if __name__ == "__main__":
    result = simulate(arrival_rate=8, service_rate=10, duration=seconds(20_000))
    print(f"obsłużono klientów:   {result.served}")
    print(f"średni czas pobytu:   {result.mean_time_in_system:.4f} s")
    print(f"teoria 1/(mu-lambda): {1 / (10 - 8):.4f} s")

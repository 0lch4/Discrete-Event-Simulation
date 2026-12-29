"""Tests of the MarsLink scenario components."""

import pytest

from des import DeterministicRandomVariable, Simulator, Time, seconds
from marslink.arq import ArqReceiver, ArqSender
from marslink.buffer import PriorityBuffer
from marslink.bundle import Ack, Bundle, Priority
from marslink.contact import ContactPlan
from marslink.link import Link

ALWAYS = ContactPlan(seconds(1000), seconds(1000))


@pytest.fixture
def sim():
    return Simulator()


def bundle(number, priority=Priority.SCIENCE, size=100):
    return Bundle(number, priority, size, Time(0))


def link(sim, losses=(1.0,), **options):
    settings = {"rate_bps": 800, "delay": seconds(10), "plan": ALWAYS, "loss": 0.5} | options
    return Link(sim, rng=DeterministicRandomVariable(losses), **settings)


# --- contact plan -----------------------------------------------------------


@pytest.mark.parametrize(
    ("at", "is_open"), [(19, False), (20, True), (49, True), (50, False), (120, True)]
)
def test_contact_window_boundaries(at, is_open):
    assert ContactPlan(Time(100), Time(30), Time(20)).is_open(Time(at)) is is_open


@pytest.mark.parametrize(
    ("at", "start"), [(0, 20), (20, 20), (40, 40), (41, 120), (60, 120), (125, 125)]
)
def test_transmission_must_fit_in_one_window(at, start):
    plan = ContactPlan(Time(100), Time(30), Time(20))
    assert plan.next_fit(Time(at), Time(10)) == Time(start)


def test_contact_plan_validation_and_shift():
    plan = ContactPlan(Time(100), Time(30))
    assert plan.shifted(Time(-10)).is_open(Time(95))
    with pytest.raises(ValueError):
        plan.next_fit(Time(0), Time(31))
    for duration in (0, 101):
        with pytest.raises(ValueError):
            ContactPlan(Time(100), Time(duration))


# --- buffer -----------------------------------------------------------------


def test_buffer_serves_most_important_then_oldest(sim):
    buffer = PriorityBuffer(sim, 1000)
    for item in (bundle(1), bundle(2), bundle(3, Priority.ALARM)):
        assert buffer.offer(item)
    order = []
    while (item := buffer.peek()) is not None:
        order.append(item.id)
        buffer.checkout(item)
    assert order == [3, 1, 2]
    assert buffer.used.value == 300


def test_buffer_evicts_oldest_of_the_least_important(sim):
    dropped = []
    buffer = PriorityBuffer(sim, 300)
    buffer.dropped.connect(lambda item: dropped.append(item.id))
    for item in (bundle(1, Priority.TELEMETRY), bundle(2), bundle(3)):
        buffer.offer(item)
    assert buffer.offer(bundle(4, Priority.ALARM))
    assert dropped == [2]
    assert buffer.held_ids() == {1, 3, 4}


def test_buffer_rejects_without_evicting_when_room_cannot_be_made(sim):
    buffer = PriorityBuffer(sim, 200)
    buffer.offer(bundle(1, Priority.ALARM))
    buffer.offer(bundle(2))
    assert not buffer.offer(bundle(3))
    assert not buffer.offer(bundle(4, Priority.TELEMETRY, size=150))
    assert buffer.held_ids() == {1, 2}


def test_buffer_never_evicts_bundles_in_flight(sim):
    buffer = PriorityBuffer(sim, 100)
    buffer.offer(bundle(1))
    buffer.checkout(bundle(1))
    assert not buffer.offer(bundle(2, Priority.ALARM))


def test_requeued_bundle_goes_to_the_front(sim):
    buffer = PriorityBuffer(sim, 300)
    buffer.offer(bundle(1))
    buffer.offer(bundle(2))
    buffer.checkout(bundle(1))
    buffer.requeue(bundle(1))
    assert buffer.peek().id == 1
    buffer.release(1)
    buffer.release(99)
    assert buffer.used.value == 100


# --- link -------------------------------------------------------------------


def test_link_serializes_frames_and_adds_delay(sim):
    arrivals = []
    radio = link(sim)
    radio.connect_receiver(lambda frame: arrivals.append((frame.id, sim.now)))
    radio.send(bundle(1))
    radio.send(bundle(2))
    sim.run()
    assert arrivals == [(1, seconds(11)), (2, seconds(12))]


def test_link_waits_for_contact_window(sim):
    starts = []
    radio = link(sim, plan=ContactPlan(seconds(100), seconds(10), seconds(50)))
    radio.sent.connect(lambda _: starts.append(sim.now))
    radio.send(bundle(1))
    sim.run()
    assert starts == [seconds(50)]


def test_link_loses_frames_at_random_and_during_outages(sim):
    lost, received = [], []
    radio = link(sim, losses=(0.4, 0.5, 0.9), outages=[(seconds(13), seconds(14))])
    radio.lost.connect(lambda frame: lost.append(frame.id))
    radio.connect_receiver(lambda frame: received.append(frame.id))
    for number in (1, 2, 3, 4):
        radio.send(bundle(number))
    sim.run()
    assert (lost, received) == ([1, 3], [2, 4])


def test_link_rejects_impossible_probability(sim):
    with pytest.raises(ValueError):
        link(sim, loss=1.5)


# --- protocol ---------------------------------------------------------------


def arq_pair(sim, data_losses, ack_losses=(1.0,), window=10, accept=lambda _: True):
    buffer = PriorityBuffer(sim, 10_000)
    data, acks = link(sim, data_losses), link(sim, ack_losses)
    sender = ArqSender(sim, buffer, data, acks, window, seconds(1))
    receiver = ArqReceiver(sim, data, acks, accept)
    return buffer, sender, receiver, data


def test_lost_bundle_is_retransmitted(sim):
    delivered = []
    buffer, sender, _, _ = arq_pair(
        sim, data_losses=(0.0, 1.0), accept=lambda b: delivered.append(b.id) or True
    )
    buffer.offer(bundle(1))
    sender.pump()
    assert sender.outstanding == 1
    sim.run()
    assert delivered == [1]
    assert sender.outstanding == 0
    assert buffer.held_ids() == set()


def test_lost_ack_causes_duplicate_that_is_filtered_out(sim):
    delivered, duplicates = [], []
    buffer, sender, receiver, _ = arq_pair(
        sim, (1.0,), ack_losses=(0.0, 1.0), accept=lambda b: delivered.append(b.id) or True
    )
    receiver.duplicate.connect(lambda b: duplicates.append(b.id))
    buffer.offer(bundle(1))
    sender.pump()
    sim.run()
    assert (delivered, duplicates) == ([1], [1])


def test_rejected_bundle_stays_with_the_sender(sim):
    answers = iter([False, True])
    buffer, sender, _, _ = arq_pair(sim, (1.0,), accept=lambda _: next(answers))
    buffer.offer(bundle(1))
    sender.pump()
    sim.schedule(seconds(15), lambda: buffer.held_ids() == {1} or pytest.fail("bundle lost"))
    sim.run()
    assert buffer.held_ids() == set()


def test_window_limits_unacknowledged_bundles(sim):
    peak = []
    buffer, sender, _, data = arq_pair(sim, (1.0,), window=2)
    data.sent.connect(lambda _: peak.append(sender.outstanding))
    for number in range(5):
        buffer.offer(bundle(number))
    sender.pump()
    sim.run()
    assert max(peak) == 2
    assert buffer.held_ids() == set()


def test_window_must_be_positive(sim):
    with pytest.raises(ValueError):
        arq_pair(sim, (1.0,), window=0)


def test_ack_is_small():
    assert Ack(1).size == 32

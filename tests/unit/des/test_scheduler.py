"""The shared Scheduler interface contract, checked for both implementations."""

import random

import pytest

from des.event import EventId, EventImpl
from des.scheduler import HeapScheduler, ListScheduler


@pytest.fixture(params=[HeapScheduler, ListScheduler])
def scheduler(request):
    return request.param()


def event(ts, uid):
    return EventId(EventImpl(lambda: None), ts, uid, None)


def drain(scheduler):
    keys = []
    while not scheduler.is_empty():
        keys.append(scheduler.remove_next().key)
    return keys


def test_new_scheduler_is_empty(scheduler):
    assert scheduler.is_empty()
    assert len(scheduler) == 0


def test_events_leave_in_time_then_uid_order(scheduler):
    keys = [(3, 1), (1, 5), (2, 3), (1, 2), (3, 0)]
    for key in keys:
        scheduler.insert(event(*key))
    assert len(scheduler) == 5
    assert drain(scheduler) == sorted(keys)


def test_peek_does_not_remove(scheduler):
    first = event(1, 1)
    scheduler.insert(event(2, 2))
    scheduler.insert(first)
    assert scheduler.peek_next() is first
    assert len(scheduler) == 2


@pytest.mark.parametrize("method", ["peek_next", "remove_next"])
def test_reading_empty_scheduler_fails(scheduler, method):
    with pytest.raises(IndexError):
        getattr(scheduler, method)()


@pytest.mark.parametrize("victim", range(7))
def test_remove_keeps_order_of_the_rest(scheduler, victim):
    events = [event(ts, uid) for uid, ts in enumerate([4, 1, 3, 1, 5, 9, 2])]
    for item in events:
        scheduler.insert(item)
    scheduler.remove(events[victim])
    expected = sorted(e.key for e in events if e is not events[victim])
    assert drain(scheduler) == expected


@pytest.mark.parametrize("missing", [(1, 1), (9, 9)])
def test_removing_unknown_event_fails(scheduler, missing):
    scheduler.insert(event(1, 1))
    with pytest.raises(KeyError):
        scheduler.remove(event(*missing))
    assert len(scheduler) == 1


def test_order_survives_many_removals_from_a_large_queue(scheduler):
    rng = random.Random(1)
    events = [event(rng.randrange(100), uid) for uid in range(200)]
    for item in events:
        scheduler.insert(item)
    for victim in rng.sample(events, 100):
        scheduler.remove(victim)
        events.remove(victim)
    assert drain(scheduler) == sorted(e.key for e in events)

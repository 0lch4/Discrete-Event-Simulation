import pytest

from des.event import EventId, EventImpl


def test_invoke_calls_callback_with_arguments():
    calls = []
    EventImpl(lambda *args: calls.append(args), (1, "a")).invoke()
    assert calls == [(1, "a")]


def test_arguments_are_optional():
    calls = []
    EventImpl(lambda: calls.append("ok")).invoke()
    assert calls == ["ok"]


def test_cancelled_event_does_nothing():
    calls = []
    event = EventImpl(calls.append, (1,))
    assert not event.cancelled
    event.cancel()
    event.invoke()
    assert event.cancelled
    assert calls == []


def test_callback_must_be_callable():
    with pytest.raises(TypeError):
        EventImpl("to nie jest funkcja")


def make(ts, uid, context=None):
    return EventId(EventImpl(lambda: None), ts, uid, context)


def test_earlier_event_goes_first():
    assert make(1, 9) < make(2, 1)
    assert not make(2, 1) < make(1, 9)


def test_uid_breaks_ties():
    assert make(1, 1) < make(1, 2)
    assert not make(1, 1) < make(1, 1)


def test_event_id_exposes_key_and_context():
    event = make(5, 6, context=7)
    assert event.key == (5, 6)
    assert repr(event) == "EventId(ts=5, uid=6, context=7)"

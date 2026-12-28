import pytest

from des.trace import TracedCallback, TracedValue


def test_sinks_are_called_in_connection_order():
    log = []
    trace = TracedCallback()
    trace.connect(lambda x: log.append(("a", x)))
    trace.connect(lambda x: log.append(("b", x)))
    trace(1)
    assert log == [("a", 1), ("b", 1)]
    assert len(trace) == 2


def test_disconnected_sink_is_silent():
    log = []
    trace = TracedCallback()
    trace.connect(log.append)
    trace.disconnect(log.append)
    trace(1)
    assert log == []
    assert len(trace) == 0


def test_disconnecting_unknown_sink_fails():
    with pytest.raises(ValueError):
        TracedCallback().disconnect(print)


def test_sink_may_disconnect_itself_during_notification():
    log = []
    trace = TracedCallback()

    def once(x):
        log.append(x)
        trace.disconnect(once)

    trace.connect(once)
    trace.connect(log.append)
    trace(1)
    trace(2)
    assert log == [1, 1, 2]


def test_traced_value_reports_only_changes():
    log = []
    value = TracedValue(1)
    value.changed.connect(lambda old, new: log.append((old, new)))
    value.value = 2
    value.value = 2
    value.value += 3
    assert log == [(1, 2), (2, 5)]
    assert value.value == 5

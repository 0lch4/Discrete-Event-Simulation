"""Interface coverage between the modules of the ``des`` package.

An interface is a pair (calling module, called method of another module). The
``INTERFACES`` list comes from the design. A profiler records the calls that
actually happened in the integration tests.
"""

import json
import os
import sys
from pathlib import Path

import pytest

INTERFACES = {
    f"{caller} -> {callee}"
    for caller, callees in {
        "simulator": [
            "event.EventId.__init__",
            "event.EventId.key",
            "event.EventImpl.__init__",
            "event.EventImpl.cancel",
            "event.EventImpl.cancelled",
            "event.EventImpl.invoke",
            "nstime.Time.__init__",
            "nstime.Time.ns",
            "scheduler.HeapScheduler.__init__",
            "scheduler.HeapScheduler.__len__",
            "scheduler.HeapScheduler.insert",
            "scheduler.HeapScheduler.remove",
            "scheduler.HeapScheduler.remove_next",
            "scheduler.ListScheduler.__len__",
            "scheduler.ListScheduler.insert",
            "scheduler.ListScheduler.remove",
            "scheduler.ListScheduler.remove_next",
            "scheduler.Scheduler.is_empty",
        ],
        "scheduler": ["event.EventId.__lt__"],
        "event": ["simulator.Simulator.stop"],
        "timer": [
            "nstime.Time.__init__",
            "simulator.Simulator.cancel",
            "simulator.Simulator.get_delay_left",
            "simulator.Simulator.is_expired",
            "simulator.Simulator.schedule",
        ],
    }.items()
    for callee in callees
}

observed = set()


def _profile(frame, kind, _arg):
    if kind != "call" or frame.f_back is None:
        return
    callee = frame.f_globals.get("__name__", "")
    caller = frame.f_back.f_globals.get("__name__", "")
    if callee.startswith("des.") and caller.startswith("des.") and callee != caller:
        name = frame.f_code.co_qualname
        if "<" not in name:
            observed.add(f"{caller[4:]} -> {callee[4:]}.{name}")


@pytest.fixture(autouse=True)
def _record_interfaces():
    sys.setprofile(_profile)
    yield
    sys.setprofile(None)


def pytest_sessionfinish():
    target = os.environ.get("INTERFACE_REPORT")
    if target:
        data = {
            "defined": sorted(INTERFACES),
            "covered": sorted(INTERFACES & observed),
            "undeclared": sorted(observed - INTERFACES),
        }
        Path(target).write_text(json.dumps(data, indent=2), encoding="utf-8")

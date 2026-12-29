"""Step definitions for the acceptance tests written in ``marslink.feature``."""

from dataclasses import dataclass, field, replace
from statistics import median

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from des import hours, minutes
from marslink import Mission, MissionConfig, MissionReport
from marslink.bundle import Priority
from marslink.presets import PRESETS

scenarios("features/marslink.feature")

CLASSES = {
    "alarms": Priority.ALARM,
    "telemetry": Priority.TELEMETRY,
    "science": Priority.SCIENCE,
}


@dataclass
class Trial:
    config: MissionConfig
    reports: list[MissionReport] = field(default_factory=list)
    transmissions: list[tuple] = field(default_factory=list)

    @property
    def report(self):
        return self.reports[0]

    def run(self, config):
        mission = Mission(config)
        for link, first, length in (
            (mission.uhf, minutes(0), config.rover_pass),
            (mission.downlink, config.rover_pass, config.earth_visible),
        ):
            link.sent.connect(
                lambda frame, link=link, first=first, length=length: self.transmissions.append(
                    (mission.sim.now, link.tx_time(frame.size), first, length)
                )
            )
        self.reports.append(mission.run())


def pooled_latencies(trial, priority):
    return sorted(t for report in trial.reports for t in report.latencies(priority))


@given(parsers.parse('a mission with the "{name}" preset'), target_fixture="trial")
def mission_preset(name):
    return Trial(PRESETS[name][1])


@given(parsers.parse("a loss of {percent:d}% of frames on every link"))
def frame_loss(trial, percent):
    trial.config = replace(trial.config, loss=percent / 100)


@when("the mission ends")
def run_once(trial):
    trial.run(trial.config)


@when(parsers.parse("the mission is repeated {count:d} times"))
def run_many(trial, count):
    for run in range(1, count + 1):
        trial.run(replace(trial.config, run=run))


@then("Earth has 100% of the data of every class")
def everything_delivered(trial):
    for priority in Priority:
        assert trial.report.generated_count(priority) > 0
        assert trial.report.delivery_ratio(priority) == 1


@then(parsers.parse('Earth has 100% of the data of class "{name}"'))
def class_delivered(trial, name):
    assert trial.report.generated_count(CLASSES[name]) > 0
    assert trial.report.delivery_ratio(CLASSES[name]) == 1


@then("no bundle was lost")
def nothing_lost(trial):
    assert not trial.report.lost_ids


@then(parsers.parse('part of the data of class "{name}" was lost'))
def some_lost(trial, name):
    lost = trial.report.count(trial.report.lost_ids, CLASSES[name])
    assert 0 < lost < trial.report.generated_count(CLASSES[name])


@then("the fate of every bundle is known")
def balance_holds(trial):
    report = trial.report
    groups = (report.delivered_ids, report.lost_ids, report.in_transit_ids)
    assert set().union(*groups) == set(report.generated)
    assert sum(map(len, groups)) == len(report.generated)


@then(parsers.parse("{percent:d}% of alarms arrive within {limit:d} minutes"))
def alarms_in_time(trial, percent, limit):
    generated = sum(r.generated_count(Priority.ALARM) for r in trial.reports)
    in_time = sum(t <= minutes(limit) for t in pooled_latencies(trial, Priority.ALARM))
    assert generated > 0
    assert in_time / generated >= percent / 100


@then("the median alarm delivery time is shorter than for science data")
def alarms_faster(trial):
    alarm, science = (
        median(t.ns for t in pooled_latencies(trial, priority))
        for priority in (Priority.ALARM, Priority.SCIENCE)
    )
    assert alarm < science


@then("the network discarded at least 1 duplicate")
def duplicates_occurred(trial):
    assert trial.report.duplicates >= 1


@then("the receiver got no bundle twice")
def delivered_once(trial):
    assert len(trial.report.deliveries) == len(trial.report.delivered_ids)


@then("Earth received no bundle during the flare")
def silence_during_flare(trial):
    ((start, end),) = trial.config.flares
    assert not [at for at, _ in trial.report.deliveries if start <= at < end]


@then(parsers.parse("the backlog arrived within {limit:d} hours after the end of the flare"))
def backlog_cleared(trial, limit):
    ((_, end),) = trial.config.flares
    overdue = [at for at, bundle in trial.report.deliveries if bundle.created < end]
    assert max(overdue) <= end + hours(limit)


@then(parsers.parse('it delivers at least {factor:d} times more bytes than the "{name}" preset'))
def more_efficient(trial, factor, name):
    def volume(report):
        return sum(bundle.size for _, bundle in report.deliveries)

    reference = volume(Mission(PRESETS[name][1]).run())
    assert reference > 0
    assert volume(trial.report) >= factor * reference


@then("every rover and orbiter transmission fits in a contact window")
def inside_windows(trial):
    # The windows are computed here independently of the ContactPlan class.
    assert trial.transmissions
    for start, duration, first, length in trial.transmissions:
        phase = (start.ns - first.ns) % trial.config.orbit.ns
        assert phase + duration.ns <= length.ns


@then("a repetition with the same seed gives an identical result")
def same_seed_same_result(trial):
    assert Mission(trial.config).run() == trial.report


@then("a repetition with a different run number gives a different result")
def other_run_other_result(trial):
    other = Mission(replace(trial.config, run=trial.config.run + 1)).run()
    assert other.deliveries != trial.report.deliveries


def test_latency_requires_deliveries():
    """TA-10: a report without data does not pretend to have a result."""
    with pytest.raises(ValueError):
        MissionReport().latency_percentile(Priority.ALARM, 95)

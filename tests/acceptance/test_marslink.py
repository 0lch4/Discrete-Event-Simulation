"""Automatyzacja testów akceptacyjnych zapisanych w pliku ``marslink.feature``."""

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
    "alarmy": Priority.ALARM,
    "telemetria": Priority.TELEMETRY,
    "nauka": Priority.SCIENCE,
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


@given(parsers.parse('misję w wariancie "{name}"'), target_fixture="trial")
def mission_variant(name):
    return Trial(PRESETS[name][1])


@given(parsers.parse("utratę {percent:d}% ramek na każdym łączu"))
def frame_loss(trial, percent):
    trial.config = replace(trial.config, loss=percent / 100)


@when("misja dobiegnie końca")
def run_once(trial):
    trial.run(trial.config)


@when(parsers.parse("misja zostanie powtórzona {count:d} razy"))
def run_many(trial, count):
    for run in range(1, count + 1):
        trial.run(replace(trial.config, run=run))


@then("Ziemia ma 100% danych każdej klasy")
def everything_delivered(trial):
    for priority in Priority:
        assert trial.report.generated_count(priority) > 0
        assert trial.report.delivery_ratio(priority) == 1


@then(parsers.parse('Ziemia ma 100% danych klasy "{name}"'))
def class_delivered(trial, name):
    assert trial.report.generated_count(CLASSES[name]) > 0
    assert trial.report.delivery_ratio(CLASSES[name]) == 1


@then("żadna paczka nie została utracona")
def nothing_lost(trial):
    assert not trial.report.lost_ids


@then(parsers.parse('część danych klasy "{name}" została utracona'))
def some_lost(trial, name):
    lost = trial.report.count(trial.report.lost_ids, CLASSES[name])
    assert 0 < lost < trial.report.generated_count(CLASSES[name])


@then("los każdej paczki jest znany")
def balance_holds(trial):
    report = trial.report
    groups = (report.delivered_ids, report.lost_ids, report.in_transit_ids)
    assert set().union(*groups) == set(report.generated)
    assert sum(map(len, groups)) == len(report.generated)


@then(parsers.parse("{percent:d}% alarmów dociera w czasie do {limit:d} minut"))
def alarms_in_time(trial, percent, limit):
    generated = sum(r.generated_count(Priority.ALARM) for r in trial.reports)
    in_time = sum(t <= minutes(limit) for t in pooled_latencies(trial, Priority.ALARM))
    assert generated > 0
    assert in_time / generated >= percent / 100


@then("mediana czasu dostarczenia alarmu jest krótsza niż danych naukowych")
def alarms_faster(trial):
    alarm, science = (
        median(t.ns for t in pooled_latencies(trial, priority))
        for priority in (Priority.ALARM, Priority.SCIENCE)
    )
    assert alarm < science


@then("sieć odrzuciła co najmniej 1 duplikat")
def duplicates_occurred(trial):
    assert trial.report.duplicates >= 1


@then("odbiorca nie dostał żadnej paczki dwukrotnie")
def delivered_once(trial):
    assert len(trial.report.deliveries) == len(trial.report.delivered_ids)


@then("w czasie rozbłysku Ziemia nie odebrała żadnej paczki")
def silence_during_flare(trial):
    ((start, end),) = trial.config.flares
    assert not [at for at, _ in trial.report.deliveries if start <= at < end]


@then(parsers.parse("zaległe dane dotarły w ciągu {limit:d} godzin od końca rozbłysku"))
def backlog_cleared(trial, limit):
    ((_, end),) = trial.config.flares
    overdue = [at for at, bundle in trial.report.deliveries if bundle.created < end]
    assert max(overdue) <= end + hours(limit)


@then(parsers.parse('dostarcza co najmniej {factor:d} razy więcej bajtów niż wariant "{name}"'))
def more_efficient(trial, factor, name):
    def volume(report):
        return sum(bundle.size for _, bundle in report.deliveries)

    reference = volume(Mission(PRESETS[name][1]).run())
    assert reference > 0
    assert volume(trial.report) >= factor * reference


@then("każda transmisja łazika i orbitera mieści się w oknie łączności")
def inside_windows(trial):
    # Okna liczone są tu niezależnie od klasy ContactPlan.
    assert trial.transmissions
    for start, duration, first, length in trial.transmissions:
        phase = (start.ns - first.ns) % trial.config.orbit.ns
        assert phase + duration.ns <= length.ns


@then("powtórzenie z tym samym ziarnem daje identyczny wynik")
def same_seed_same_result(trial):
    assert Mission(trial.config).run() == trial.report


@then("powtórzenie z innym numerem przebiegu daje inny wynik")
def other_run_other_result(trial):
    other = Mission(replace(trial.config, run=trial.config.run + 1)).run()
    assert other.deliveries != trial.report.deliveries


def test_latency_requires_deliveries():
    """TA-10: raport bez danych nie udaje wyniku."""
    with pytest.raises(ValueError):
        MissionReport().latency_percentile(Priority.ALARM, 95)

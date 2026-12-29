import pytest

from des.object import SimObject


class Recorder(SimObject):
    def __init__(self):
        super().__init__(sim=None)
        self.calls = []

    def do_initialize(self):
        self.calls.append("init")

    def do_dispose(self):
        self.calls.append("dispose")


class Battery(Recorder):
    pass


class Antenna(Recorder):
    pass


class Camera(Recorder):
    pass


def test_object_remembers_its_simulator():
    sim = object()
    assert SimObject(sim).sim is sim


def test_every_member_finds_every_other():
    battery, antenna, camera = Battery(), Antenna(), Camera()
    battery.aggregate(antenna)
    antenna.aggregate(camera)
    for member in (battery, antenna, camera):
        assert member.get_object(Battery) is battery
        assert member.get_object(Antenna) is antenna
        assert member.get_object(Camera) is camera


def test_missing_type_gives_none():
    assert Battery().get_object(Camera) is None


def test_cannot_aggregate_twice():
    battery, antenna = Battery(), Antenna()
    battery.aggregate(antenna)
    with pytest.raises(ValueError, match="already aggregated"):
        antenna.aggregate(battery)


def test_group_holds_one_object_per_type():
    with pytest.raises(ValueError, match="Battery"):
        Battery().aggregate(Battery())


def test_lifecycle_covers_whole_group_exactly_once():
    battery, antenna = Battery(), Antenna()
    battery.initialize()
    battery.aggregate(antenna)
    antenna.initialize()
    battery.initialize()
    battery.dispose()
    antenna.dispose()
    assert battery.calls == ["init", "dispose"]
    assert antenna.calls == ["init", "dispose"]


def test_base_hooks_do_nothing():
    plain = SimObject(sim=None)
    plain.initialize()
    plain.dispose()

import pytest

from des import nstime
from des.nstime import Time


@pytest.mark.parametrize(
    ("factory", "expected_ns"),
    [
        (nstime.nanoseconds, 2),
        (nstime.microseconds, 2_000),
        (nstime.milliseconds, 2_000_000),
        (nstime.seconds, 2_000_000_000),
        (nstime.minutes, 120_000_000_000),
        (nstime.hours, 7_200_000_000_000),
    ],
)
def test_factories_convert_to_nanoseconds(factory, expected_ns):
    assert factory(2).ns == expected_ns


def test_default_time_is_zero():
    assert Time().ns == 0


def test_constructor_rejects_float():
    with pytest.raises(TypeError):
        Time(1.5)


def test_fraction_is_rounded_to_nearest_nanosecond():
    assert Time.of(1.6, "ns").ns == 2


@pytest.mark.parametrize("call", [lambda: Time.of(1, "rok"), lambda: Time(1).to("rok")])
def test_unknown_unit_is_rejected(call):
    with pytest.raises(ValueError):
        call()


@pytest.mark.parametrize(
    ("text", "ns"),
    [("10ms", 10_000_000), (" 1.5 us ", 1_500), ("-3ns", -3), ("12.5min", 750_000_000_000)],
)
def test_parse_reads_value_and_unit(text, ns):
    assert Time.parse(text).ns == ns


@pytest.mark.parametrize("text", ["", "10", "ms", "10 lat", "1.ms"])
def test_parse_rejects_malformed_text(text):
    with pytest.raises(ValueError):
        Time.parse(text)


def test_to_converts_back():
    assert Time(1_500_000).to("ms") == 1.5


def test_arithmetic():
    assert Time(5) + Time(3) == Time(8)
    assert Time(5) - Time(3) == Time(2)
    assert -Time(5) == Time(-5)
    assert Time(5) * 2 == Time(10)
    assert 0.5 * Time(10) == Time(5)
    assert Time(10) / Time(4) == 2.5
    assert Time(10) % Time(4) == Time(2)


def test_repeated_addition_does_not_accumulate_error():
    total = Time(0)
    for _ in range(1000):
        total += nstime.milliseconds(0.1)
    assert total == nstime.milliseconds(100)
    assert sum([0.1] * 1000) != 100  # ta sama suma na float jest niedokładna


@pytest.mark.parametrize(
    "operation",
    [
        lambda t: t + 1,
        lambda t: t - 1,
        lambda t: t * "2",
        lambda t: t / 2,
        lambda t: t % 2,
        lambda t: t < 1,
    ],
)
def test_mixing_time_with_other_types_is_an_error(operation):
    with pytest.raises(TypeError):
        operation(Time(1))


def test_ordering():
    assert Time(1) < Time(2)
    assert Time(2) >= Time(2)
    assert not Time(2) < Time(2)


def test_equality_and_hash():
    assert Time(1) == Time(1)
    assert Time(1) != Time(2)
    assert Time(1) != 1
    assert len({Time(1), Time(1), Time(2)}) == 2


def test_truthiness():
    assert Time(1)
    assert not Time(0)


def test_text_forms():
    assert repr(Time(7)) == "Time(7)"
    assert str(nstime.milliseconds(1500)) == "1.5s"

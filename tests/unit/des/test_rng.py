import math
from statistics import mean

import pytest

from des.rng import (
    ConstantRandomVariable,
    DeterministicRandomVariable,
    ExponentialRandomVariable,
    RngSeedManager,
    UniformRandomVariable,
)


def sample(variable, count=5):
    return [variable.get_value() for _ in range(count)]


def test_same_seed_and_run_repeat_the_sequence():
    first = sample(UniformRandomVariable(RngSeedManager(3, 4)))
    second = sample(UniformRandomVariable(RngSeedManager(3, 4)))
    assert first == second


@pytest.mark.parametrize("other", [(2, 1), (1, 2)])
def test_seed_and_run_change_the_sequence(other):
    default = sample(UniformRandomVariable(RngSeedManager()))
    assert default != sample(UniformRandomVariable(RngSeedManager(*other)))


def test_default_seed_and_run_are_one():
    manager = RngSeedManager()
    assert (manager.seed, manager.run) == (1, 1)


def test_each_variable_has_its_own_stream():
    manager = RngSeedManager()
    first, second = UniformRandomVariable(manager), UniformRandomVariable(manager)
    assert sample(first) != sample(second)


def test_reading_one_stream_does_not_disturb_another():
    manager = RngSeedManager()
    first, second = UniformRandomVariable(manager), UniformRandomVariable(manager)
    sample(first, 100)
    fresh = RngSeedManager()
    UniformRandomVariable(fresh)
    assert sample(second) == sample(UniformRandomVariable(fresh))


def test_constant():
    assert sample(ConstantRandomVariable(2.5), 3) == [2.5, 2.5, 2.5]


def test_integer_value_is_truncated():
    assert ConstantRandomVariable(2.9).get_integer() == 2


def test_deterministic_repeats_in_a_cycle():
    assert sample(DeterministicRandomVariable([1, 2, 3]), 5) == [1, 2, 3, 1, 2]


def test_deterministic_needs_values():
    with pytest.raises(ValueError):
        DeterministicRandomVariable([])


def test_uniform_range_and_mean():
    values = sample(UniformRandomVariable(RngSeedManager(), 10, 20), 10_000)
    assert 10 <= min(values) < 10.1
    assert 19.9 < max(values) < 20
    assert mean(values) == pytest.approx(15, abs=0.15)


def test_uniform_defaults_to_unit_interval():
    values = sample(UniformRandomVariable(RngSeedManager()), 1_000)
    assert 0 <= min(values) < 0.05
    assert 0.95 < max(values) < 1


def test_uniform_bounds():
    with pytest.raises(ValueError):
        UniformRandomVariable(RngSeedManager(), 2, 1)
    assert UniformRandomVariable(RngSeedManager(), 2, 2).get_value() == 2


def test_exponential_matches_theoretical_mean_and_tail():
    values = sample(ExponentialRandomVariable(RngSeedManager(), 4), 20_000)
    assert min(values) >= 0
    assert mean(values) == pytest.approx(4, rel=0.03)
    tail = sum(v > 8 for v in values) / len(values)
    assert tail == pytest.approx(math.exp(-2), abs=0.01)


def test_exponential_needs_positive_mean():
    for mean_value in (0, -1):
        with pytest.raises(ValueError):
            ExponentialRandomVariable(RngSeedManager(), mean_value)
    assert ExponentialRandomVariable(RngSeedManager(), 0.5).get_value() > 0

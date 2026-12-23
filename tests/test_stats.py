import pytest

from text2sql.stats import bootstrap_interval


def test_interval_is_repeatable_and_surrounds_the_average():
    values = {f"db{i}": [1] * (i % 5) + [0] * 5 for i in range(20)}
    average = sum(map(sum, values.values())) / sum(map(len, values.values()))
    low, high = bootstrap_interval(values, rounds=2000)
    assert low < average < high
    assert (low, high) == bootstrap_interval(dict(reversed(values.items())), rounds=2000)


def test_no_variation_gives_no_margin():
    assert bootstrap_interval({"a": [1, 1], "b": [1]}, rounds=100) == (1, 1)


def test_related_questions_widen_the_interval():
    # Same 100 answers. In the first case each database is all right or all wrong.
    clustered = {f"db{i}": [i % 2] * 10 for i in range(10)}
    mixed = {f"db{i}": [0, 1] * 5 for i in range(10)}
    low, high = bootstrap_interval(clustered, rounds=2000)
    assert high - low > 0.3
    assert bootstrap_interval(mixed, rounds=2000) == pytest.approx((0.5, 0.5))

"""Margins of error for accuracy scores."""

import random


def bootstrap_interval(
    values_by_database: dict[str, list[float]], rounds: int = 10_000, seed: int = 42
) -> tuple[float, float]:
    """95% interval for the average value, from redrawing whole databases at random.

    Questions about one database are related, so redrawing single questions would make the
    interval too narrow.
    """
    totals = [(sum(values), len(values)) for _, values in sorted(values_by_database.items())]
    rng = random.Random(seed)
    averages = []
    for _ in range(rounds):
        drawn = rng.choices(totals, k=len(totals))
        averages.append(sum(total for total, _ in drawn) / sum(count for _, count in drawn))
    averages.sort()
    return averages[int(0.025 * rounds)], averages[int(0.975 * rounds) - 1]

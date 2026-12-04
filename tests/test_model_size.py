"""Section 6.7, Test 7d: a shorter day keeps the same workloads where they still fit."""

from __future__ import annotations

import pytest

from scheduler.io import apply_overrides, load_scenario
from scheduler.types import RunSettings

DAY = load_scenario("servers6")


def _cut(hours: float):
    return apply_overrides(DAY, RunSettings(scenario="servers6", horizon_h=hours))


def test_a_shorter_day_keeps_the_workloads_that_still_fit():
    """A workload stays if it arrives in the shorter day and, its deadline moved to the day's
    end when it fell later, still has a period of slack: the rule the builder draws a day
    with. Nothing else about it changes."""
    short = _cut(6)
    assert (short.T, short.I) == (72, 42)
    assert list(short.CI_g_per_kWh) == list(DAY.CI_g_per_kWh[:72])
    want = [w for w in DAY.workloads if w.A <= 72 and min(w.D, 73) - w.A - w.ET_base >= 1]
    assert [w.workload_id for w in short.workloads] == [w.workload_id for w in want]
    assert [w.i for w in short.workloads] == list(range(1, 43))
    for kept, full in zip(short.workloads, want):
        assert kept.D == min(full.D, 73) and kept.AD == kept.D - kept.A - kept.ET_base
        assert (kept.A, kept.ET_base, kept.W_MHz_s, kept.RT) == \
            (full.A, full.ET_base, full.W_MHz_s, full.RT)
    assert [_cut(h).I for h in (12, 18)] == [163, 231]


def test_the_whole_day_is_the_base():
    assert _cut(24) is DAY


def test_a_day_must_be_whole_periods_inside_the_scenario():
    with pytest.raises(ValueError, match="whole number"):
        _cut(6.01)
    with pytest.raises(ValueError, match="1..288"):
        _cut(30)

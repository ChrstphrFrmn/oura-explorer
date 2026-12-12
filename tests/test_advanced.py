"""Tests for the Advanced view's numbers: the whole regression behind a row."""

from pathlib import Path

import pytest

from oura_explorer.advanced import bar_table, next_day_table, step
from oura_explorer.bars import (
    BARS,
    COMPARISONS,
    MAIN,
    MATCHED_AS,
    Design,
    bar_design,
    bar_nights,
    day_numbers,
    linked_bars,
    lookalikes,
    nightly_frame,
)
from oura_explorer.downstream import downstream, matched_columns, row_nights
from oura_explorer.load import folder_files, load_files

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"
SAME = ("effect", "se", "low", "high", "p")


@pytest.fixture(scope="module")
def demo():
    """The demo export's nightly table."""
    return nightly_frame(load_files(folder_files(DEMO_EXPORT)))


@pytest.fixture(scope="module")
def corr(demo):
    """The demo's look-alikes."""
    return lookalikes(demo)


@pytest.fixture(scope="module")
def later(demo, corr):
    """REM's bedtime bar, the regression behind 'Later than normal'."""
    return bar_table(demo, "rem_min", "bedtime", corr)


def test_the_rows_own_line_is_the_lists_result(demo, corr, later):
    """The row's own line is named and fit as in the list, so it has the list's numbers
    exactly."""
    listed = linked_bars(demo, "rem_min", corr=corr)["bedtime"]["terms"]["later"]
    assert {key: later["lines"]["later"][key] for key in SAME} == {
        key: listed[key] for key in SAME
    }


def test_every_line_has_its_own_odds_and_range(later):
    """Every line the bar takes into account gets a p from its own made-up outcomes, and
    a range around its best guess that leaves out zero exactly when p < 0.05."""
    assert set(later["lines"]) == {
        "earlier",
        "later",
        "last_sleep_h",
        "weekend",
        "spread_min",
        "hard_min",
        "stress_share",
        "calm_share",
        "steps_ph",
        "napped",
    }
    for each in later["lines"].values():
        assert 1 / 10_001 <= each["p"] <= 1
        assert each["low"] <= each["effect"] <= each["high"]
        assert (each["low"] > 0 or each["high"] < 0) == (each["p"] < 0.05)


def test_a_line_is_in_its_own_steps(demo, corr, later):
    """Daytime stress is held as a share (0 to 1), and its line is per 10 points."""
    nights, _ = bar_nights(demo, "rem_min", "bedtime", corr)
    columns, design = bar_design(nights, "bedtime", corr)
    slopes, _ = design.fit(nights["rem_min"].to_numpy(float))
    k = list(columns).index("stress_share")
    assert step("stress_share") == BARS["stress_share"].unit == 0.1
    assert later["lines"]["stress_share"]["effect"] == pytest.approx(slopes[k] * 0.1)


def test_r_squared_is_a_share(later):
    """R² is between 0 and 1."""
    assert 0 < later["r2"] < 1


def test_without_a_thing_is_the_fit_without_its_columns(demo, corr, later):
    """'Row without it' for workouts is the later side's slope with the workouts
    column left out; for the previous night's sleep, likewise."""
    nights, _ = bar_nights(demo, "rem_min", "bedtime", corr)
    columns, _ = bar_design(nights, "bedtime", corr)
    way = COMPARISONS[MAIN]
    reach, days = way.reach(way.place(nights.index)), day_numbers(nights.index)
    y = nights["rem_min"].to_numpy(float)
    for thing in ("hard_min", "last_sleep_h"):
        dropped = MATCHED_AS.get(thing, BARS[thing].terms)
        kept = [c for c in columns if c not in dropped]
        slopes, _ = Design(columns[kept].to_numpy(float), reach, days).fit(y)
        expected = slopes[kept.index("later")]
        for column in dropped:
            assert later["without"][column]["later"] == pytest.approx(expected)
    assert "later" not in later["without"]


def test_the_same_nights_give_the_same_table(demo, corr, later):
    """Every line's odds are seeded by its name, so a second run gives the same p."""
    again = bar_table(demo, "rem_min", "bedtime", corr)
    assert {c: e["p"] for c, e in again["lines"].items()} == {
        c: e["p"] for c, e in later["lines"].items()
    }


@pytest.fixture(scope="module")
def nap_row(demo):
    """REM's Downstream nap row, the regression behind 'Daytime nap the next day'."""
    return next_day_table(demo, "rem_min", "napped")


def test_a_downstream_rows_own_line_is_the_lists_result(demo, nap_row):
    """The sleep measure's line is named and fit as on the page's Downstream list."""
    listed = downstream(demo, "rem_min")["napped"]["estimate"]
    assert {key: nap_row["lines"]["rem_min"][key] for key in SAME} == {
        key: listed[key] for key in SAME
    }


def test_a_downstream_row_takes_into_account_everything_before_sleep(demo, nap_row):
    """Its lines are the sleep measure, then every Upstream bar's columns that night,
    each with its own odds and a range that leaves out zero exactly when p < 0.05."""
    assert list(nap_row["lines"]) == ["rem_min", *matched_columns(demo)]
    for each in nap_row["lines"].values():
        assert each["low"] <= each["effect"] <= each["high"]
        assert (each["low"] > 0 or each["high"] < 0) == (each["p"] < 0.05)
    assert 0 < nap_row["r2"] < 1


def test_downstream_without_the_bedtime_is_the_fit_without_its_columns(demo, nap_row):
    """'Row without it' for the bedtime leaves out its sides and the clock bedtime
    together, and refits the sleep measure's line."""
    nights, _ = row_nights(demo, "rem_min", "napped", matched_columns(demo))
    columns = nights.drop(columns="next")
    kept = [c for c in columns if c not in MATCHED_AS["bedtime"]]
    way = COMPARISONS[MAIN]
    reach, days = way.reach(way.place(nights.index)), day_numbers(nights.index)
    y = nights["next"].to_numpy(float) * 100
    slopes, _ = Design(columns[kept].to_numpy(float), reach, days).fit(y)
    for column in MATCHED_AS["bedtime"]:
        assert nap_row["without"][column]["rem_min"] == pytest.approx(slopes[0])

"""Tests for the bars: the 15-day comparison, the yes/no rule, labels and the demo."""

import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from oura_explorer.bars import (
    BARS,
    Design,
    Null,
    bar_nights,
    bedtime_breakdown,
    benjamini_hochberg,
    day_numbers,
    estimate,
    every_way,
    held,
    held_columns,
    in_a_pair,
    linked_bars,
    lookalikes,
    near,
    nightly_frame,
    paired_within_months,
    paired_yes_nights,
    pairs,
    partners,
    steady,
    WINDOW,
)
from oura_explorer.downstream import downstream
from oura_explorer.load import folder_files, load_files

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"
# The normal curve's line for p < 0.05: a quick screen in the clock-only test, which
# fits 200 made-up sleep measures (the site's own odds take 10,000 fits for each).
SCREEN = NormalDist().inv_cdf(0.975)
# REM on the demo export, minutes of REM per unit of each term and its label, as found
# before the site was built: with the workouts bar, which comes first in the day, and
# without it, as for an export with no watch.
REM_TERMS = {
    "last_sleep_h": (-1.79, "No clear link"),
    "weekend": (-1.71, "No clear link"),
    "spread_min": (-1.54, "No clear link"),
    "stress_share": (-1.10, "No clear link"),
    "calm_share": (2.84, "No clear link"),
    "steps_ph": (-1.59, "No clear link"),
    "hard_min": (-1.70, "No clear link"),
    "napped": (7.08, "Some evidence"),
    "earlier": (3.98, "No clear link"),
    "later": (-5.24, "Strong evidence"),
    "hours_awake": (-2.62, "Some evidence"),
    "bb_stress": (0.98, "No clear link"),
    "bb_hr": (0.99, "No clear link"),
    "bb_steps_k": (1.56, "No clear link"),
}


def fit_window(y, X, days, window=WINDOW):
    """The site's fit for nights up to window days apart: a slope through zero per
    column of X, and its standard error (see Design). With window=math.inf every two
    nights are compared, which gives the same slopes as one regression with no time
    control."""
    return Design(X, near(days, window), days).fit(y)


REM_TERMS_WITHOUT_WORKOUTS = {
    "last_sleep_h": (-1.79, "No clear link"),
    "weekend": (-1.71, "No clear link"),
    "spread_min": (-1.54, "No clear link"),
    "stress_share": (-1.24, "No clear link"),
    "calm_share": (2.89, "No clear link"),
    "steps_ph": (-1.59, "No clear link"),
    "napped": (7.24, "Some evidence"),
    "earlier": (4.04, "No clear link"),
    "later": (-5.22, "Strong evidence"),
    "hours_awake": (-2.62, "Some evidence"),
    "bb_stress": (0.96, "No clear link"),
    "bb_hr": (1.03, "No clear link"),
    "bb_steps_k": (1.52, "No clear link"),
}


@pytest.fixture(scope="module")
def demo_con():
    """The demo export, loaded."""
    return load_files(folder_files(DEMO_EXPORT))


@pytest.fixture(scope="module")
def demo(demo_con):
    """The demo export's nightly table."""
    return nightly_frame(demo_con)


def test_the_worked_example():
    """Four made-up nights: three pairs, Jul 20 left out, -0.3 min of REM a point."""
    nights = pd.DatetimeIndex(["2026-06-28", "2026-06-30", "2026-07-02", "2026-07-20"])
    earlier, later = pairs(day_numbers(nights))
    assert list(zip(earlier, later)) == [(0, 1), (0, 2), (1, 2)]
    stress = np.array([[10.0], [20.0], [30.0]])
    rem = np.array([50.0, 46.0, 44.0])
    slopes, _ = fit_window(rem, stress, day_numbers(nights[:3]))
    assert slopes[0] == pytest.approx(-0.3)


def test_a_column_that_never_changes_is_left_out():
    """The worked example with a column that never changes: the same slope, and none for
    that column. Two columns that always change together can't be told apart."""
    days = day_numbers(pd.DatetimeIndex(["2026-06-28", "2026-06-30", "2026-07-02"]))
    stress, rem = np.array([10.0, 20.0, 30.0]), np.array([50.0, 46.0, 44.0])
    slopes, errors = fit_window(rem, np.column_stack([stress, np.ones(3)]), days)
    assert slopes[0] == pytest.approx(-0.3)
    assert np.isnan(slopes[1]) and np.isnan(errors[1])
    with pytest.raises(np.linalg.LinAlgError):
        fit_window(rem, np.column_stack([stress, stress / 10]), days)


def test_each_yes_night_needs_its_own_no_night():
    """Yes nights on days 0, 1 and 40, no nights on days 10 and 50."""
    days = np.array([0, 1, 10, 40, 50])
    napped = np.array([1.0, 1.0, 0.0, 1.0, 0.0])
    assert paired_yes_nights(napped, days) == 2
    assert paired_within_months(napped, np.array([1, 1, 1, 2, 3])) == 1


def test_benjamini_hochberg():
    """q values for four p values, worked by hand."""
    q = benjamini_hochberg([0.01, 0.04, 0.03, 0.5])
    assert q == pytest.approx([0.04, 0.16 / 3, 0.16 / 3, 0.5])


def test_a_missing_p_value_leaves_the_others_alone():
    """A missing p value gets no q value, and the others come out as if it weren't
    there."""
    q = benjamini_hochberg([0.01, float("nan"), 0.04, 0.03, 0.5])
    assert np.isnan(q[1])
    assert np.delete(q, 1) == pytest.approx([0.04, 0.16 / 3, 0.16 / 3, 0.5])


def rem_terms(result):
    """Every tested term of the REM bars, by name."""
    return {
        term: found
        for bar in result.values()
        for term, found in bar.get("terms", {}).items()
    }


def check_terms(terms, expected):
    """Each term's size and label are as expected, and no other term was tested."""
    assert set(terms) == set(expected)
    for term, (effect, label) in expected.items():
        assert terms[term]["effect"] == pytest.approx(effect, abs=0.005)
        assert terms[term]["label"] == label


def test_workouts_come_before_the_rest_of_the_day(demo):
    """Workouts hold only the background; the rest of the day's bars hold workouts."""
    corr = lookalikes(demo)
    assert held("hard_min", corr) == ["last_sleep_h", "weekend", "spread_min"]
    for bar in ("stress_share", "calm_share", "steps_ph", "napped", "bedtime"):
        assert "hard_min" in held(bar, corr)


def test_look_alikes_are_partners_not_held(demo):
    """The demo's two look-alike pairs aren't matched on each other: each is the other's
    partner, with how they move together. A pair that moves in opposite ways counts too.
    """
    corr = lookalikes(demo)
    found = {bar: partners(bar, corr) for bar in corr.index if partners(bar, corr)}
    assert {bar: list(p) for bar, p in found.items()} == {
        "bedtime": ["hours_awake"],
        "hours_awake": ["bedtime"],
        "bb_stress": ["bb_hr"],
        "bb_hr": ["bb_stress"],
    }
    assert found["bedtime"]["hours_awake"] == pytest.approx(0.61, abs=0.005)
    assert "hours_awake" not in held("bedtime", corr)
    opposite = corr.copy()
    opposite.loc["stress_share", "calm_share"] = -0.7
    opposite.loc["calm_share", "stress_share"] = -0.7
    assert partners("stress_share", opposite) == {"calm_share": -0.7}
    assert "calm_share" not in held("stress_share", opposite)


def test_demo_rem_bars_match_the_change_2_run(demo):
    """Every REM bar's size and label, evening nap short of data, and no night lost."""
    result = linked_bars(demo, "rem_min")
    check_terms(rem_terms(result), REM_TERMS)
    assert "terms" not in result["evening_nap"]
    assert all(bar["lost"] == [] for bar in result.values())


def test_without_a_watch_there_is_no_workouts_bar(demo):
    """With no hard minutes, no bar holds workouts and REM's numbers are the ones found
    without workouts."""
    result = linked_bars(demo.assign(hard_min=np.nan), "rem_min")
    assert "hard_min" not in result
    assert not any("hard_min" in bar["held"] for bar in result.values())
    check_terms(rem_terms(result), REM_TERMS_WITHOUT_WORKOUTS)


def test_a_factor_that_never_changes_on_a_rows_nights_is_left_out(demo):
    """Two evening naps, both on nights without heart rate before bed, so the heart rate
    before bed row never sees one. Every row still gets its result, Upstream and
    Downstream, instead of none."""
    lonely = demo.assign(evening_nap=0.0)
    no_heart_rate = lonely.index[lonely["bb_hr"].isna() & lonely["day_ok"]][:2]
    lonely.loc[no_heart_rate, "evening_nap"] = 1.0
    assert set(rem_terms(linked_bars(lonely, "rem_min"))) == set(REM_TERMS)
    rows = downstream(lonely, "rem_min")
    assert [column for column, row in rows.items() if "estimate" not in row] == [
        "evening_nap"
    ]


def test_a_row_whose_factor_never_changes_gets_no_result(demo):
    """Hard minutes only on 3 nights the workouts row can't use: that row has no result,
    and every row that takes workouts into account still has one."""
    still = demo.assign(hard_min=0.0)
    still.loc[still.index[still["spread_min"].isna()][:3], "hard_min"] = 20.0
    bars = linked_bars(still, "rem_min")
    assert bars["hard_min"]["terms"] == {} and "tied" not in bars["hard_min"]
    assert set(rem_terms(bars)) == set(REM_TERMS) - {"hard_min"}


def test_factors_that_always_change_together_mark_the_row_tied(demo):
    """The only daytime nap falls on the only evening nap's day, so the two columns are
    the same: the before-bed rows, which take both into account, are tied."""
    tied = demo.assign(napped=0.0, evening_nap=0.0)
    day = tied.index[tied["bb_stress"].notna() & tied["stress_share"].notna()][100]
    tied.loc[day, ["napped", "evening_nap"]] = 1.0
    bars = linked_bars(tied, "rem_min")
    assert [bar for bar, found in bars.items() if found.get("tied")] == [
        "bb_stress",
        "bb_hr",
        "bb_steps_k",
    ]
    assert all("terms" not in bars[bar] for bar in ("bb_stress", "bb_hr"))


def test_too_few_nights_for_a_normal_bedtime_means_no_bedtime_bar(demo):
    """The first 3 nights have no normal bedtime yet (it needs 5), so there's no bedtime
    bar to fit and no bedtime breakdown."""
    first_nights = demo.iloc[:3]
    assert "bedtime" not in linked_bars(first_nights, "rem_min")
    assert bedtime_breakdown(first_nights, "rem_min") is None


def test_demo_month_version_matches_the_earlier_run(demo):
    """Without workouts, comparing nights within calendar months gives the numbers found
    when that was the way, for two REM bars."""
    without = demo.assign(hard_min=np.nan)
    bars = linked_bars(without, "rem_min", compare="same month")
    later = bars["bedtime"]["terms"]["later"]
    assert later["effect"] == pytest.approx(-4.63, abs=0.005)
    assert bars["napped"]["terms"]["napped"]["effect"] == pytest.approx(6.87, abs=0.005)


def test_the_bedtime_breakdown_adds_up(demo):
    """Each side of REM's bedtime bar is its part through time asleep plus the rest.

    An hour later than normal: 5.24 fewer minutes of REM, of which 4.13 come with the
    20 minutes less sleep and 1.11 are left over.
    """
    split = bedtime_breakdown(demo, "rem_min")
    bar = linked_bars(demo, "rem_min")["bedtime"]["terms"]
    for side, parts in split["sides"].items():
        assert parts["total"]["effect"] == pytest.approx(bar[side]["effect"])
        added = parts["through_sleep"] + parts["rest"]["effect"]
        assert added == pytest.approx(parts["total"]["effect"])
    later = split["sides"]["later"]
    assert later["through_sleep"] == pytest.approx(-4.13, abs=0.005)
    assert later["rest"]["effect"] == pytest.approx(-1.11, abs=0.005)
    assert bedtime_breakdown(demo, "asleep_min") is None


def test_no_time_limit_is_one_regression_without_time_control():
    """Pairing every two nights gives the slopes of one regression with an intercept."""
    rng = np.random.default_rng(12)
    X = rng.normal(size=(40, 2))
    y = X @ [1.5, -0.5] + rng.normal(size=40)
    slopes, _ = fit_window(y, X, np.arange(40) * 3, window=math.inf)
    with_intercept = np.column_stack([np.ones(40), X])
    expected = np.linalg.lstsq(with_intercept, y, rcond=None)[0][1:]
    assert slopes == pytest.approx(expected)


def test_every_way_marks_a_link_that_does_not_hold(demo):
    """A row gets a mark only when it has a link one way and no clear link another (his
    call, Dec 6). REM's later side is strong within 7, 15 and 30 days and some evidence
    the other two ways: a link every way, so no mark. Workouts show a link only with no
    time limit: marked. Weekend nights have no clear link every way: no mark."""
    ways = every_way(demo, "rem_min")
    later = ways["later"]
    assert later["steady"]
    assert {way: found["label"] for way, found in later["ways"].items()} == {
        "15 days": "Strong evidence",
        "7 days": "Strong evidence",
        "30 days": "Strong evidence",
        "no time limit": "Some evidence",
        "same month": "Some evidence",
    }
    workouts = ways["hard_min"]
    assert not workouts["steady"]
    assert workouts["ways"]["15 days"]["label"] == "No clear link"
    assert workouts["ways"]["no time limit"]["label"] == "Some evidence"
    assert ways["weekend"]["steady"]


def test_steady_counts_only_ways_with_a_result():
    """A way without a result doesn't make a row unsteady, and a move between strong
    and some evidence doesn't either."""
    strong, some = {"label": "Strong evidence"}, {"label": "Some evidence"}
    none = {"label": "No clear link"}
    assert steady({"15 days": strong, "7 days": some, "same month": None})
    assert not steady({"15 days": some, "7 days": none})
    assert steady({"15 days": none, "7 days": None})


def test_every_way_uses_the_lists_it_is_given(demo):
    """A list already worked out for a way is used as it is, not worked out again."""
    page = linked_bars(demo, "rem_min")
    ways = every_way(demo, "rem_min", known={"15 days": page})
    assert ways["later"]["ways"]["15 days"] is page["bedtime"]["terms"]["later"]


# Each night's awake heart-rate readings in the 2 hours before bed, on the person's
# clock, averaged as hours after noon (like bed_h).
CLOCK_BEFORE_BED = """
    WITH readings AS (
        SELECT
            n.night,
            h.taken_at + (n.start_local - CAST(n.start_at AS TIMESTAMP)) AS seen
        FROM nights AS n
        JOIN heart_rate AS h
            ON h.source = 'awake'
            AND h.taken_at >= n.start_at - INTERVAL 2 HOUR
            AND h.taken_at < n.start_at
    )
    SELECT night, avg((hour(seen) + 12) % 24 + minute(seen) / 60) AS clock
    FROM readings
    GROUP BY night
    HAVING count(*) >= 20
"""


def flagged(frame, columns, draws=200):
    """Share of made-up sleep draws where the before-bed heart-rate bar shows p < .05.

    The made-up sleep only gets shorter with a later clock bedtime (24 minutes an hour),
    plus noise, so any link with before-bed heart rate is a false alarm.
    """
    nights = frame[["bb_hr", *columns]].dropna()
    nights = nights[in_a_pair(nights.index)]
    X, days = nights.to_numpy(float), day_numbers(nights.index)
    bedtime = frame.loc[nights.index, "bed_h"].to_numpy()
    rng = np.random.default_rng(6)
    hits = 0
    for _ in range(draws):
        sleep = -24 * bedtime + rng.normal(0, 60, len(nights))
        slopes, errors = fit_window(sleep, X, days)
        hits += abs(slopes[0] / errors[0]) > SCREEN
    return hits / draws


def test_a_clock_only_signal_shows_no_link_before_bed(demo_con, demo):
    """Before-bed heart rate replaced by the clock time of each heart-rate reading.

    Late nights get a higher number just from the clock, and late nights are short.
    Matched as the bar is, on the clock bedtime among the rest, it's flagged about as
    often as noise. Matched on nothing about bedtime, it's flagged almost every time.
    """
    data = demo_con.execute(CLOCK_BEFORE_BED).fetchnumpy()
    clock = pd.Series(data["clock"], index=pd.DatetimeIndex(data["night"]))
    frame = demo.assign(bb_hr=clock.reindex(demo.index))
    corr = lookalikes(frame)
    matched = held_columns("bb_hr", corr)
    day_only = [c for bar in corr.index if BARS[bar].stage < 3 for c in BARS[bar].terms]
    assert "bed_h" in matched
    assert flagged(frame, matched) < 0.15
    assert flagged(frame, day_only) > 0.9


def test_bar_nights_are_the_nights_a_bar_uses():
    """The nights behind REM's nap bar: as many as the bar reports, 32 after a nap."""
    nightly = nightly_frame(load_files(folder_files(DEMO_EXPORT)))
    corr = lookalikes(nightly)
    found = linked_bars(nightly, "rem_min")["napped"]
    nights, lost = bar_nights(nightly, "rem_min", "napped", corr)
    assert len(nights) == found["nights"] == 240 and found["yes"] == 32
    assert int(nights["napped"].sum()) == 32 and len(lost) == len(found["lost"])


# How sure a row is: odds from made-up outcomes with no link (bars.Null).


def regularity_design(demo, nights=60):
    """The bedtime regularity row's columns on its first 60 nights in a row: the row
    whose factor is most alike from one day to the next, where the normal curve was
    furthest off."""
    corr = lookalikes(demo)
    found, _ = bar_nights(demo.assign(made_up=0.0), "made_up", "spread_min", corr)
    found = found.iloc[:nights]
    found = found[in_a_pair(found.index)]
    columns = [found[["spread_min"]] / 30, found[held_columns("spread_min", corr)]]
    days = day_numbers(found.index)
    return Design(pd.concat(columns, axis=1).to_numpy(float), near(days), days)


def like_the_day_before(rng, days, outcomes, r):
    """Made-up noise where each calendar day is like the day before (correlation r)."""
    noise = np.empty((days[-1] - days[0] + 1, outcomes))
    noise[0] = rng.normal(size=outcomes)
    for day in range(1, len(noise)):
        noise[day] = r * noise[day - 1] + math.sqrt(1 - r * r) * rng.normal(
            size=outcomes
        )
    return noise[days - days[0]]


@pytest.fixture(scope="module")
def noise_results(demo):
    """Bedtime regularity on 300 made-up sleep measures with no link, of two kinds:
    plain noise, and noise as alike from one day to the next as 0.5. Each result's odds
    come from 999 made-up outcomes (the site uses 10,000), to keep the test quick."""
    design = regularity_design(demo)
    rng = np.random.default_rng(395)
    kinds = {
        "plain": rng.normal(size=(len(design.days), 300)),
        "alike": like_the_day_before(rng, design.days, 300, 0.5),
    }
    return {
        kind: [design.estimate(0, y, f"noise {i}", runs=999) for i, y in enumerate(Y.T)]
        for kind, Y in kinds.items()
    }


def called_a_link(results):
    """How often, per 100, a made-up sleep measure was called a link: with the made-up
    odds, and with the normal curve the site used before."""
    new = np.mean([found["p"] < 0.05 for found in results])
    old = np.mean([abs(found["effect"] / found["se"]) > SCREEN for found in results])
    return 100 * new, 100 * old


def test_noise_is_called_a_link_about_5_times_in_100(noise_results):
    """On these 60 nights the normal curve called plain noise a link about 21 times in
    100. The made-up odds call it one about 5 times in 100, as they promise."""
    new, old = called_a_link(noise_results["plain"])
    assert 2.5 < new < 8 and old > 10


def test_noise_alike_from_day_to_day_still_gets_about_5_in_100(noise_results):
    """Noise as alike from one day to the next as 0.5, on the row whose factor is too:
    the normal curve called it a link about 32 times in 100. The made-up outcomes copy
    how alike the nights are, so it still gets about 5."""
    new, old = called_a_link(noise_results["alike"])
    assert 2.5 < new < 8 and old > 10


def test_the_range_leaves_out_zero_exactly_when_p_is_under_005(noise_results):
    """The 95% range and p come from the same made-up results, so they always agree."""
    results = noise_results["plain"] + noise_results["alike"]
    assert all((r["low"] > 0 or r["high"] < 0) == (r["p"] < 0.05) for r in results)


def test_p_and_the_range_count_the_made_up_results():
    """Twenty made-up results: 0.1 to 1.9 standard errors, and one of 3.0.

    A result 2.5 standard errors from zero is beaten by one of them: p is (1 + 1) / 21,
    and the range, 3.0 standard errors each way (what p < 0.05 has to beat), includes
    zero. At 3.5 standard errors none beats it: p is 1 / 21, under 0.05, and the range
    leaves out zero."""
    made_up = np.append(np.arange(1, 20) / 10, 3.0)
    some = estimate(5.0, 2.0, made_up)
    assert some["p"] == pytest.approx(2 / 21)
    assert (some["low"], some["high"]) == pytest.approx((-1.0, 11.0))
    clear = estimate(7.0, 2.0, made_up)
    assert clear["p"] == pytest.approx(1 / 21) and clear["low"] == pytest.approx(1.0)


def test_made_up_outcomes_come_from_the_fit_without_the_tested_column(demo):
    """A night's leftover is the average of its pairs' residuals (the night minus the
    other night) in the fit without the tested column, worked out here from the pairs
    themselves. A link to the tested column stays in the leftovers, to be scrambled."""
    design = regularity_design(demo)
    rng = np.random.default_rng(12)
    y = 4 * design.X[:, 0] + rng.normal(size=len(design.days))
    earlier, later = pairs(design.days)
    X0 = design.X[:, 1:]
    changes, dy = X0[later] - X0[earlier], y[later] - y[earlier]
    residuals = dy - changes @ np.linalg.lstsq(changes, dy, rcond=None)[0]
    own = np.zeros(len(y))
    np.add.at(own, later, residuals)
    np.add.at(own, earlier, -residuals)
    count = np.bincount(np.concatenate([earlier, later]))
    assert Null(design, 0).leftovers(y) == pytest.approx(own / count)


def test_the_same_nights_always_get_the_same_odds(demo):
    """Each result's made-up outcomes are drawn from a seed made from its name, so the
    same export gives the same p and range every time, in any order."""
    first = linked_bars(demo, "rem_min")
    again = linked_bars(demo.iloc[::-1].sort_index(), "rem_min")
    assert rem_terms(first) == rem_terms(again)


def test_the_odds_leave_best_guesses_and_standard_errors_alone(demo):
    """REM's later-than-normal row and its daytime-nap row the next day: the same best
    guesses and standard errors as before the odds came from made-up outcomes."""
    later = linked_bars(demo, "rem_min")["bedtime"]["terms"]["later"]
    assert later["effect"] == pytest.approx(-5.235861836252683, rel=1e-9)
    assert later["se"] == pytest.approx(1.1478867288034744, rel=1e-9)
    nap = downstream(demo, "rem_min")["napped"]["estimate"]
    assert nap["effect"] == pytest.approx(-6.175097962356302, rel=1e-9)
    assert nap["se"] == pytest.approx(2.1384097499652843, rel=1e-9)
    assert later["p"] == pytest.approx(0.0011, abs=0.0003)

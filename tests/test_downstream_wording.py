"""Tests for what the Downstream list and box 3 say, on the demo export's nights."""

from pathlib import Path

import pytest

from oura_explorer import summary
from oura_explorer.bars import nightly_frame
from oura_explorer.downstream import downstream
from oura_explorer.downstream_wording import box, chart_words, heads, list_rows
from oura_explorer.load import folder_files, load_files
from oura_explorer.wording import clock

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"


@pytest.fixture(scope="module")
def demo():
    """The demo export's database and nightly table, loaded once for these tests."""
    con = load_files(folder_files(DEMO_EXPORT))
    return con, nightly_frame(con)


def box_for(demo, outcome, column):
    """Box 3 for one sleep measure and Downstream row, and the row's result."""
    con, nightly = demo
    rows = downstream(nightly, outcome)
    tested = sum("estimate" in row for row in rows.values())
    normal = clock(summary.normal_bedtime(con, nightly.index.max()))
    found = rows[column]
    return box(outcome, column, found, tested, normal, summary.hard_level(con)), found


def test_hrv_calm_time_box(demo):
    """The okayed board's box, word for word: a link, with the stress-and-calm note.

    Strong evidence on the board; some evidence since the odds come from made-up
    next-day values."""
    words, found = box_for(demo, "average_hrv", "calm_share")
    assert words.sentence == (
        "Every 10 ms increase in your HRV is associated with calm time roughly 1.5 "
        "points higher the next day."
    )
    assert words.meaning == (
        "Some evidence: A result this strong would be unusual in a single test. Across "
        "the 9 rows tested, a result like this could turn up by chance."
    )
    assert words.range == (
        "A 95% CI puts the range between 0.5 and 2.5 points higher (based on 204 "
        "nights)."
    )
    assert words.note.startswith("Oura works out its stress and calm readings")
    assert chart_words("average_hrv", "calm_share", found).caption == (
        "Every dot is one of the 204 nights. The line is the best guess: roughly 1.5 "
        "points higher for every 10 ms increase in your HRV."
    )


def test_rem_daytime_nap_box(demo):
    """A nap row: a chance, the nights followed by a nap, and the "for scale" line."""
    words, found = box_for(demo, "rem_min", "napped")
    assert words.sentence == (
        "Every extra 15 minutes of REM is associated with a roughly 6 percentage point "
        "lower chance of taking a daytime nap the next day."
    )
    assert words.range == (
        "A 95% CI puts the range between 1.5 and 11 percentage points lower (based on "
        "208 nights, including 26 followed by a daytime nap)."
    )
    assert (
        words.scale == "For scale: 13% of these nights were followed by a daytime nap."
    )
    assert chart_words("rem_min", "napped", found).groups == (
        "no nap (182)",
        "followed by a nap (26)",
    )


def test_rem_evening_nap_says_why_there_is_no_result(demo):
    """Too few nights followed by an evening nap: the box says how many it has."""
    words, _ = box_for(demo, "rem_min", "evening_nap")
    assert words.sentence == "Not enough data yet."
    assert words.why == (
        "You have 8 of the 20 nights followed by an evening nap that this comparison "
        "needs. Every one has to be paired with a night not followed by an evening "
        "nap, no more than 15 days away."
    )


def test_a_row_with_enough_nights_but_no_result_says_why():
    """A sleep measure that never changes on the row's nights, and factors that always
    change together: the list's value and box 3 say so."""
    rows = {
        "stress_share": {"nights": 204, "lost": [], "tied": True},
        "steps_ph": {"nights": 204, "lost": []},
    }
    listed, _ = list_rows(rows)
    assert [row["value"] for row in listed] == [
        "can't be worked out on these nights"
    ] * 2
    assert box("rem_min", "steps_ph", rows["steps_ph"], 0, "8:05 PM", 142).why == (
        "On the 204 nights this comparison would use, your REM never changes between "
        "nights up to 15 days apart, so there's nothing to compare."
    )
    tied = box("rem_min", "stress_share", rows["stress_share"], 0, "8:05 PM", 142)
    assert tied.why == (
        "On the 204 nights this comparison would use, some of its factors always "
        "change together, so it can't be worked out."
    )


def test_the_box_names_its_own_factor_only_when_it_is_taken_into_account(demo):
    """Without the bedtime factor on the Upstream list, the bedtime row doesn't claim it
    took that night's bedtime into account."""
    con, nightly = demo
    one_sided = nightly.assign(earlier=0.0)  # never earlier than normal: no bedtime bar
    found = downstream(one_sided, "average_hrv")["dev"]
    assert not found["own_held"]
    words = box("average_hrv", "dev", found, 9, "8:05 PM", 142)
    assert "including" not in words.compared
    assert words.compared.endswith(
        "takes into account every factor in the Upstream list for that night, to keep "
        "them from explaining the difference."
    )


def test_with_no_row_result_box_3_says_why():
    """Every row short of nights: the 60-night sentence. A nap row with the nights but
    too few naps: the list says why, row by row."""
    short = {"stress_share": {"nights": 45}, "napped": {"nights": 50, "paired_yes": 4}}
    assert list_rows(short)[1] == (
        "Not enough data yet for any row on this list. Every row needs 60 nights, and "
        "in this date range they have 45 to 50."
    )
    naps = short | {"napped": {"nights": 70, "paired_yes": 4}}
    assert list_rows(naps)[1] == (
        "No row on this list has a result yet. The list says why next to each row."
    )


def test_hrv_list_matches_the_board(demo):
    """The list: most sure first, sizes in words, then the row without enough data."""
    _, nightly = demo
    rows, summary_line = list_rows(downstream(nightly, "average_hrv"))
    assert heads("average_hrv")[1] == "After every 10 ms increase in your HRV"
    assert [(row["name"], row["value"]) for row in rows[:4]] == [
        ("Calm time", "1.5 points higher"),
        ("Stress before bed", "3.3 points lower"),
        ("Heart rate before bed", "0.9 bpm lower"),
        ("Steps before bed", "68 fewer steps before bed"),
    ]
    assert rows[-1]["value"] == "8 of the 20 nights it needs"
    assert summary_line == ""

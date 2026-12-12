"""Tests for box 3's words: the rules, and real boxes from the demo export."""

from datetime import date
from pathlib import Path

import pytest

from oura_explorer import summary
from oura_explorer.bars import bedtime_breakdown, linked_bars, nightly_frame
from oura_explorer.load import folder_files, load_files
from oura_explorer.wording import (
    BEFORE_BED_LINE,
    FACTORS,
    OVERLAP_NOTE,
    bar_of,
    box,
    chart_words,
    clock,
    compared,
    data_range,
    empty_list,
    fewer_nights,
    loaded,
    missing_note,
    period_change,
    period_value,
    ranged,
    rounded,
    pair_line,
    short_line,
    short_sentence,
    signed,
    span,
)

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"


@pytest.fixture(scope="module")
def demo():
    """The demo export's database and nightly table, loaded once for these tests."""
    con = load_files(folder_files(DEMO_EXPORT))
    return con, nightly_frame(con)


def box_for(demo, outcome, term):
    """Box 3 for one sleep measure and row, on all of the demo export's nights."""
    con, nightly = demo
    bars = linked_bars(nightly, outcome)
    tested = sum(len(found.get("terms", {})) for found in bars.values())
    breakdown = bedtime_breakdown(nightly, outcome)
    normal = clock(summary.normal_bedtime(con, nightly.index.max()))
    hard = summary.hard_level(con)
    bar = bars[bar_of(term)]
    return box(outcome, term, bar, tested, breakdown, normal, hard), bar


def test_number_rules():
    """Whole numbers from 5 (finding) or 10 (CI) up, one decimal below, two for 0.0."""
    assert [rounded(x) for x in (5.24, 4.96, 2.62, -0.04)] == ["5", "5", "2.6", "0.04"]
    assert [ranged(x) for x in (12.6, 9.96, 7.49, 0.004)] == ["13", "10", "7.5", "0.01"]
    assert [signed(x) for x in (-5.24, 7.08, -0.04)] == ["−5.2", "+7.1", "−0.04"]
    assert clock(8.0833) == "8:05 PM" and clock(13.27) == "1:16 AM"


def test_rem_later_box(demo):
    """The box page 1 opens on, word for word."""
    words, bar = box_for(demo, "rem_min", "later")
    assert words.sentence == (
        "Every hour you go to bed later than your normal bedtime is associated with "
        "roughly 5 minutes less REM."
    )
    assert words.meaning == (
        "Strong evidence: A result this strong would be unusual by chance, even with "
        "14 factors tested."
    )
    assert words.range == (
        "A 95% CI puts the range between 2.1 and 8.3 minutes less (based on 240 "
        "nights)."
    )
    assert words.split == (
        "Going to bed an hour later is also associated with roughly 20 minutes less "
        "sleep. A night that much shorter has roughly 4.1 minutes less REM anyway. The "
        "remaining 1.1 minutes could be the late bedtime itself, or nothing (its 95% "
        "CI includes zero)."
    )
    assert words.compared.endswith(
        "8 factors that come before bedtime, to keep them from explaining the "
        "difference: previous night's sleep, weekday or weekend, bedtime regularity, "
        "workouts, daytime stress, calm time, steps and daytime naps."
    )
    assert words.pair_head == "Overlaps with hours awake"
    assert words.pair_line == (
        "going to bed later usually also means being awake longer that day, so this "
        "result can't tell how much comes from each."
    )
    assert chart_words("rem_min", "later", bar).caption == (
        "Every dot is one of the 240 nights. The solid line is the best guess: roughly "
        "5 minutes less for every hour later. The dashed part of the line covers "
        "bedtimes earlier than normal, which have their own row."
    )


def test_yes_no_boxes(demo):
    """A yes/no row counts its yes nights; with no clear link, the best guess leads."""
    naps, bar = box_for(demo, "rem_min", "napped")
    assert naps.sentence == (
        "Nights after a daytime nap are associated with roughly 7 minutes more REM "
        "than nights without one."
    )
    assert naps.range.endswith(
        "(based on 240 nights, including 32 after a daytime nap)."
    )
    assert chart_words("rem_min", "napped", bar).groups == (
        "no nap (208)",
        "after a nap (32)",
    )
    weekend, _ = box_for(demo, "rem_min", "weekend")
    assert weekend.sentence == (
        "There's no clear difference in your REM between weekend nights and weeknights."
    )
    assert weekend.range == (
        "Best guess: roughly 1.7 minutes less on weekend nights. A 95% CI puts the "
        "range between 7.8 minutes less and 4.3 minutes more (based on 263 nights, "
        "including 76 on a weekend)."
    )


def test_not_enough_data_says_why(demo):
    """The evening nap row is short of nights after an evening nap."""
    words, _ = box_for(demo, "rem_min", "evening_nap")
    assert words.label == "Not enough data" and words.sentence == "Not enough data yet."
    assert words.why == (
        "You have 7 of the 20 nights after an evening nap that this comparison needs. "
        "Every one has to be paired with a night without an evening nap no more than "
        "15 days away."
    )


def test_a_row_with_enough_nights_but_no_result_says_why():
    """A factor that never changes on the row's nights, and factors that always change
    together: the list's footnote and box 3 say which."""
    still = {"nights": 263, "terms": {}}
    assert missing_note("hard_min", still) == (
        "Workouts: no result (it doesn't change on these nights)."
    )
    words = box("rem_min", "hard_min", still, 13, None, "8:05 PM", 142)
    assert words.sentence == "Not enough data yet."
    assert words.why == (
        "On the 263 nights this comparison would use, this factor never changes "
        "between nights up to 15 days apart, so there's nothing to compare."
    )
    tied = {"nights": 231, "tied": True}
    assert missing_note("bb_stress", tied) == (
        "Stress before bed: no result (it can't be worked out on these nights)."
    )
    assert box("rem_min", "bb_stress", tied, 13, None, "8:05 PM", 142).why == (
        "On the 231 nights this comparison would use, some of its factors always "
        "change together, so it can't be worked out."
    )


def test_stress_before_bed_on_hrv_gets_both_notes(demo):
    """Stress readings and HRV overlap; and the bedtime is on the before-bed list."""
    words, _ = box_for(demo, "average_hrv", "bb_stress")
    assert words.sentence == (
        "Every 25-point increase in stress before bed is associated with an HRV "
        "roughly 4.6 ms lower."
    )
    assert words.note == OVERLAP_NOTE
    assert words.compared.endswith(BEFORE_BED_LINE)
    assert words.pair_head == "Overlaps with heart rate before bed"
    assert words.pair_line == (
        "more stress before bed usually comes with a higher heart rate before bed, so "
        "this result can't tell how much comes from each."
    )


def test_the_bedtime_line_shows_only_when_bedtime_is_taken_into_account():
    """A before-bed row says why bedtime is on its list only when bedtime is on it."""
    with_bedtime = compared("bb_stress", ["last_sleep_h", "bedtime", "hours_awake"])
    assert with_bedtime.endswith(BEFORE_BED_LINE)
    assert BEFORE_BED_LINE not in compared("bb_stress", ["last_sleep_h", "hours_awake"])


def test_the_evening_nap_line_matches_how_naps_are_counted():
    """The midpoint in the last 3 hours before the normal bedtime or later, and the nap
    over before bed."""
    assert FACTORS["evening_nap"].line == (
        "A nap counts here if it lasted at least 10 minutes, its midpoint fell in the "
        "last 3 hours before your normal bedtime or later, and it ended before you "
        "went to bed."
    )


def test_other_look_alikes_get_the_same_line():
    """Another person's pairs: a pair that moves in opposite ways, the earlier row,
    the bedtime as a partner, and three at once."""
    assert pair_line("stress_share", {"calm_share": -0.7}) == (
        "Overlaps with calm time",
        "more daytime stress usually comes with less calm time, so this result can't "
        "tell how much comes from each.",
    )
    assert pair_line("earlier", {"hours_awake": 0.6}) == (
        "Overlaps with hours awake",
        "going to bed earlier usually also means being awake fewer hours that day, so "
        "this result can't tell how much comes from each.",
    )
    assert pair_line("hours_awake", {"bedtime": 0.6}) == (
        "Overlaps with your bedtime",
        "being awake longer usually also means going to bed later, so this result "
        "can't tell how much comes from each.",
    )
    assert pair_line("bb_hr", {"bb_stress": 0.6, "bb_steps_k": 0.55}) == (
        "Overlaps with stress before bed and steps before bed",
        "a higher heart rate before bed usually comes with more stress before bed and "
        "more steps before bed, so this result can't tell how much comes from each.",
    )


def test_the_upload_window_says_what_it_read():
    """Every file found; a missing file and what goes without it; a short export."""
    files = {
        "sleepmodel.csv",
        "daytimestress.csv",
        "heartrate.csv",
        "stepcount.csv",
        "dailysleep.csv",
        "importedheartrate.csv",
    }
    first, last = date(2026, 1, 3), date(2026, 9, 29)
    assert loaded(269, first, last, files) == [
        "Read 269 nights, Jan 3 to Sep 29, 2026.",
        "Found all 6 files.",
    ]
    assert loaded(269, first, last, files - {"importedheartrate.csv"}) == [
        "Read 269 nights, Jan 3 to Sep 29, 2026.",
        "Found 5 of the 6 files: no watch heart rate, so there's no workouts row.",
    ]
    assert loaded(45, date(2026, 8, 16), last, {"sleepmodel.csv", "stepcount.csv"}) == [
        "Read 45 nights, Aug 16 to Sep 29, 2026.",
        "Found 2 of the 6 files: no stress readings, so there are no stress or calm "
        "rows; no heart rate, so there's no heart rate before bed row; no sleep "
        "scores, so sleep score isn't in the menu; no watch heart rate, so there's no "
        "workouts row.",
        "Most rows need 60 nights, so most will say not enough data yet.",
    ]


def test_a_short_export_says_why_nothing_shows():
    """The list's line and box 3's sentence for an export with too few nights."""
    assert short_line(45) == (
        "Your export has 45 nights. Every row needs at least 60, so none has a result "
        "yet."
    )
    assert short_sentence(45, date(2026, 8, 16), date(2026, 9, 29)) == (
        "Your export has 45 nights, Aug 16 to Sep 29, 2026."
    )


def test_an_empty_list_says_why():
    """Hide weak links hid every row; the date range is short; or no row has a result,
    with the reasons from under the list."""
    reasons = ["Workouts: not enough data (45 of the 60 nights it needs)."]
    assert empty_list(90, "Last 3 months", True, reasons) == (
        "Hide weak links hid every row: none has strong or some evidence in this date "
        "range."
    )
    assert empty_list(50, "Last 3 months", False, reasons) == (
        "The last 3 months have 50 nights. Every row needs at least 60, so none has a "
        "result yet."
    )
    assert empty_list(45, None, False, reasons) == short_line(45)
    assert empty_list(90, "Last 3 months", False, reasons) == (
        "No row has a result in this date range yet. Workouts: not enough data (45 of "
        "the 60 nights it needs)."
    )


def test_a_single_night_is_one_night_on_one_date():
    """An export of one night says "1 night" and gives its date once, everywhere."""
    night = date(2026, 9, 29)
    assert loaded(1, night, night, {"sleepmodel.csv"})[0] == (
        "Read 1 night, Sep 29, 2026."
    )
    assert data_range(1, night, night) == "Data range · 1 night, Sep 29, 2026"
    assert short_line(1).startswith("Your export has 1 night. ")
    assert short_sentence(1, night, night) == "Your export has 1 night, Sep 29, 2026."
    assert data_range(269, date(2026, 1, 3), night) == (
        "Data range · 269 nights, Jan 3 to Sep 29, 2026"
    )


def test_dates_across_two_years_give_both_years():
    """An export that starts in one year and ends in the next names both years."""
    assert span(date(2025, 3, 4), date(2026, 9, 29)) == "Mar 4, 2025 to Sep 29, 2026"


@pytest.mark.parametrize(
    "outcome, x, shown",
    [
        ("rem_min", 51.415625, "51.4 min"),
        ("asleep_min", 284.453125, "4.7 h"),
        ("average_hrv", 37.46875, "37.5 ms"),
        ("lowest_heart_rate", 54.125, "54.1 bpm"),
        ("wake_h", 12.884896, "12:53 AM"),
        ("sleep_score", 61.532051, "61.5"),
        ("efficiency", 88.194124, "88.2%"),
    ],
)
def test_page_2_shows_each_average_to_one_decimal(outcome, x, shown):
    """Page 2's averages: one decimal, time asleep in hours, the wake-up as a clock."""
    assert period_value(outcome, x) == shown


@pytest.mark.parametrize(
    "outcome, first, second, shown",
    [
        ("rem_min", 51.415625, 47.169725, "−4.2 min"),
        # 4.7 h and 4.9 h are shown, so +12 min, though the averages differ by 12.04.
        ("asleep_min", 284.453125, 296.490826, "+12 min"),
        ("wake_h", 12.884896, 13.836544, "+57 min"),
        ("sleep_score", 61.532051, 64.4, "+2.9 points"),
        ("efficiency", 88.194124, 88.137579, "−0.1 points"),
        ("average_hrv", 37.46875, 35.660551, "−1.8 ms"),
        ("rem_min", 50.04, 49.96, "0.0 min"),
    ],
)
def test_page_2s_change_matches_the_two_numbers_shown(outcome, first, second, shown):
    """Period 2 minus period 1, from the numbers as shown, with a real minus sign."""
    assert period_change(outcome, first, second) == shown


def test_page_2_says_when_a_sleep_measure_has_fewer_nights():
    """Sleep score names why its nights are fewer; another measure says Oura left it
    out."""
    assert fewer_nights("sleep_score", [156, 105]) == (
        "Sleep score: 156 and 105 nights. Oura gave no score on some nights."
    )
    assert fewer_nights("average_hrv", [150, 109]) == (
        "HRV: 150 and 109 nights. Oura left it out on some nights."
    )

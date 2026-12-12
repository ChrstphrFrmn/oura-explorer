"""Tests for the top card's and page 2's numbers, each one database query, on the demo
export."""

from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from oura_explorer import summary
from oura_explorer.load import folder_files, load_files, sql
from oura_explorer.wording import MEASURES

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"


@pytest.fixture(scope="module")
def con():
    """The demo export, loaded once for these tests."""
    return load_files(folder_files(DEMO_EXPORT))


def test_average_night_covers_only_the_periods_the_export_spans(con):
    """269 nights from Jan 3 to Sep 29: all time, 6 months and 30 days, but no year."""
    periods = dict(summary.average_night(con, "rem_min"))
    assert list(periods) == ["All time", "6 months", "30 days"]
    assert [round(v, 1) for v in periods.values()] == [49.7, 48.0, 44.0]


def nights_in_a_row(count):
    """A database with count nights in a row from Sep 1, 2026, each with every sleep
    measure at 50."""
    nights = pd.DataFrame(50.0, index=range(count), columns=list(MEASURES))
    nights.insert(0, "night", pd.date_range("2026-09-01", periods=count).date)
    con = duckdb.connect()
    con.from_df(nights).create("nightly")
    con.execute(sql("measures"))
    return con


@pytest.mark.parametrize("count, shown", [(29, False), (30, True)])
def test_thirty_nights_in_a_row_give_a_30_day_average(count, shown):
    """The first and last nights both count, so 30 nights in a row cover 30 days."""
    periods = [
        period for period, _ in summary.average_night(nights_in_a_row(count), "rem_min")
    ]
    assert ("30 days" in periods) == shown


def test_usual_range_is_the_middle_half_of_the_nights(con):
    """REM's 25th and 75th percentiles."""
    assert summary.usual_range(con, "rem_min") == pytest.approx((36.5, 61.0))


def test_weeks_run_monday_to_sunday_dated_by_sunday(con):
    """The first week holds Jan 3 and 4, 2026, and is dated Sunday, Jan 4."""
    weeks = summary.weekly(con, "rem_min")
    assert str(weeks["week"].iloc[0].date()) == "2026-01-04"
    assert weeks["average"].iloc[0] == pytest.approx(57.25)


def test_months_are_dated_by_their_first_day(con):
    """Nine months, January to September, the first dated Jan 1."""
    months = summary.monthly(con, "rem_min")
    assert len(months) == 9
    assert str(months["month"].iloc[0].date()) == "2026-01-01"


def test_nights_of_the_week(con):
    """REM is highest on Monday nights, about 54 minutes, but no night of the week
    stands out clearly. The final wake-up does differ: weekend nights end later."""
    days, differ = summary.by_weekday(con, "rem_min")
    assert list(days["day"]) == list(range(1, 8))
    assert days["average"].idxmax() == 0
    assert days["average"].iloc[0] == pytest.approx(54.1, abs=0.05)
    assert differ is False
    assert summary.by_weekday(con, "wake_h")[1] is True


def test_hard_level_and_normal_bedtime(con):
    """The hard heart rate (80% of the top 0.5% level), and the normal bedtime as of
    the last night and as of a date range ending Mar 19."""
    assert summary.hard_level(con) == 142
    # 8:05 PM and 7:41 PM, in hours after noon, to the nearest minute.
    last, march = date(2026, 9, 29), date(2026, 3, 19)
    assert summary.normal_bedtime(con, last) == pytest.approx(8 + 5 / 60, abs=1 / 120)
    assert summary.normal_bedtime(con, march) == pytest.approx(7 + 41 / 60, abs=1 / 120)
    # It needs 5 nights in the 60 days before, so Jan 5 has none yet.
    assert summary.normal_bedtime(con, date(2026, 1, 5)) is None


def test_a_period_gives_each_sleep_measures_average_and_its_nights(con):
    """His split (Dec 11): his working stretch, Jan 3 to Jun 12, against after it, Jun
    13 to Sep 29. Both end dates count. Sleep score has fewer nights than the period
    holds, because Oura gave no score on some."""
    count, first = summary.period(con, date(2026, 1, 3), date(2026, 6, 12))
    assert count == 160
    assert first["rem_min"] == pytest.approx((51.415625, 160))
    assert first["wake_h"] == pytest.approx((12.884896, 160))
    assert first["sleep_score"] == pytest.approx((61.532051, 156))
    count, second = summary.period(con, date(2026, 6, 13), date(2026, 9, 29))
    assert count == 109
    assert second["rem_min"] == pytest.approx((47.169725, 109))
    assert second["sleep_score"][1] == 105
    assert set(first) == set(second) == set(MEASURES)  # GROUP BY gives no set order


def test_a_period_of_one_night_or_none(con):
    """One date gives that night alone; dates outside the export give nothing."""
    count, one = summary.period(con, date(2026, 9, 29), date(2026, 9, 29))
    assert count == 1 and one["rem_min"][1] == 1
    assert summary.period(con, date(2025, 1, 1), date(2025, 12, 31)) == (0, {})

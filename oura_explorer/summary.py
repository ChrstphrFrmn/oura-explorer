"""The top card's numbers for one sleep measure, each from one small database query,
and whether the nights of the week clearly differ."""

import math

import numpy as np

from oura_explorer.bars import newey_west
from oura_explorer.load import sql


def average_night(con, measure):
    """The measure's average night: all time, then each recent period the export covers.

    Returns (period, average) pairs, longest period first.
    """
    return con.cursor().execute(sql("average_night"), {"measure": measure}).fetchall()


def usual_range(con, measure):
    """The middle half of the nights for the measure: its 25th and 75th percentiles."""
    return con.cursor().execute(sql("usual_range"), {"measure": measure}).fetchone()


def weekly(con, measure):
    """The measure's weekly averages, as a data frame of weeks dated by their Sunday."""
    return con.cursor().execute(sql("weekly"), {"measure": measure}).df()


def monthly(con, measure):
    """The measure's monthly averages, as a data frame of months (dated by their first
    day)."""
    return con.cursor().execute(sql("monthly"), {"measure": measure}).df()


def period(con, start, end):
    """Page 2's numbers for the nights from start to end (both counted): how many
    nights the period holds, and each sleep measure's average and the nights it has a
    value on.

    Returns the count and {measure: (average, nights)}. A measure with no value in the
    period is left out, and every measure is when the period holds no nights.
    """
    rows = con.cursor().execute(sql("period"), {"start": start, "end": end}).fetchall()
    count = rows[0][3] if rows else 0
    return count, {measure: (average, nights) for measure, average, nights, _ in rows}


def by_weekday(con, measure):
    """The average for each night of the week, and whether the nights clearly differ.

    A night is named by the day it starts on, as the weekend row names it. The test,
    decided before it was run: the measure on six night-of-the-week indicators (Monday
    the base), Newey-West standard errors with 7 lags as for the rows, nights in date
    order, and a joint Wald test that all seven averages are equal (chi-square with 6
    degrees of freedom). They clearly differ when p < 0.05.

    Returns a data frame of days (Monday is 1) and averages, and True or False, or None
    when some night of the week has too few nights to test.
    """
    nights = con.cursor().execute(sql("weekday"), {"measure": measure}).df()
    days = nights.groupby("day", as_index=False)["value"].mean()
    days = days.rename(columns={"value": "average"})
    if nights["day"].value_counts().reindex(range(1, 8), fill_value=0).min() < 2:
        return days, None
    y = nights["value"].to_numpy(float)
    X = np.column_stack(
        [np.ones(len(y))]
        + [(nights["day"] == day).to_numpy(float) for day in range(2, 8)]
    )
    bread = np.linalg.inv(X.T @ X)
    slopes = bread @ X.T @ y
    scores = X * (y - X @ slopes)[:, None]
    covariance = bread @ newey_west(scores) @ bread
    gaps = slopes[1:]
    half = gaps @ np.linalg.solve(covariance[1:, 1:], gaps) / 2
    p = math.exp(-half) * (1 + half + half**2 / 2)
    return days, bool(p < 0.05)


def hard_level(con):
    """The lowest heart rate that counts as hard, in bpm, or None without a watch."""
    found = con.cursor().execute(sql("hard_level")).fetchone()[0]
    return None if found is None else int(found)


def normal_bedtime(con, last):
    """The person's normal bedtime as of the night last, in hours after noon, or None
    when no night up to then has one yet."""
    found = con.cursor().execute(sql("normal_bedtime"), {"last": last}).fetchone()
    return None if found is None else found[0]

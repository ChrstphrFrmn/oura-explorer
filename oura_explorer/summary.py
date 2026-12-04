"""The top card's numbers for one sleep measure, each from one small database query."""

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
    """The measure's weekly averages, as a data frame of weeks (dated by their Sunday)."""
    return con.cursor().execute(sql("weekly"), {"measure": measure}).df()


def hard_level(con):
    """The lowest heart rate that counts as hard, in bpm, or None without a watch."""
    found = con.cursor().execute(sql("hard_level")).fetchone()[0]
    return None if found is None else int(found)


def normal_bedtime(con, last):
    """The person's normal bedtime as of the night last, in hours after noon."""
    return con.cursor().execute(sql("normal_bedtime"), {"last": last}).fetchone()[0]

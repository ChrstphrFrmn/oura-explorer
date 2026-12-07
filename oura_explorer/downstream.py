"""Downstream: what a night's sleep may affect the next day.

Each row is one next-day thing. Like the bars, it compares nights at most 15 days apart:
it fits the next day's value on the night's sleep measure, over every pair of nights,
matched on everything from before the person fell asleep. That's every Upstream bar's
columns for that night, which includes the row's own value that day. A row isn't
matched on other next-day things, or on the night's other sleep measures. How sure a
row is comes from made-up next-day values with no link to the sleep measure, as for
the bars (bars.Null).
"""

from typing import NamedTuple

import numpy as np
import pandas as pd

from oura_explorer.bars import (
    BARS,
    COMPARISONS,
    MAIN,
    MATCHED_AS,
    MIN_NIGHTS,
    MIN_PAIRED_YES,
    Design,
    benjamini_hochberg,
    day_numbers,
    in_a_pair,
    label,
    lookalikes,
    steady,
)

# How much more of each sleep measure a Downstream row is "per": a round number close
# to how much it usually changes from one night to the next, such as 15 more minutes of
# REM or 10 ms higher HRV.
SLEEP_UNITS = {
    "rem_min": 15.0,
    "asleep_min": 60.0,
    "deep_min": 15.0,
    "average_hrv": 10.0,
    "lowest_heart_rate": 3.0,
    "average_heart_rate": 4.0,
    "latency_min": 5.0,
    "wake_h": 1.0,
    "sleep_score": 10.0,
    "efficiency": 3.0,
}
# Where a row's own value that night sits among what it's matched on, when it isn't the
# row's own column: the bedtime row's is in the bedtime bar's later side.
OWN_COLUMN = {"dev": "later"}


class Row(NamedTuple):
    """A next-day thing: what its value is multiplied by to show it in its own unit
    (such as points of the readings), and whether it's yes/no."""

    shown: float
    yes_no: bool


ROWS = {
    "stress_share": Row(100.0, False),  # points of the readings
    "calm_share": Row(100.0, False),  # points of the readings
    "steps_ph": Row(1.0, False),  # steps an hour
    "hard_min": Row(1.0, False),  # hard minutes
    "napped": Row(100.0, True),  # percentage points more likely
    "dev": Row(60.0, False),  # minutes later than normal
    "bb_stress": Row(100.0, False),  # points of the readings
    "bb_hr": Row(1.0, False),  # bpm
    "bb_steps_k": Row(1000.0, False),  # steps
    "evening_nap": Row(100.0, True),  # percentage points more likely
}


def next_day(nightly, column):
    """Each night's next-day value of a column: its value in the next night's row.

    Night d's next day starts when night d ends, so its day, bedtime and last hours
    before bed are in the row for night d + 1.
    """
    return nightly[column].reindex(nightly.index + pd.Timedelta(days=1)).to_numpy()


def matched_columns(nightly):
    """Every Upstream bar's columns for a night: what each row is matched on."""
    corr = lookalikes(nightly)
    return [
        column for bar in corr.index for column in MATCHED_AS.get(bar, BARS[bar].terms)
    ]


def row_nights(nightly, outcome, column, matched):
    """The nights behind a row, and the usable nights it loses.

    A night is usable when it has the sleep measure (in steps of SLEEP_UNITS), what
    the row is matched on and the row's next-day value (as next). A usable night with
    no other usable night within 15 days is lost.
    """
    unit = SLEEP_UNITS[outcome]
    frame = pd.concat([nightly[outcome] / unit, nightly[matched]], axis=1)
    frame = frame.assign(next=next_day(nightly, column)).dropna()
    in_pair = in_a_pair(frame.index)
    return frame[in_pair], frame.index[~in_pair]


def row_design(nights, compare=MAIN):
    """The fit behind a row on its nights (from row_nights): its columns, which are the
    sleep measure and then what it's matched on, and the Design comparing them the
    compare way. Raises LinAlgError when the columns change together."""
    way = COMPARISONS[compare]
    columns = nights.drop(columns="next")
    reach = way.reach(way.place(nights.index))
    return columns, Design(columns.to_numpy(float), reach, day_numbers(nights.index))


def row_name(outcome, column, compare=MAIN):
    """What a row's made-up next-day values are named after: the page's own name for
    the 15-day comparison, so its odds never move, with the way added for the others."""
    name = f"{outcome} next day {column}"
    return name if compare == MAIN else f"{name} {compare}"


def fit_row(nightly, outcome, column, matched, compare=MAIN):
    """One row: the nights behind it and, if there are enough, its estimate.

    compare names one of COMPARISONS; every way uses the same nights (row_nights). A
    yes/no row also counts its nights followed by a yes, and own_held says whether the
    row's own value that night is among what it's matched on. With enough nights, a
    row whose sleep measure doesn't change between the nights compared gets no
    estimate, and one whose columns change together so that nothing can be told apart
    is marked tied. The odds' made-up outcomes are named after the sleep measure, the
    row and the way (row_name).
    """
    row, way = ROWS[column], COMPARISONS[compare]
    nights, lost = row_nights(nightly, outcome, column, matched)
    result = {
        "nights": len(nights),
        "lost": [f"{night:%Y-%m-%d}" for night in lost],
        "own_held": OWN_COLUMN.get(column, column) in matched,
    }
    enough = len(nights) >= MIN_NIGHTS
    if row.yes_no:
        result["yes"] = int((nights["next"] == 1).sum())
        place = way.place(nights.index)
        result["paired_yes"] = way.paired_yes(nights["next"].to_numpy(), place)
        enough = enough and result["paired_yes"] >= MIN_PAIRED_YES
    if enough:
        y = nights["next"].to_numpy(float) * row.shown
        try:
            _, design = row_design(nights, compare)
        except np.linalg.LinAlgError:
            result["tied"] = True
        else:
            found = design.estimate(0, y, row_name(outcome, column, compare))
            if found is not None:
                result["estimate"] = found
    return result


def downstream(nightly, outcome, compare=MAIN):
    """Every Downstream row for one sleep measure, labelled together.

    Labels use Benjamini-Hochberg across the rows, as for the bars. A row whose
    next-day thing this export doesn't have (workouts without a watch) is left out;
    a row with too few nights, or a nap row with too few nights to pair, gets no
    estimate: not enough data. compare names one of COMPARISONS; the page uses MAIN.
    """
    matched = matched_columns(nightly)
    rows = {
        column: fit_row(nightly, outcome, column, matched, compare)
        for column in ROWS
        if nightly[column].nunique() > 1
    }
    tested = [row["estimate"] for row in rows.values() if "estimate" in row]
    for result, q in zip(tested, benjamini_hochberg([r["p"] for r in tested])):
        result["q"], result["label"] = float(q), label(q, result["p"])
    return rows


def next_day_every_way(nightly, outcome, known=None):
    """Each row worked out every way of comparing nights, and whether its link holds
    (bars.steady), as bars.every_way does for the Upstream list. known holds lists
    already worked out, by way, such as the page's own."""
    known = known or {}
    ways = {
        way: known[way] if way in known else downstream(nightly, outcome, way)
        for way in COMPARISONS
    }
    result = {}
    for column in ways[MAIN]:
        found = {
            way: rows.get(column, {}).get("estimate") for way, rows in ways.items()
        }
        result[column] = {"ways": found, "steady": steady(found)}
    return result

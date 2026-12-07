"""The Advanced view's numbers: the whole regression behind one row.

A row in the list is one line of a regression: for Upstream, its own factor's; for
Downstream, the sleep measure's. The Advanced view shows every line of it, as the page
compares nights (within 15 days): the row's own line and each thing it takes into
account, each with its best guess, 95% CI and odds
in its own steps (per hour, per 10 points and so on); the nights; R², the share of the
changes between the nights compared that the lines account for; and the row's own best
guess without each thing it takes into account, one at a time. Every line's odds come
from its own made-up outcomes (bars.Design.estimate), none from the normal curve. The
row's own line is named as in the list, so it gets the list's numbers exactly.
"""

import numpy as np

from oura_explorer.bars import (
    BARS,
    COMPARISONS,
    MAIN,
    MATCHED_AS,
    Design,
    bar_design,
    bar_nights,
    day_numbers,
    held,
    lookalikes,
)
from oura_explorer.downstream import (
    ROWS,
    matched_columns,
    row_design,
    row_name,
    row_nights,
)


def step(column):
    """How much of a column one step of its line is: its bar's unit (the clock bedtime,
    which only goes with the bedtime bar's sides, is per hour)."""
    return next((spec.unit for spec in BARS.values() if column in spec.terms), 1.0)


def in_steps(found, size):
    """An estimate in steps of size of its column: a slope per unit times size."""
    scaled = {key: found[key] * size for key in ("effect", "se", "low", "high")}
    return {**found, **scaled}


def r_squared(columns, y, design):
    """The share of the changes in y between the nights compared that the fit's lines
    account for: 1 minus the leftover changes over y's own."""
    slopes, _ = design.fit(y)
    left = y - columns.to_numpy(float) @ np.nan_to_num(slopes)
    changes = float(y @ design.compare(y[:, None])[:, 0])
    return 1 - float(left @ design.compare(left[:, None])[:, 0]) / changes


def lines(columns, y, design, own, name):
    """Every line of a fit with its own odds, in its own steps: {column: estimate}.
    own lists the row's own columns, already in their steps; name(column) is what a
    line's made-up outcomes are named after. A column that never changes between the
    nights compared has no line."""
    found = {}
    for k, column in enumerate(columns):
        each = design.estimate(k, y, name(column))
        if each is not None:
            found[column] = in_steps(each, 1.0 if column in own else step(column))
    return found


def without(columns, y, nights, things, own):
    """The row's own best guesses without each thing it takes into account, one at a
    time: {column: {own column: best guess}}, for every column of the thing left out.
    things maps each thing to its columns."""
    reach = COMPARISONS[MAIN].reach(COMPARISONS[MAIN].place(nights.index))
    days = day_numbers(nights.index)
    moved = {}
    for dropped in things.values():
        kept = [column for column in columns if column not in dropped]
        slopes, _ = Design(columns[kept].to_numpy(float), reach, days).fit(y)
        guesses = {column: float(slopes[kept.index(column)]) for column in own}
        moved.update({column: guesses for column in dropped if column in columns})
    return moved


def bar_table(nightly, outcome, bar, corr):
    """The whole regression behind an Upstream bar, compared within 15 days.

    Call it for a bar that has terms in the list (bars.fit_bar). Returns the nights,
    R², every line ({column: estimate}, the bar's own terms first) and the bar's terms'
    best guesses without each bar it's matched on (without).
    """
    own = list(BARS[bar].terms)
    nights, _ = bar_nights(nightly, outcome, bar, corr)
    columns, design = bar_design(nights, bar, corr)
    y = nights[outcome].to_numpy(float)

    def name(column):
        """The list's name for the bar's own terms; the bar's and the column's for the
        rest."""
        if column in own:
            return f"{outcome} {column} {MAIN}"
        return f"{outcome} {bar} {MAIN} line {column}"

    things = {o: list(MATCHED_AS.get(o, BARS[o].terms)) for o in held(bar, corr)}
    return {
        "nights": len(nights),
        "r2": r_squared(columns, y, design),
        "lines": lines(columns, y, design, own, name),
        "without": without(columns, y, nights, things, own),
    }


def next_day_table(nightly, outcome, column):
    """The whole regression behind a Downstream row, compared within 15 days.

    Call it for a row with an estimate (downstream.fit_row). Returns the nights, R²,
    every line ({column: estimate}, the sleep measure first, per its step) and the
    sleep measure's best guess without each Upstream bar the row is matched on.
    """
    nights, _ = row_nights(nightly, outcome, column, matched_columns(nightly))
    columns, design = row_design(nights)
    y = nights["next"].to_numpy(float) * ROWS[column].shown
    page = row_name(outcome, column)

    def name(line):
        """The page's name for the sleep measure's line; the row's and the column's for
        the rest."""
        return page if line == outcome else f"{page} line {line}"

    things = {
        bar: list(MATCHED_AS.get(bar, BARS[bar].terms))
        for bar in lookalikes(nightly).index
    }
    return {
        "nights": len(nights),
        "r2": r_squared(columns, y, design),
        "lines": lines(columns, y, design, [outcome], name),
        "without": without(columns, y, nights, things, [outcome]),
    }

"""What box 3 and the list say for Downstream: what a night's sleep measure is linked to
the next day.

Fixed sentences filled in with the engine's numbers, like the Upstream box (wording.py),
whose number rules, label meanings and notes they share. The sleep measure starts the
sentence, and the next-day thing is the result.
"""

from typing import NamedTuple

from oura_explorer.bars import MIN_NIGHTS, MIN_PAIRED_YES
from oura_explorer.wording import (
    FACTORS,
    MEANING,
    MEASURE_AXIS,
    MEASURES,
    OVERLAP_FACTORS,
    OVERLAP_MEASURES,
    OVERLAP_NOTE,
    TIED_WHY,
    UNCHANGED_WHY,
    Box,
    ChartWords,
    ranged,
    rounded,
)

# The finding's start: its amount is the engine's step for the sleep measure.
STEP = {
    "rem_min": "Every extra 15 minutes of REM",
    "asleep_min": "Every extra hour of sleep",
    "deep_min": "Every extra 15 minutes of deep sleep",
    "average_hrv": "Every 10 ms increase in your HRV",
    "lowest_heart_rate": "Every 3 bpm increase in your lowest heart rate",
    "average_heart_rate": "Every 4 bpm increase in your average heart rate",
    "latency_min": "Every extra 5 minutes it takes you to fall asleep",
    "wake_h": "Every hour you wake up later",
    "sleep_score": "Every 10-point increase in your sleep score",
    "efficiency": "Every 3 percentage point increase in your sleep efficiency",
}
# How "How the nights were compared" starts.
SUBJECT = {
    "rem_min": "A night with more REM",
    "asleep_min": "A night with more sleep",
    "deep_min": "A night with more deep sleep",
    "average_hrv": "A night with a higher HRV",
    "lowest_heart_rate": "A night with a higher lowest heart rate",
    "average_heart_rate": "A night with a higher average heart rate",
    "latency_min": "A night you take longer to fall asleep",
    "wake_h": "A night that ends later",
    "sleep_score": "A night with a higher sleep score",
    "efficiency": "A night with higher sleep efficiency",
}


class NextDay(NamedTuple):
    """How a Downstream row is worded.

    kind picks the sentence's shape: a level ("calm time roughly 1.5 points higher"),
    a count ("roughly 15 more steps per hour"), a chance (the nap rows) or a bedtime.
    thing ends the no-clear-link sentence; own is the row's own value that day, which
    the comparison takes into account; axis is the chart's side label. A level names
    its noun, a count may add a tail, and a nap row names its nap and its yes nights.
    """

    title: str
    short: str
    line: str
    kind: str
    unit: str
    up: str
    down: str
    when: str
    thing: str
    own: str
    axis: str
    noun: str = ""
    tail: str = ""
    nap: str = ""
    count: str = ""
    data: str = ""


ROWS = {
    "stress_share": NextDay(
        "Daytime stress the next day",
        "Daytime stress",
        "The percentage of ring readings showing high stress the next day, from "
        "wake-up until 3 hours before your normal bedtime.",
        "level",
        "points",
        "higher",
        "lower",
        "the next day",
        "your daytime stress the next day",
        "your daytime stress that day",
        "Daytime stress the next day, % of readings",
        noun="daytime stress",
    ),
    "calm_share": NextDay(
        "Calm time the next day",
        "Calm time",
        "The percentage of ring readings showing calm the next day, from wake-up "
        "until 3 hours before your normal bedtime.",
        "level",
        "points",
        "higher",
        "lower",
        "the next day",
        "your calm time the next day",
        "your calm time that day",
        "Calm time the next day, % of readings",
        noun="calm time",
    ),
    "steps_ph": NextDay(
        "Steps the next day",
        "Steps",
        "Your steps per hour the next day, from wake-up to 3 hours before your normal "
        "bedtime.",
        "count",
        "steps per hour",
        "more",
        "fewer",
        "the next day",
        "your steps the next day",
        "your steps that day",
        "Steps per hour the next day",
    ),
    "hard_min": NextDay(
        "Workouts the next day",
        "Workouts",
        FACTORS["hard_min"].line.replace(
            "at a hard level:", "at a hard level the next day:"
        ),
        "count",
        "minutes at a hard heart rate",
        "more",
        "fewer",
        "the next day",
        "your workouts the next day",
        "your workouts that day",
        "Minutes at a hard heart rate the next day",
    ),
    "napped": NextDay(
        "Daytime nap the next day",
        "Daytime nap",
        FACTORS["napped"].line,
        "chance",
        "percentage points",
        "higher",
        "lower",
        "the next day",
        "your chance of taking a daytime nap the next day",
        "whether you took a daytime nap that day",
        "Chance of a daytime nap the next day",
        nap="a daytime nap",
        count="followed by a daytime nap",
        data="your naps the next day",
    ),
    "dev": NextDay(
        "Bedtime the next night",
        "Bedtime",
        "How much later or earlier than your normal bedtime you went to bed the next "
        "night. Normal is your average bedtime over the 60 days before that night, "
        "lately about {normal}.",
        "bedtime",
        "minutes",
        "later",
        "earlier",
        "the next night",
        "your bedtime the next night",
        "your bedtime that night",
        "Bedtime the next night, compared with your normal bedtime",
    ),
    "bb_stress": NextDay(
        "Stress before bed the next night",
        "Stress before bed",
        "The percentage of ring readings showing stress in the 2 hours before you went "
        "to bed the next night.",
        "level",
        "points",
        "higher",
        "lower",
        "the next night",
        "your stress before bed the next night",
        "your stress before bed that night",
        "Stress before bed the next night, % of readings",
        noun="stress before bed",
    ),
    "bb_hr": NextDay(
        "Heart rate before bed the next night",
        "Heart rate before bed",
        "Your average heart rate in the last 2 hours before bed the next night.",
        "level",
        "bpm",
        "higher",
        "lower",
        "the next night",
        "your heart rate before bed the next night",
        "your heart rate before bed that night",
        "Heart rate before bed the next night, bpm",
        noun="a heart rate before bed",
    ),
    "bb_steps_k": NextDay(
        "Steps before bed the next night",
        "Steps before bed",
        "Your steps in the last 3 hours before bed the next night.",
        "count",
        "steps",
        "more",
        "fewer",
        "the next night",
        "your steps before bed the next night",
        "your steps before bed that night",
        "Steps before bed the next night",
        tail=" before bed",
    ),
    "evening_nap": NextDay(
        "Evening nap the next day",
        "Evening nap",
        FACTORS["evening_nap"].line,
        "chance",
        "percentage points",
        "higher",
        "lower",
        "the next day",
        "your chance of taking an evening nap the next day",
        "whether you took an evening nap that day",
        "Chance of an evening nap the next day",
        nap="an evening nap",
        count="followed by an evening nap",
        data="your naps the next day",
    ),
}
RANK = {"Strong evidence": 0, "Some evidence": 1, "No clear link": 2}
# The list's value for a row with enough nights but no result (downstream.fit_row).
CANT_WORK_OUT = "can't be worked out on these nights"
# Box 3 when no row has a result, and not every row is short of nights (okayed Dec 6).
NO_ROW_RESULT = (
    "No row on this list has a result yet. The list says why next to each row."
)


def every(outcome):
    """'every extra 15 minutes of REM': the step, mid-sentence."""
    return STEP[outcome][0].lower() + STEP[outcome][1:]


def per_step(outcome):
    """'for every extra 15 minutes of REM': what the best guess is per."""
    return "for " + every(outcome)


def heads(outcome):
    """The list's three column titles."""
    return ["The next day", "After " + every(outcome), "How sure"]


def direction(row, x):
    """The row's direction word for a size: 'higher' or 'lower', 'more' or 'fewer'."""
    return row.up if x > 0 else row.down


def sized(row, number, way):
    """A size with its unit and direction: '2.0 percentage points lower', '15 more
    steps per hour'."""
    if row.kind == "count":
        return f"{number} {way} {row.unit}{row.tail}"
    return f"{number} {row.unit} {way}"


def both_ways(row, low, high):
    """A range that runs from one direction to the other."""
    if row.kind == "count":
        return f"{low} {row.down} and {high} {row.up} {row.unit}{row.tail}"
    return f"{low} {row.unit} {row.down} and {high} {row.unit} {row.up}"


def result(row, number, way):
    """The finding's second half, after 'is associated with'."""
    if row.kind == "chance":
        return (
            f"a roughly {number} percentage point {way} chance of taking {row.nap} "
            f"{row.when}"
        )
    if row.kind == "count":
        return f"roughly {number} {way} {row.unit}{row.tail} {row.when}"
    if row.kind == "bedtime":
        return f"going to bed roughly {number} minutes {way} {row.when}"
    return f"{row.noun} roughly {number} {row.unit} {way} {row.when}"


def meaning(label, tested):
    """What the label means, with how many rows were tested."""
    rows = "row" if tested == 1 else "rows"
    if label == "Strong evidence":
        return (
            "A result this strong would be unusual by chance, even with "
            f"{tested} {rows} tested."
        )
    if label == "Some evidence":
        return (
            "A result this strong would be unusual in a single test. Across the "
            f"{tested} {rows} tested, a result like this could turn up by chance."
        )
    return MEANING[label]


def not_enough(outcome, row, found):
    """Why a row has no result: too few nights, too few nights followed by a nap, or
    both; with enough, a sleep measure that never changes or factors that change
    together."""
    why = []
    if found["nights"] < MIN_NIGHTS:
        why.append(
            f"You have {found['nights']} of the {MIN_NIGHTS} nights needed for this "
            f"comparison. A night counts when it has data for your "
            f"{MEASURES[outcome].name}, for {row.data or row.thing} and for the "
            "factors the comparison takes into account. It also needs another night "
            "like that within 15 days."
        )
    if row.kind == "chance" and found["paired_yes"] < MIN_PAIRED_YES:
        why.append(
            f"You {'also ' if why else ''}have {found['paired_yes']} of the "
            f"{MIN_PAIRED_YES} nights {row.count} that this comparison needs. Every "
            f"one has to be paired with a night not {row.count}, no more than 15 days "
            "away."
        )
    if not why:
        reason = TIED_WHY if found.get("tied") else UNCHANGED_WHY
        thing = f"your {MEASURES[outcome].name}"
        why.append(reason.format(n=found["nights"], thing=thing))
    return " ".join(why)


def box(outcome, column, found, tested, normal, hard):
    """Box 3 for one Downstream row.

    found is the engine's labelled result for the row (from downstream), tested how
    many rows have a result, normal the normal bedtime as a clock time and hard the
    hard heart rate.
    """
    row = ROWS[column]
    title, line = row.title, row.line.format(normal=normal, hard=hard)
    estimate = found.get("estimate")
    if estimate is None:
        why = not_enough(outcome, row, found)
        return Box(title, line, "Not enough data yet.", "Not enough data", why=why)
    x, low, high, label = (estimate[k] for k in ("effect", "low", "high", "label"))
    if label == "No clear link":
        sentence = f"Your {MEASURES[outcome].name} has no clear link with {row.thing}."
        guess = (
            "close to zero"
            if round(abs(x), 1) == 0
            else f"roughly {sized(row, rounded(x), direction(row, x))}"
        )
        range_ = (
            f"Best guess: {guess} {per_step(outcome)}. A 95% CI puts the range between "
            f"{both_ways(row, ranged(low), ranged(high))}"
        )
    else:
        sentence = (
            f"{STEP[outcome]} is associated with "
            f"{result(row, rounded(x), direction(row, x))}."
        )
        near, far = sorted([abs(low), abs(high)])
        range_ = "A 95% CI puts the range between " + sized(
            row, f"{ranged(near)} and {ranged(far)}", direction(row, x)
        )
    nap = row.kind == "chance"
    including = f", including {found['yes']} {row.count}" if nap else ""
    range_ += f" (based on {found['nights']} nights{including})."
    scale = ""
    if nap:
        share = 100 * found["yes"] / found["nights"]
        scale = f"For scale: {rounded(share)}% of these nights were {row.count}."
    note = ""
    if column in OVERLAP_FACTORS and outcome in OVERLAP_MEASURES:
        note = OVERLAP_NOTE
    including = f", including {row.own}," if found["own_held"] else ","
    compared = (
        f"{SUBJECT[outcome]} is compared with other nights up to 15 days earlier or "
        "later, because your routine can change over the year. The comparison also "
        "takes into account every factor in the Upstream list for that night"
        f"{including} to keep them from explaining the difference."
    )
    return Box(
        title,
        line,
        sentence,
        label,
        f"{label}: {meaning(label, tested)}",
        range_,
        note=note,
        compared=compared,
        scale=scale,
    )


def chart_words(outcome, column, found):
    """The words on a Downstream row's chart, for a row with a result."""
    row, estimate = ROWS[column], found["estimate"]
    x, link = estimate["effect"], estimate["label"] != "No clear link"
    guess = (
        "close to zero"
        if not link and round(abs(x), 1) == 0
        else f"roughly {sized(row, rounded(x), direction(row, x))}"
    )
    best = f"The line is the best guess: {guess} {per_step(outcome)}."
    nights = found["nights"]
    if row.kind == "chance":
        yes = found["yes"]
        return ChartWords(
            row.axis,
            MEASURE_AXIS[outcome],
            f"Every dot is one of the {nights} nights: at the top if {row.nap} "
            f"followed, at the bottom if not. {best}",
            (f"no nap ({nights - yes})", f"followed by a nap ({yes})"),
        )
    return ChartWords(
        row.axis,
        MEASURE_AXIS[outcome],
        f"Every dot is one of the {nights} nights. {best}",
    )


def list_cell(row, x):
    """A row's result in the list: one decimal below 10, no plus or minus sign."""
    if row.kind == "chance":
        return f"{ranged(x)} percentage points {'more' if x > 0 else 'less'} likely"
    return sized(row, ranged(x), direction(row, x))


def list_rows(rows):
    """The Downstream list: rows with a result, most certain first, then the rest.

    rows is the engine's labelled result for each row (from downstream). Returns the
    rows, each with its id, short name, result in words and label, and the summary
    line to show instead of a box when every row lacks data (else "").
    """
    found = [(column, rows[column]) for column in ROWS if column in rows]
    tested = sorted(
        ((c, r) for c, r in found if "estimate" in r),
        key=lambda pair: (RANK[pair[1]["estimate"]["label"]], pair[1]["estimate"]["p"]),
    )
    rest = [(c, r) for c, r in found if "estimate" not in r]
    listed = [
        {
            "id": column,
            "name": ROWS[column].short,
            "value": list_cell(ROWS[column], r["estimate"]["effect"]),
            "label": r["estimate"]["label"],
        }
        for column, r in tested
    ]
    for column, r in rest:
        if r["nights"] < MIN_NIGHTS:
            value = f"{r['nights']} of the {MIN_NIGHTS} nights it needs"
        elif r.get("paired_yes", MIN_PAIRED_YES) < MIN_PAIRED_YES:
            value = f"{r['paired_yes']} of the {MIN_PAIRED_YES} nights it needs"
        else:
            value = CANT_WORK_OUT
        listed.append(
            {
                "id": column,
                "name": ROWS[column].short,
                "value": value,
                "label": "Not enough data",
            }
        )
    summary = ""
    if rest and not tested:
        summary = NO_ROW_RESULT
        if all(r["nights"] < MIN_NIGHTS for _, r in rest):
            low, high = min(r["nights"] for _, r in rest), max(
                r["nights"] for _, r in rest
            )
            have = f"{low}" if low == high else f"{low} to {high}"
            summary = (
                "Not enough data yet for any row on this list. Every row needs "
                f"{MIN_NIGHTS} nights, and in this date range they have {have}."
            )
    return listed, summary

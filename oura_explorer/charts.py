"""Page 1's charts, all drawn with Altair in one style.

Box 3's chart shows every night behind a row as a dot, with the row's best guess as a
line through the dots' middle. A yes/no row's nights sit in two groups, without and
with; the bedtime rows show how far from the normal bedtime each night started. A
Downstream row turns it around: the sleep measure across, the next day's value up, and
on the nap rows the nights in two rows with the chance of a nap as the line.
"""

import json
import math

import altair as alt
import numpy as np
import pandas as pd

from oura_explorer.bars import BARS
from oura_explorer.downstream import ROWS, SLEEP_UNITS
from oura_explorer.wording import clock, half_up

INK, MUTED, GRID = "#161B26", "#545C6B", "#E3E6EC"
DOT, BEST_GUESS, BAND = "#3442B0", "#D85A30", "#EEF0FC"
# The page is laid out at 1280 by 720 and zoomed to fit the window (style.css), so each
# chart has one size, in pixels. A chart left to fit its box would measure the zoomed box
# and draw itself too big.
# The weekly chart, beside the picker.
TREND_WIDTH, TREND_HEIGHT = 457, 143
# Box 3's chart: short enough that the tallest box (a look-alike's bedtime row) fits the
# box without scrolling.
BOX_WIDTH, BOX_HEIGHT = 491, 142
# How a column is shown: multiplied into the unit its axis names.
SHOWN = {
    "stress_share": 100.0,
    "calm_share": 100.0,
    "bb_stress": 100.0,
    "bb_steps_k": 1000.0,
    "asleep_min": 1 / 60,
}
# Hours after noon as a clock time, for the final wake-up time.
CLOCK = "timeFormat(datetime(2000, 0, 1, 12, datum.value * 60), '%-I:%M %p')"


def styled(chart, height, width=BOX_WIDTH):
    """A chart in the page's style, width by height pixels (box 3's width unless given).

    The padding is the chart's own, since Streamlit gives any chart without one 20
    blank pixels at the bottom; 4 at the bottom keeps letters like g whole.
    """
    return (
        chart.properties(
            height=height,
            width=width,
            autosize=alt.AutoSizeParams(type="fit", contains="padding"),
            padding={"left": 0, "right": 4, "top": 2, "bottom": 4},
        )
        .configure(font="Inter, sans-serif", background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=MUTED,
            labelFontSize=11,
            titleColor=INK,
            titleFontSize=11,
            titleFontWeight=600,
            gridColor=GRID,
            domain=False,
            ticks=False,
            labelPadding=4,
        )
        .configure_title(
            fontSize=11, fontWeight=600, color=INK, anchor="start", frame="group"
        )
    )


def round_step(low, high, count=3, steps=(1, 2, 2.5, 5, 10)):
    """A round step that splits low to high into about count parts."""
    raw = (high - low) / count
    base = 10 ** math.floor(math.log10(raw))
    return base * next(m for m in steps if raw <= base * m)


def is_round(x):
    """Whether x is 1, 2 or 5 times a power of 10."""
    return round(x / 10 ** math.floor(math.log10(x)), 6) in (1, 2, 5)


def covering(low, high, start, step):
    """Ticks step apart from the last multiple of start at or under low, past high."""
    ticks = [math.floor(low / start) * start]
    while ticks[-1] < high:
        ticks.append(ticks[-1] + step)
    return ticks


def trend_ticks(low, high):
    """Round ticks from just under low to just over high.

    Three ticks starting half a step in when that works (30, 50, 70 for 33 to 66),
    else ticks on whole steps (20, 30, 40, 50 for 27 to 48).
    """
    step = round_step(low, high, steps=(1, 2, 5, 10))
    if is_round(step / 2):
        ticks = covering(low, high, step / 2, step)
        if len(ticks) <= 3:
            return ticks
    return covering(low, high, step, step)


def clock_labels(outcome):
    """Axis settings that show the final wake-up time as clock times."""
    return {"labelExpr": CLOCK} if outcome == "wake_h" else {}


def y_encoding(values, outcome=None):
    """A number up the side: a scale that hugs the values, round ticks inside.

    For REM, 0 to just over the highest night, with ticks at 0, 50 and 100.
    """
    step = round_step(values.min(), values.max())
    low = math.floor(values.min() / (step / 2)) * step / 2
    high = values.max() + 0.05 * (values.max() - low)
    first, last = math.ceil(low / step), math.floor(high / step)
    return alt.Y(
        "y:Q",
        scale=alt.Scale(domain=[low, high], nice=False),
        axis=alt.Axis(
            title=None,
            values=[step * k for k in range(first, last + 1)],
            **clock_labels(outcome),
        ),
    )


def band_end(outcome, value):
    """One end of the usual range, as the chart's side shows it: a whole number, hours
    to one decimal for time asleep, a clock time for the final wake-up."""
    if outcome == "wake_h":
        return clock(value)
    return f"{value:.1f}" if outcome == "asleep_min" else str(half_up(value))


def weekly_chart(weeks, outcome, usual):
    """The weekly averages as a line over the usual range, months along the bottom
    and the usual range's two ends on the right."""
    scale = SHOWN.get(outcome, 1.0)
    weeks = weeks.assign(average=weeks["average"] * scale)
    low, high = (value * scale for value in usual)
    ticks = trend_ticks(weeks["average"].min(), weeks["average"].max())
    start = weeks["week"].min().to_period("M").to_timestamp()
    last = weeks["week"].max()
    x = alt.X(
        "week:T",
        title=None,
        scale=alt.Scale(domain=[start.isoformat(), last.isoformat()]),
        axis=alt.Axis(
            format="%b",
            tickCount="month",
            grid=False,
            labelFlush=False,
            labelPadding=8,
        ),
    )
    y_scale = alt.Scale(domain=[ticks[0], ticks[-1]], nice=False)
    y_axis = alt.Axis(
        title=None, values=ticks, labelOverlap=False, **clock_labels(outcome)
    )
    band = pd.DataFrame({"week": [start, last], "low": [low] * 2, "high": [high] * 2})
    usual_range = (
        alt.Chart(band)
        .mark_area(color=BAND)
        .encode(x=x, y=alt.Y("low:Q", scale=y_scale, axis=y_axis), y2="high:Q")
    )
    ends = pd.DataFrame(
        {
            "week": [last, last],
            "end": [low, high],
            "text": [band_end(outcome, low), band_end(outcome, high)],
        }
    )
    label = (
        alt.Chart(ends)
        .mark_text(align="left", baseline="middle", dx=6, fontSize=11, color="#3A4499")
        .encode(x=x, y=alt.Y("end:Q", scale=y_scale, axis=y_axis), text="text:N")
    )
    y = alt.Y("average:Q", scale=y_scale, axis=y_axis)
    trend = alt.Chart(weeks).mark_line(color=DOT, strokeWidth=2.2).encode(x=x, y=y)
    points = alt.Chart(weeks).mark_circle(color=DOT, size=21, opacity=1)
    layers = alt.layer(usual_range, label, trend, points.encode(x=x, y=y))
    return styled(layers, TREND_HEIGHT, TREND_WIDTH)


def dots(frame, x, y, title):
    """Every night as a dot."""
    return (
        alt.Chart(frame, title=title)
        .mark_circle(color=DOT, size=15, opacity=0.4)
        .encode(x=x, y=y)
    )


def line(points, x, y, dashed=False):
    """A straight piece of the best-guess line through the given points."""
    return (
        alt.Chart(pd.DataFrame(points, columns=["x", "y"]))
        .mark_line(
            color=BEST_GUESS,
            strokeWidth=2 if dashed else 2.5,
            strokeCap="round",
            strokeDash=[5, 4] if dashed else [],
        )
        .encode(x=x, y=y)
    )


def across(title, outcome=None):
    """A number across the bottom; the final wake-up time shows as clock times."""
    return alt.X(
        "x:Q",
        scale=alt.Scale(zero=False),
        axis=alt.Axis(title=title, grid=False, tickCount=5, **clock_labels(outcome)),
    )


def scatter(frame, slope, x, y, words, height):
    """Every night as a dot, and the best guess's slope as a line through their middle."""
    middle = [
        (end, frame["y"].mean() + slope * (end - frame["x"].mean()))
        for end in (frame["x"].min(), frame["x"].max())
    ]
    return styled(alt.layer(dots(frame, x, y, words.y), line(middle, x, y)), height)


def number_chart(frame, slope, outcome, words, height):
    """A number row: the factor across, the sleep measure up, the best guess's slope."""
    y = y_encoding(frame["y"], outcome)
    return scatter(frame, slope, across(words.x), y, words, height)


def from_normal(channel, field, values, title, grid):
    """Hours from the normal bedtime along an axis, marked 'normal' and '3 h later'.

    channel is alt.X or alt.Y, drawing field.
    """
    low, high = min(-4.0, math.floor(values.min())), max(6.5, math.ceil(values.max()))
    return channel(
        field,
        scale=alt.Scale(domain=[low, high]),
        axis=alt.Axis(
            title=title,
            values=[t for t in (-6, -3, 0, 3, 6, 9) if low <= t <= high],
            grid=grid,
            labelExpr="datum.value == 0 ? 'normal' : abs(datum.value) + ' h ' + "
            "(datum.value < 0 ? 'earlier' : 'later')",
        ),
    )


def groups_chart(frame, effect, outcome, words, height):
    """A yes/no row: the nights without on the left, with on the right, and the best
    guess as a line from one group to the other.

    frame holds each night's group (0 or 1) as x and the sleep measure as y.
    """
    at_no = frame["y"].mean() - effect * frame["x"].mean()
    spread = (np.arange(len(frame)) * 0.618034 % 1 - 0.5) * 0.5
    frame = frame.assign(x=frame["x"] + spread)
    without, with_ = (json.dumps(group) for group in words.groups)
    x = alt.X(
        "x:Q",
        scale=alt.Scale(domain=[-0.6, 1.6]),
        axis=alt.Axis(
            title=words.x,
            values=[0, 1],
            grid=False,
            labelExpr=f"datum.value == 0 ? {without} : {with_}",
        ),
    )
    y = y_encoding(frame["y"], outcome)
    best = line([(0, at_no), (1, at_no + effect)], x, y)
    return styled(alt.layer(dots(frame, x, y, words.y), best), height)


def bedtime_chart(frame, slopes, term, outcome, words, height):
    """A bedtime row: hours from the normal bedtime across, the line solid on the row's
    own side and dashed on the other side, which has its own row.

    frame holds each night's hours from the normal bedtime as x (later is positive)
    and the sleep measure as y. slopes are the earlier and later sides' best guesses.
    """
    earlier, later = slopes
    dev = frame["x"]
    at_normal = frame["y"].mean() - (
        earlier * (-dev).clip(lower=0).mean() + later * dev.clip(lower=0).mean()
    )
    start, end = max(dev.min(), -3.5), dev.max()
    sides = {
        "earlier": [(start, at_normal - earlier * start), (0, at_normal)],
        "later": [(0, at_normal), (end, at_normal + later * end)],
    }
    other = "later" if term == "earlier" else "earlier"
    x = from_normal(alt.X, "x:Q", dev, words.x, grid=False)
    y = y_encoding(frame["y"], outcome)
    normal = (
        alt.Chart(pd.DataFrame({"x": [0]}))
        .mark_rule(color="#AEB4BF", strokeDash=[3, 3])
        .encode(x=x)
    )
    layers = [
        dots(frame, x, y, words.y),
        normal,
        line(sides[other], x, y, dashed=True),
        line(sides[term], x, y),
    ]
    return styled(alt.layer(*layers), height)


def box_chart(nights, nightly, outcome, term, bar, words, height=BOX_HEIGHT):
    """Box 3's chart for a row with a result.

    nights are the row's nights (from bar_nights); nightly gives each night's distance
    from the normal bedtime. bar is the engine's result for the row's bar.
    """
    terms, scale_y = bar["terms"], SHOWN.get(outcome, 1.0)
    y = nights[outcome] * scale_y
    if term in ("later", "earlier"):
        slopes = [terms[side]["effect"] * scale_y for side in ("earlier", "later")]
        frame = pd.DataFrame({"x": nightly.loc[nights.index, "dev"], "y": y})
        return bedtime_chart(frame, slopes, term, outcome, words, height)
    effect = terms[term]["effect"] * scale_y
    if words.groups:
        frame = pd.DataFrame({"x": nights[term].astype(float), "y": y})
        return groups_chart(frame, effect, outcome, words, height)
    scale_x = SHOWN.get(term, 1.0)
    frame = pd.DataFrame({"x": nights[term] * scale_x, "y": y})
    slope = effect / (BARS[term].unit * scale_x)
    return number_chart(frame, slope, outcome, words, height)


def chance_chart(frame, slope, x, words, height):
    """A nap row: the nights followed by a nap in a row at 100%, the rest at 0%, and
    the chance of a nap as a line that stops at 0% and 100%.

    frame holds each night's sleep measure as x and, as y, 1 if a nap followed and 0
    if not. words.groups label the two rows: (no nap, followed by a nap).
    """
    share, middle = frame["y"].mean(), frame["x"].mean()
    start, end = frame["x"].min(), frame["x"].max()
    if slope:
        hits = sorted(middle + (bound - share) / slope for bound in (0.0, 1.0))
        start, end = max(start, hits[0]), min(end, hits[1])
    best = [(at, share + slope * (at - middle)) for at in (start, end)]
    spread = (np.arange(len(frame)) * 0.618034 % 1 - 0.5) * 0.1
    y = alt.Y(
        "y:Q",
        scale=alt.Scale(domain=[-0.08, 1.16], nice=False),
        axis=alt.Axis(title=None, values=[0, 0.5, 1], format=".0%"),
    )
    labels = (
        alt.Chart(pd.DataFrame({"y": [0.0, 1.0], "text": list(words.groups)}))
        .mark_text(align="right", baseline="bottom", dy=-7, fontSize=11, color=MUTED)
        .encode(x=alt.value({"expr": "width"}), y=y, text="text:N")
    )
    layers = [
        dots(frame.assign(y=frame["y"] + spread), x, y, words.y),
        labels,
        line(best, x, y),
    ]
    return styled(alt.layer(*layers), height)


def next_day_chart(nights, outcome, column, estimate, words, height=BOX_HEIGHT):
    """Box 3's chart for a Downstream row with a result: the sleep measure that night
    across, the next day's value up.

    nights are the row's nights (from row_nights): the sleep measure in steps of
    SLEEP_UNITS and the next day's value as next. estimate is the row's best guess,
    per step, in the row's shown unit.
    """
    step = SLEEP_UNITS[outcome][0]
    scale_x, scale_y = SHOWN.get(outcome, 1.0), SHOWN.get(column, 1.0)
    frame = pd.DataFrame(
        {"x": nights[outcome] * step * scale_x, "y": nights["next"] * scale_y}
    )
    slope = estimate["effect"] * scale_y / ROWS[column].shown / (step * scale_x)
    x = across(words.x, outcome)
    if words.groups:
        return chance_chart(frame, slope, x, words, height)
    if column == "dev":
        y = from_normal(alt.Y, "y:Q", frame["y"], None, grid=True)
    else:
        y = y_encoding(frame["y"])
    return scatter(frame, slope, x, y, words, height)

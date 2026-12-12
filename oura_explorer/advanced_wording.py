"""The Advanced window's words (#9): one row's label every way of comparing nights,
then the whole regression behind it, for an Upstream or a Downstream row (his picks,
Dec 7: B, a window over page 1, with Downstream back in).

Like the rest of the page, every sentence is fixed wording filled in with the engine's
numbers; nothing is written by an AI.
"""

from html import escape

from oura_explorer import downstream_wording
from oura_explorer.wording import MEASURES, PICKER, SHORT, list_value, signed

WAYS = {
    "15 days": "Within 15 days (the page)",
    "7 days": "Within 7 days",
    "30 days": "Within 30 days",
    "no time limit": "Any time of year *",
    "same month": "Same month",
}
SHORT_LABELS = {
    "Strong evidence": "Strong",
    "Some evidence": "Some",
    "No clear link": "No clear link",
}
NO_RESULT = "Not enough data"
MARK = "◆"
MARK_LEGEND = "Depends on the comparison"
TITLE = "Advanced · {name}"
WAYS_HEAD = "Every way of comparing nights"
WAYS_COLUMNS = ("Comparing nights", "Label", "Best guess")
DRIFT_NOTE = (
    "* Comparing across the whole year can mistake a slow drift over the months for "
    "a link. That's why the page compares nights within 15 days."
)
MARK_NOTE = (
    f"{MARK} This row depends on the comparison: some ways say a link, others say no "
    "clear link."
)
TABLE_HEAD = "The regression behind this row"
COLUMNS = ("Line", "Best guess", "95% CI", "p", "Row without it")
FOOT = "{nights} nights · R² {r2} · q {q}"
ONLY_OWN = (
    "Only the {name} line is this row. The other lines are what it takes into account, "
    "not those factors' own rows."
)
ONLY_OWN_NEXT = (
    "Only the {name} line is this row. The other lines are what it takes into account "
    "from before you fell asleep, not rows of their own."
)
WITHOUT_NOTE = (
    "Row without it: this row's best guess if that one thing weren't taken into "
    "account."
)
R2_NOTE = (
    "R²: the share of the change in {thing} between the nights compared that these "
    "lines account for."
)
Q_NOTE = "q: this row's p after allowing for every row tested."
ODDS_NOTE = (
    "Each line's p and 95% CI come from 10,000 made-up versions of {thing} with no "
    "link to that line, built from your own nights. Standard errors: Newey-West, 7 "
    "lags, night by night."
)
SIZES_NOTE = "Best guesses are in {unit} {when}."
NO_TABLE = "This row has no result on page 1, so there's no regression behind it."
WORKING_WAYS = (
    "Working out every way of comparing nights. The first time can take about half "
    "a minute…"
)
WORKING_TABLE = "Working out the regression…"
CLOCK_BEDTIME = ("Clock bedtime", "per hour later")
# A Downstream row's unit in the window's numbers.
NEXT_UNITS = {
    "stress_share": "pts",
    "calm_share": "pts",
    "steps_ph": "steps/h",
    "hard_min": "min",
    "napped": "pts",
    "dev": "min",
    "bb_stress": "pts",
    "bb_hr": "bpm",
    "bb_steps_k": "steps",
    "evening_nap": "pts",
}


def title(name):
    """The window's title: 'Advanced · Later than normal'."""
    return TITLE.format(name=name)


def context(outcome, direction, dates):
    """The line over the window's tables: 'REM sleep · Upstream · All your data'."""
    return f"{PICKER[outcome]} · {direction} · {dates}"


def odds(p):
    """A p value: three decimals, or four under 0.01."""
    return f"{p:.4f}" if p < 0.01 else f"{p:.3f}"


def ways_table(row, size, colors):
    """The row's label and best guess every way of comparing nights, then the notes.

    row is the engine's every-way result for the row ({'ways', 'steady'}); size
    formats a best guess; colors gives each label's dot.
    """
    body = []
    for way, name in WAYS.items():
        found = row["ways"][way]
        label = found["label"] if found else NO_RESULT
        dot = colors.get(label)
        style = f"background: {dot}" if dot else "border: 1px solid #AEB4BF"
        body.append(
            f"<tr><td>{escape(name)}</td>"
            f'<td><i style="{style}"></i>{SHORT_LABELS.get(label, label)}</td>'
            f'<td class="num">{size(found["effect"]) if found else ""}</td></tr>'
        )
    head = "".join(
        f'<th{" class=num" if n == 2 else ""}>{c}</th>'
        for n, c in enumerate(WAYS_COLUMNS)
    )
    notes = [DRIFT_NOTE] if row["steady"] else [DRIFT_NOTE, MARK_NOTE]
    return (
        f'<h3>{WAYS_HEAD}</h3><table class="ways"><tr>{head}</tr>{"".join(body)}'
        "</table>" + "".join(f'<p class="foot">{escape(n)}</p>' for n in notes)
    )


def lines_table(found, own, names, size, ranged_size):
    """Every line of the regression: the row's own first, then what it takes into
    account, with its best guess, 95% CI, p and the row's best guess without it."""
    body = []
    for line, each in sorted(found["lines"].items(), key=lambda item: item[0] != own):
        name, per = names(line)
        moved = found["without"].get(line, {}).get(own)
        body.append(
            f'<tr{" class=own" if line == own else ""}><td>{escape(name)} '
            f"<small>{escape(per)}</small></td>"
            f'<td class="num">{size(each["effect"])}</td>'
            f'<td class="num">{ranged_size(each["low"])} to '
            f'{ranged_size(each["high"])}</td>'
            f'<td class="num">{odds(each["p"])}</td>'
            f'<td class="num">{"" if moved is None else size(moved)}</td></tr>'
        )
    head = "".join(
        f'<th{"" if n == 0 else " class=num"}>{c}</th>' for n, c in enumerate(COLUMNS)
    )
    return f'<table class="lines"><tr>{head}</tr>{"".join(body)}</table>'


def window(top, ways, regression):
    """The window's body: the context line, every way, then the regression."""
    return (
        f'<div class="adv"><span class="caps">{escape(top)}</span>{ways}'
        f"<h3>{TABLE_HEAD}</h3>{regression}</div>"
    )


def foot(found, q, notes):
    """The regression's foot: nights, R² and q in bold, then the notes."""
    numbers = FOOT.format(nights=found["nights"], r2=f"{found['r2']:.2f}", q=odds(q))
    return f'<p class="foot"><b>{numbers}</b> {escape(" ".join(notes))}</p>'


def upstream_window(top, row, found, own, outcome, q, colors):
    """The window for an Upstream row: its every-way result (row), the engine's table
    (advanced.bar_table, as found) for its own term (own), and its q in the list."""
    times = MEASURES[outcome].times

    def size(x):
        """A size in the sleep measure's unit: '−5.2 min'."""
        return list_value(outcome, x * times)

    thing = f"your {MEASURES[outcome].noun}"
    notes = [
        ONLY_OWN.format(name=line_name(own)[0]),
        WITHOUT_NOTE,
        R2_NOTE.format(thing=thing),
        Q_NOTE,
        ODDS_NOTE.format(thing=thing),
    ]
    regression = lines_table(found, own, line_name, size, lambda x: signed(x * times))
    return window(
        top, ways_table(row, size, colors), regression + foot(found, q, notes)
    )


def next_day_window(top, row, found, column, outcome, q, colors):
    """The window for a Downstream row (column): its every-way result (row), and the
    engine's table (advanced.next_day_table, as found) with its q in the list, or None
    when the row has no result on page 1."""
    words, unit = downstream_wording.ROWS[column], NEXT_UNITS[column]

    def size(x):
        """A size in the row's unit: '−6.2 pts'."""
        return f"{signed(x)} {unit}"

    ways = ways_table(row, size, colors)
    if found is None:
        return window(top, ways, f'<p class="body">{escape(NO_TABLE)}</p>')
    own_name = sleep_line(outcome)[0]

    def names(line):
        """The sleep measure's line, or a factor from before you fell asleep."""
        return sleep_line(outcome) if line == outcome else line_name(line)

    notes = [
        ONLY_OWN_NEXT.format(name=own_name),
        SIZES_NOTE.format(unit=words.unit + words.tail, when=words.when),
        WITHOUT_NOTE,
        R2_NOTE.format(thing=words.thing),
        Q_NOTE,
        ODDS_NOTE.format(thing=words.thing),
    ]
    regression = lines_table(found, outcome, names, size, signed)
    return window(top, ways, regression + foot(found, q, notes))


def line_name(column):
    """A factor's line name and its step: ('Calm time', 'per 10-point increase')."""
    return SHORT.get(column, CLOCK_BEDTIME)


def sleep_line(outcome):
    """A Downstream row's own line: ('REM that night', 'per extra 15 minutes of
    REM')."""
    name = MEASURES[outcome].name
    step = downstream_wording.STEP[outcome].split(" ", 1)[1]
    return f"{name[0].upper()}{name[1:]} that night", f"per {step}"

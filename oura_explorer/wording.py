"""What box 3 says about an Upstream row: templates filled in with the engine's numbers.

No AI writes these words. Each line is a template, and simple rules on the numbers pick
between versions, such as a different sentence when there's no clear link. So one line
has to read right for every factor and every sleep measure, in both directions.
"""

import math
from typing import NamedTuple

from oura_explorer.bars import BARS, MIN_NIGHTS, MIN_PAIRED_YES


class Measure(NamedTuple):
    """How the sentences name a sleep measure.

    kind picks the sentence's shape: an amount ("roughly 5 minutes less REM"), a level
    ("an HRV roughly 4.6 ms lower"), the time to fall asleep or the wake-up time. times
    turns the engine's unit into the sentence's: hours to minutes for the wake-up time.
    """

    name: str
    noun: str
    kind: str
    unit: str
    up: str
    down: str
    article: str = ""
    times: float = 1.0


MEASURES = {
    "rem_min": Measure("REM", "REM", "amount", "minutes", "more", "less"),
    "asleep_min": Measure("time asleep", "sleep", "amount", "minutes", "more", "less"),
    "deep_min": Measure(
        "deep sleep", "deep sleep", "amount", "minutes", "more", "less"
    ),
    "average_hrv": Measure("HRV", "HRV", "level", "ms", "higher", "lower", "an"),
    "lowest_heart_rate": Measure(
        "lowest heart rate", "lowest heart rate", "level", "bpm", "higher", "lower", "a"
    ),
    "average_heart_rate": Measure(
        "average heart rate",
        "average heart rate",
        "level",
        "bpm",
        "higher",
        "lower",
        "an",
    ),
    "latency_min": Measure(
        "time to fall asleep",
        "time to fall asleep",
        "latency",
        "minutes",
        "more",
        "less",
    ),
    "wake_h": Measure(
        "final wake-up time",
        "final wake-up time",
        "wake",
        "minutes",
        "later",
        "earlier",
        times=60.0,
    ),
    "sleep_score": Measure(
        "sleep score", "sleep score", "level", "points", "higher", "lower", "a"
    ),
    "efficiency": Measure(
        "sleep efficiency",
        "sleep efficiency",
        "level",
        "percentage points",
        "higher",
        "lower",
    ),
}


class Factor(NamedTuple):
    """How box 3 words one factor (one row of the Upstream list).

    The finding starts with start, and a yes/no factor's ends with than. per follows
    the best guess: "for every hour later", or "after a daytime nap". subject starts
    "How the nights were compared". A yes/no factor also names its yes nights: including
    in the night count, count and without when there's not enough data.
    """

    title: str
    line: str
    start: str
    no_link: str
    per: str
    subject: str
    than: str = ""
    including: str = ""
    count: str = ""
    without: str = ""


# Normal lags when a schedule shifts (Dec 11). Two lines at most: box 3 has 4 px to
# spare on sleep efficiency's earlier row.
NORMAL = (
    "Normal is your 60-day average bedtime, lately about {normal}. "
    "It lags when your schedule shifts."
)
FACTORS = {
    "later": Factor(
        "Later than your normal bedtime",
        "How many hours later than your normal bedtime you went to bed. " + NORMAL,
        "Every hour you go to bed later than your normal bedtime",
        "Going to bed later than your normal bedtime has no clear link with your "
        "{name}.",
        "for every hour later",
        "A late night",
    ),
    "earlier": Factor(
        "Earlier than your normal bedtime",
        "How many hours earlier than your normal bedtime you went to bed. " + NORMAL,
        "Every hour you go to bed earlier than your normal bedtime",
        "Going to bed earlier than your normal bedtime has no clear link with your "
        "{name}.",
        "for every hour earlier",
        "An early night",
    ),
    "hours_awake": Factor(
        "Hours awake",
        "The time between waking up for the day and going to bed.",
        "Every extra hour awake before bed",
        "Your hours awake before bed have no clear link with your {name}.",
        "for every extra hour awake",
        "A night after a longer day awake",
    ),
    "last_sleep_h": Factor(
        "Previous night's sleep",
        "How long you slept the night before.",
        "Every extra hour of sleep the night before",
        "Previous night's sleep has no clear link with your {name}.",
        "for every extra hour of sleep the night before",
        "A night after more sleep the night before",
    ),
    "weekend": Factor(
        "Weekday or weekend",
        "Whether the night started on a Friday or Saturday.",
        "Weekend nights",
        "There's no clear difference in your {name} between weekend nights and "
        "weeknights.",
        "on weekend nights",
        "A weekend night",
        than="than weeknights",
        including="on a weekend",
        count="weekend nights",
        without="a weeknight",
    ),
    "spread_min": Factor(
        "Bedtime regularity",
        "How much your bedtime varied over the previous 7 nights, measured by how far "
        "it typically deviated from that week's average bedtime.",
        "Every extra 30 minutes of variation in your bedtime over the previous week",
        "Bedtime regularity has no clear link with your {name}.",
        "for every extra 30 minutes of variation",
        "A night after less regular bedtimes",
    ),
    "hard_min": Factor(
        "Workouts",
        "Minutes your heart rate was at a hard level: {hard} bpm or more, which is 80% "
        "of your top heart rate across all your data. It stops counting 3 hours before "
        "your normal bedtime, so a workout after that isn't counted.",
        "Every extra 15 minutes at a hard heart rate",
        "Your workouts have no clear link with your {name}.",
        "for every extra 15 minutes at a hard heart rate",
        "A night after more minutes at a hard heart rate",
    ),
    "stress_share": Factor(
        "Daytime stress",
        "The percentage of ring readings showing high stress from wake-up until 3 "
        "hours before your normal bedtime. Going from 20% to 30% is a 10-point "
        "increase.",
        "Every 10-point increase in daytime stress",
        "Daytime stress has no clear link with your {name}.",
        "for every 10-point increase",
        "A night after a more stressful day",
    ),
    "calm_share": Factor(
        "Calm time",
        "The percentage of ring readings showing calm from wake-up until 3 hours "
        "before your normal bedtime. Going from 20% to 30% is a 10-point increase.",
        "Every 10-point increase in calm time",
        "Calm time has no clear link with your {name}.",
        "for every 10-point increase",
        "A night after a calmer day",
    ),
    "steps_ph": Factor(
        "Steps",
        "Your steps per hour during the day, from wake-up to 3 hours before your "
        "normal bedtime.",
        "Every additional 100 steps per hour during the day",
        "Your steps during the day have no clear link with your {name}.",
        "for every additional 100 steps per hour",
        "A night after a day with more steps",
    ),
    "napped": Factor(
        "Daytime naps",
        "A nap counts here if it lasted at least 10 minutes and its midpoint was more "
        "than 3 hours before your normal bedtime.",
        "Nights after a daytime nap",
        "Daytime naps have no clear link with your {name}.",
        "after a daytime nap",
        "A night after a nap",
        than="than nights without one",
        including="after a daytime nap",
        count="nights after a daytime nap",
        without="a night without a daytime nap",
    ),
    "bb_stress": Factor(
        "Stress before bed",
        "The percentage of ring readings showing stress in the 2 hours before you went "
        "to bed. Going from 25% to 50% is a 25-point increase.",
        "Every 25-point increase in stress before bed",
        "Stress before bed has no clear link with your {name}.",
        "for every 25-point increase",
        "A night with more stress before bed",
    ),
    "bb_hr": Factor(
        "Heart rate before bed",
        "Your average heart rate in the last 2 hours before bed.",
        "Every 5 bpm increase in your heart rate before bed",
        "Heart rate before bed has no clear link with your {name}.",
        "for every 5 bpm increase before bed",
        "A night with a higher heart rate before bed",
    ),
    "bb_steps_k": Factor(
        "Steps before bed",
        "Your steps in the last 3 hours before bed.",
        "Every additional 500 steps before bed",
        "Steps before bed have no clear link with your {name}.",
        "for every additional 500 steps",
        "A night with more steps before bed",
    ),
    "evening_nap": Factor(
        "Evening nap",
        "A nap counts here if it lasted at least 10 minutes, its midpoint fell in the "
        "last 3 hours before your normal bedtime or later, and it ended before you "
        "went to bed.",
        "Nights after an evening nap",
        "Evening naps have no clear link with your {name}.",
        "after an evening nap",
        "A night after an evening nap",
        than="than nights without one",
        including="after an evening nap",
        count="nights after an evening nap",
        without="a night without an evening nap",
    ),
}
# "that come before bedtime" can end the list of what a row takes into account.
BEDTIME_ROWS = {"later", "earlier", "hours_awake"}
BEFORE_BED = {"bb_stress", "bb_hr", "bb_steps_k", "evening_nap"}
# Oura works out stress and calm readings partly from heart rate and HRV.
OVERLAP_FACTORS = {"stress_share", "calm_share", "bb_stress"}
OVERLAP_MEASURES = {"average_hrv", "lowest_heart_rate", "average_heart_rate"}
OVERLAP_NOTE = (
    "Oura works out its stress and calm readings partly from your heart rate and HRV, "
    'so the two partly measure the same thing. Read this as "they move together," '
    "not as one causing the other."
)
MEANING = {
    "Strong evidence": "A result this strong would be unusual by chance, even with "
    "{n} factors tested.",
    "Some evidence": "A result this strong would be unusual in a single test. Across "
    "the {n} factors tested, roughly one result like this could turn up by chance.",
    "No clear link": "These nights don't give a clear answer about whether there's a "
    "link.",
}
OPEN_CI = " (its 95% CI includes zero)"
BEFORE_BED_LINE = (
    "Your bedtime is on that list because the hours before bed move when your bedtime "
    "does."
)
# A row with enough nights can still have no result (bars.fit_bar): its own factor
# never changes between the nights compared, or factors in the comparison always change
# together (tied). The list's footnote, then box 3.
UNCHANGED = "it doesn't change on these nights"
TIED = "it can't be worked out on these nights"
UNCHANGED_WHY = (
    "On the {n} nights this comparison would use, {thing} never changes between "
    "nights up to 15 days apart, so there's nothing to compare."
)
TIED_WHY = (
    "On the {n} nights this comparison would use, some of its factors always change "
    "together, so it can't be worked out."
)
# Look-alikes (bars.partners) aren't taken into account for each other, so right under
# the headline the box says its result can't be split between them. How each factor
# starts that line, and how a bar reads as the other one: the verb, then the bar going
# up and going down.
LEAD = {
    "later": "Going to bed later",
    "earlier": "Going to bed earlier",
    "hours_awake": "Being awake longer",
    "last_sleep_h": "More sleep the night before",
    "weekend": "A weekend night",
    "spread_min": "A less regular bedtime",
    "stress_share": "More daytime stress",
    "calm_share": "More calm time",
    "steps_ph": "More steps",
    "napped": "A daytime nap",
    "bb_stress": "More stress before bed",
    "bb_hr": "A higher heart rate before bed",
    "bb_steps_k": "More steps before bed",
    "evening_nap": "An evening nap",
}
ALONG = {
    "bedtime": ("also means", "going to bed later", "going to bed earlier"),
    "hours_awake": (
        "also means",
        "being awake longer that day",
        "being awake fewer hours that day",
    ),
    "last_sleep_h": (
        "comes with",
        "more sleep the night before",
        "less sleep the night before",
    ),
    "weekend": ("comes with", "a weekend night", "a weeknight"),
    "spread_min": ("comes with", "a less regular bedtime", "a more regular bedtime"),
    "stress_share": ("comes with", "more daytime stress", "less daytime stress"),
    "calm_share": ("comes with", "more calm time", "less calm time"),
    "steps_ph": ("comes with", "more steps", "fewer steps"),
    "napped": ("comes with", "a daytime nap", "no daytime nap"),
    "bb_stress": ("comes with", "more stress before bed", "less stress before bed"),
    "bb_hr": (
        "comes with",
        "a higher heart rate before bed",
        "a lower heart rate before bed",
    ),
    "bb_steps_k": ("comes with", "more steps before bed", "fewer steps before bed"),
    "evening_nap": ("comes with", "an evening nap", "no evening nap"),
}


class Box(NamedTuple):
    """Box 3's words, top to bottom. A part that doesn't apply is empty."""

    title: str
    line: str
    sentence: str
    label: str
    meaning: str = ""
    range: str = ""
    why: str = ""
    note: str = ""
    split_head: str = ""
    split: str = ""
    compared: str = ""
    scale: str = ""
    pair_head: str = ""
    pair_line: str = ""


def half_up(x):
    """A whole number, rounding halves up: 36.5 shows as 37."""
    return str(math.floor(x + 0.5))


def rounded(x):
    """A size in the finding or the best guess: whole from 5 up, one decimal below.

    Anything that would show as 0.0 gets two decimals instead.
    """
    shown = round(abs(x), 1)
    if shown == 0:
        return f"{max(abs(x), 0.01):.2f}"
    return half_up(abs(x)) if shown >= 5 else f"{shown:.1f}"


def ranged(x):
    """A size in a 95% CI or the bedtime split: whole from 10 up, one decimal below.

    Anything that would show as 0.0 gets two decimals instead.
    """
    shown = round(abs(x), 1)
    if shown == 0:
        return f"{max(abs(x), 0.01):.2f}"
    return half_up(abs(x)) if shown >= 10 else f"{shown:.1f}"


def clock(hours_after_noon):
    """A time given in hours after noon, as a clock time to the minute: '8:05 PM'."""
    minutes = round(hours_after_noon * 60) % (24 * 60)
    hour = (12 * 60 + minutes) // 60 % 24
    return f"{(hour - 1) % 12 + 1}:{minutes % 60:02d} {'AM' if hour < 12 else 'PM'}"


def direction(measure, x):
    """The direction word for a size: 'more' or 'less', 'higher' or 'lower'."""
    return measure.up if x > 0 else measure.down


def named(measure):
    """The measure with its article, as a sentence names it: 'an HRV'."""
    return f"{measure.article} {measure.noun}" if measure.article else measure.noun


def best_guess(measure, x):
    """'roughly 2.6 minutes less', or 'close to zero' when that would show as 0.0."""
    if round(abs(x), 1) == 0:
        return "close to zero"
    return f"roughly {rounded(x)} {measure.unit} {direction(measure, x)}"


def claim(measure, x):
    """What a size says about the sleep measure, after 'is associated with'."""
    size, way = rounded(x), direction(measure, x)
    if measure.kind == "amount":
        return f"roughly {size} {measure.unit} {way} {measure.noun}"
    if measure.kind == "level":
        return f"{named(measure)} roughly {size} {measure.unit} {way}"
    if measure.kind == "latency":
        return f"taking roughly {size} minutes {way} to fall asleep"
    return f"waking up roughly {size} minutes {way}"


def anyway(measure, x, length):
    """What a night that much shorter (or longer) has anyway, in the bedtime split."""
    if round(abs(x), 1) == 0:
        if measure.kind == "latency":
            return (
                f"On a night that much {length}, you take almost the same time to fall "
                "asleep anyway."
            )
        if measure.kind == "wake":
            return f"A night that much {length} ends at almost the same time anyway."
        return f"A night that much {length} has almost the same {measure.noun} anyway."
    size, way = ranged(x), direction(measure, x)
    if measure.kind == "amount":
        return (
            f"A night that much {length} has roughly {size} {measure.unit} {way} "
            f"{measure.noun} anyway."
        )
    if measure.kind == "level":
        return (
            f"A night that much {length} has {named(measure)} roughly {size} "
            f"{measure.unit} {way} anyway."
        )
    if measure.kind == "latency":
        return (
            f"On a night that much {length}, you take roughly {size} minutes {way} to "
            "fall asleep anyway."
        )
    return f"A night that much {length} ends roughly {size} minutes {way} anyway."


def listed(names):
    """Names joined for a sentence: 'a', 'a and b', 'a, b and c'."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def held_name(bar):
    """A bar's name inside a sentence: its factor's title, or 'your bedtime'."""
    if bar == "bedtime":
        return "your bedtime"
    title = FACTORS[BARS[bar].terms[0]].title
    return title[0].lower() + title[1:]


def bar_of(term):
    """The bar a term belongs to: 'bedtime' for 'later' and 'earlier'."""
    return next(bar for bar, spec in BARS.items() if term in spec.terms)


def pair_line(term, partners):
    """A look-alike's line under the headline: the rows it overlaps with (from
    bars.partners, with how each moves with it), and why its result can't be split.

    ('Overlaps with hours awake', 'going to bed later usually also means being awake
    longer that day, so this result can't tell how much comes from each.') The earlier
    row turns each partner around, since it grows as the bedtime gets earlier.
    """
    turn = -1 if term == "earlier" else 1
    verb = ALONG[next(iter(partners))][0]
    along = [ALONG[bar][1 if turn * r > 0 else 2] for bar, r in partners.items()]
    lead = LEAD[term][0].lower() + LEAD[term][1:]
    return (
        f"Overlaps with {listed([held_name(bar) for bar in partners])}",
        f"{lead} usually {verb} {listed(along)}, so this result can't tell how much "
        "comes from each.",
    )


def compared(term, held_bars):
    """'How the nights were compared': the 15-day rule and what's taken into account."""
    text = [
        f"{FACTORS[term].subject} is compared with other nights up to 15 days earlier "
        "or later, because your routine can change over the year."
    ]
    if held_bars:
        one = len(held_bars) == 1
        stage = BARS[bar_of(term)].stage
        before = all(BARS[bar].stage < stage for bar in held_bars)
        when = ""
        if before and term in BEDTIME_ROWS:
            when = f" that come{'s' if one else ''} before bedtime"
        text.append(
            f"The comparison also takes into account {len(held_bars)} "
            f"factor{'' if one else 's'}{when}, to keep {'it' if one else 'them'} from "
            f"explaining the difference: {listed([held_name(b) for b in held_bars])}."
        )
    if term in BEFORE_BED and "bedtime" in held_bars:
        text.append(BEFORE_BED_LINE)
    return " ".join(text)


def split(measure, term, estimate, side):
    """'Is it the late bedtime, or the shorter night?' for a bedtime row.

    side is that side of the bedtime breakdown. Returns the heading and the text, or
    None when the row has no clear link and the rest could be zero.
    """
    through = side["through_sleep"] * measure.times
    rest = side["rest"]["effect"] * measure.times
    total = side["total"]["effect"] * measure.times
    rest_open = side["rest"]["low"] < 0 < side["rest"]["high"]
    if estimate["label"] == "No clear link" and rest_open:
        return None
    late = term == "later"
    sleep = side["sleep_min"]["effect"]
    length = "shorter" if sleep < 0 else "longer"
    itself = f"the {'late' if late else 'early'} bedtime itself"
    size = f"{ranged(rest)} {measure.unit}"
    way = direction(measure, rest)
    words = [
        f"Going to bed an hour {'later' if late else 'earlier'} is also associated "
        f"with roughly {half_up(abs(sleep))} minutes {'less' if sleep < 0 else 'more'} "
        "sleep.",
        anyway(measure, through, length),
    ]
    if round(abs(through), 1) == 0:
        words.append(
            f"So roughly {size} {way} could be {itself}, or nothing{OPEN_CI}."
            if rest_open
            else f"So nearly all of it is associated with {itself}: roughly {size} "
            f"{way}."
        )
    elif rest_open and (rest > 0) == (total > 0) == (through > 0):
        words.append(f"The remaining {size} could be {itself}, or nothing{OPEN_CI}.")
    elif rest_open and (rest > 0) == (total > 0):
        words.append(
            f"The rest, roughly {size} {way}, could be {itself}, or nothing{OPEN_CI}."
        )
    elif rest_open:
        words.append(
            f"That covers the whole difference. The leftover, roughly {size} {way}, "
            f"could be {itself}, or nothing{OPEN_CI}."
        )
    elif (rest > 0) == (through > 0):
        words.append(
            f"{itself[0].upper()}{itself[1:]} is associated with roughly {size} {way} "
            "on top of that."
        )
    else:
        offset = "outweighs it" if abs(rest) > abs(through) else "partly offsets it"
        words.append(
            f"{itself[0].upper()}{itself[1:]} goes the other way, roughly {size} "
            f"{way}, and {offset}."
        )
    head = f"Is it the {'late' if late else 'early'} bedtime, or the {length} night?"
    return head, " ".join(words)


def not_enough(factor, bar):
    """Why a row has no result: too few nights, too few yes nights, or both; with
    enough, a factor that never changes or factors that change together."""
    why = []
    if bar["nights"] < MIN_NIGHTS:
        why.append(
            f"You have {bar['nights']} of the {MIN_NIGHTS} nights needed for this "
            "comparison. A night counts when it has data for this factor and the "
            "factors the comparison takes into account. It also needs another night "
            "like that within 15 days."
        )
    if factor.than and bar["paired_yes"] < MIN_PAIRED_YES:
        why.append(
            f"You {'also ' if why else ''}have {bar['paired_yes']} of the "
            f"{MIN_PAIRED_YES} {factor.count} that this comparison needs. Every one "
            f"has to be paired with {factor.without} no more than 15 days away."
        )
    if not why:
        reason = TIED_WHY if bar.get("tied") else UNCHANGED_WHY
        why.append(reason.format(n=bar["nights"], thing="this factor"))
    return " ".join(why)


def box(outcome, term, bar, tested, breakdown, normal, hard):
    """Box 3 for one Upstream row.

    bar is the engine's labelled result for the row's bar (from linked_bars), tested
    how many terms were tested for the sleep measure, breakdown the bedtime breakdown
    or None, normal the normal bedtime as a clock time and hard the hard heart rate.
    """
    measure, factor = MEASURES[outcome], FACTORS[term]
    title, line = factor.title, factor.line.format(normal=normal, hard=hard)
    estimate = bar.get("terms", {}).get(term)
    if estimate is None:
        why = not_enough(factor, bar)
        return Box(title, line, "Not enough data yet.", "Not enough data", why=why)
    times = measure.times
    x, low, high = (estimate[k] * times for k in ("effect", "low", "high"))
    label = estimate["label"]
    if label == "No clear link":
        sentence = factor.no_link.format(name=measure.name)
        range_ = (
            f"Best guess: {best_guess(measure, x)} {factor.per}. A 95% CI puts the "
            f"range between {ranged(low)} {measure.unit} {measure.down} and "
            f"{ranged(high)} {measure.unit} {measure.up}"
        )
    else:
        than = f" {factor.than}" if factor.than else ""
        verb = "are" if factor.than else "is"
        sentence = f"{factor.start} {verb} associated with {claim(measure, x)}{than}."
        near, far = sorted([abs(low), abs(high)])
        range_ = (
            f"A 95% CI puts the range between {ranged(near)} and {ranged(far)} "
            f"{measure.unit} {direction(measure, x)}"
        )
    including = f", including {bar['yes']} {factor.including}" if factor.than else ""
    range_ += f" (based on {bar['nights']} nights{including})."
    note = ""
    if term in OVERLAP_FACTORS and outcome in OVERLAP_MEASURES:
        note = OVERLAP_NOTE
    split_head = split_text = ""
    if term in ("later", "earlier") and breakdown and term in breakdown["sides"]:
        found = split(measure, term, estimate, breakdown["sides"][term])
        if found:
            split_head, split_text = found
    pair_head, pair_text = (
        pair_line(term, bar["partners"]) if bar["partners"] else ("", "")
    )
    return Box(
        title,
        line,
        sentence,
        label,
        f"{label}: " + MEANING[label].format(n=tested),
        range_,
        note=note,
        split_head=split_head,
        split=split_text,
        compared=compared(term, bar["held"]),
        pair_head=pair_head,
        pair_line=pair_text,
    )


class ChartWords(NamedTuple):
    """The words on box 3's chart: its axis titles, the caption and, on a yes/no row,
    the two groups' labels (without, then with)."""

    y: str
    x: str
    caption: str
    groups: tuple = ()


# The sleep measure's axis title, as on the Downstream charts.
MEASURE_AXIS = {
    "rem_min": "REM that night, minutes",
    "asleep_min": "Time asleep that night, hours",
    "deep_min": "Deep sleep that night, minutes",
    "average_hrv": "HRV that night, ms",
    "lowest_heart_rate": "Lowest heart rate that night, bpm",
    "average_heart_rate": "Average heart rate that night, bpm",
    "latency_min": "Time to fall asleep that night, minutes",
    "wake_h": "Final wake-up time",
    "sleep_score": "Sleep score that night",
    "efficiency": "Sleep efficiency that night, %",
}
BEDTIME_AXIS = "When you went to bed, compared with your normal bedtime"
FACTOR_AXIS = {
    "hours_awake": "Hours awake before bed",
    "last_sleep_h": "Sleep the night before, hours",
    "spread_min": "Bedtime variation over the previous week, minutes",
    "hard_min": "Minutes at a hard heart rate that day",
    "stress_share": "Daytime stress that day, % of readings",
    "calm_share": "Calm time that day, % of readings",
    "steps_ph": "Steps per hour that day",
    "bb_stress": "Stress before bed that night, % of readings",
    "bb_hr": "Heart rate before bed that night, bpm",
    "bb_steps_k": "Steps before bed that night",
    "weekend": "Weekday or weekend",
    "napped": "Daytime nap that day",
    "evening_nap": "Evening nap",
}
# A yes/no factor's two groups (without, with) and when a night's dot is on the right.
GROUPS = {
    "weekend": ("weeknights", "weekend nights", "it was a Friday or Saturday night"),
    "napped": ("no nap", "after a nap", "you took a daytime nap that day"),
    "evening_nap": (
        "no evening nap",
        "after an evening nap",
        "you took an evening nap",
    ),
}


def chart_words(outcome, term, bar):
    """The words on box 3's chart, for a row with a result."""
    measure, factor = MEASURES[outcome], FACTORS[term]
    effect = bar["terms"][term]["effect"] * measure.times
    guess = f"{best_guess(measure, effect)} {factor.per}"
    nights, y = bar["nights"], MEASURE_AXIS[outcome]
    if term in ("later", "earlier"):
        other = "earlier" if term == "later" else "later"
        return ChartWords(
            y,
            BEDTIME_AXIS,
            f"Every dot is one of the {nights} nights. The solid line is the best "
            f"guess: {guess}. The dashed part of the line covers bedtimes {other} than "
            "normal, which have their own row.",
        )
    if factor.than:
        without, with_, where = GROUPS[term]
        return ChartWords(
            y,
            FACTOR_AXIS[term],
            f"Every dot is one of the {nights} nights: on the right if {where}, on the "
            f"left if not. The line is the best guess: {guess}.",
            (f"{without} ({nights - bar['yes']})", f"{with_} ({bar['yes']})"),
        )
    return ChartWords(
        y,
        FACTOR_AXIS[term],
        f"Every dot is one of the {nights} nights. The line is the best guess: "
        f"{guess}.",
    )


# ---------- The rest of page 1: the top card and the list ----------
PICKER = {
    "rem_min": "REM sleep",
    "asleep_min": "Time asleep",
    "deep_min": "Deep sleep",
    "average_hrv": "HRV",
    "lowest_heart_rate": "Lowest heart rate",
    "average_heart_rate": "Average heart rate",
    "latency_min": "Time to fall asleep",
    "wake_h": "Final wake-up time",
    "sleep_score": "Sleep score",
    "efficiency": "Sleep efficiency",
}
# Under the top card chart's title: what its shaded band is.
BAND_NOTE = "Shaded: where half your nights fall"
TREND_TITLE = {
    "rem_min": "Average minutes of REM",
    "asleep_min": "Average time asleep, hours",
    "deep_min": "Average minutes of deep sleep",
    "average_hrv": "Average of your overnight HRV, ms",
    "lowest_heart_rate": "Average of your lowest heart rate, bpm",
    "average_heart_rate": "Average of your average heart rate, bpm",
    "latency_min": "Average minutes to fall asleep",
    "wake_h": "Average final wake-up time",
    "sleep_score": "Average sleep score",
    "efficiency": "Average sleep efficiency, %",
}
# How the chart can show the averages, and under the nights of the week, whether they
# clearly differ (summary.by_weekday).
SHOW_BY = ("By week", "By month", "By day of week")
WEEKDAY_VERDICT = {
    True: "Some nights of the week stand out clearly.",
    False: "No night of the week stands out clearly.",
}
# The list: under it on both sides, what its two ends mean, and each row's unit.
FOOTNOTE = "These are links, not proof of cause."
# After a row that overlaps another (a look-alike), and what the legend calls it.
PAIR_MARK = "↔"
PAIR_LEGEND = "Overlaps with another row"
LIST_NOUN = {
    "rem_min": "REM",
    "asleep_min": "sleep",
    "deep_min": "deep sleep",
    "average_hrv": "HRV",
    "lowest_heart_rate": "lowest heart rate",
    "average_heart_rate": "average heart rate",
    "latency_min": "time to fall asleep",
    "wake_h": "wake-up",
    "sleep_score": "sleep score",
    "efficiency": "efficiency",
}
LIST_UNIT = {
    "average_hrv": "ms",
    "lowest_heart_rate": "bpm",
    "average_heart_rate": "bpm",
    "sleep_score": "pts",
    "efficiency": "pts",
}
# Each row's short name, and what its number is per, each short enough for the list's
# 256 px.
SHORT = {
    "later": ("Later than normal", "per hour"),
    "earlier": ("Earlier than normal", "per hour"),
    "hours_awake": ("Hours awake", "per extra hour awake"),
    "last_sleep_h": ("Previous night's sleep", "per extra hour"),
    "weekend": ("Weekday or weekend", "weekend nights"),
    "spread_min": ("Bedtime regularity", "per 30-minute variation"),
    "hard_min": ("Workouts", "per extra 15 minutes at a hard level"),
    "stress_share": ("Daytime stress", "per 10-point increase"),
    "calm_share": ("Calm time", "per 10-point increase"),
    "steps_ph": ("Steps", "per additional 100 steps an hour"),
    "napped": ("Daytime naps", "nap day vs not"),
    "bb_stress": ("Stress before bed", "per 25-point increase"),
    "bb_hr": ("Heart rate before bed", "per 5 bpm"),
    "bb_steps_k": ("Steps before bed", "per extra 500 steps"),
    "evening_nap": ("Evening nap", "evening nap vs not"),
}


def signed(x):
    """A size with its sign, with a real minus sign: '−5.2'.

    One decimal, or two when one would show 0.0.
    """
    digits = 2 if round(abs(x), 1) == 0 else 1
    return f"{x:+.{digits}f}".replace("-", "−")


def list_value(outcome, x):
    """A row's number in the list: '−5.2 min'."""
    return f"{signed(x)} {LIST_UNIT.get(outcome, 'min')}"


def top_value(outcome, x):
    """A number in the top card, in the measure's own terms: '50 min', '4.8 h'."""
    if outcome == "asleep_min":
        return f"{x / 60:.1f} h"
    if outcome == "wake_h":
        return clock(x)
    unit = {"sleep_score": "", "efficiency": "%"}.get(
        outcome, " " + LIST_UNIT.get(outcome, "min")
    )
    return f"{half_up(x)}{unit}"


def missing_note(term, bar):
    """A row without a result, as the list's footnote names it."""
    name = SHORT[term][0]
    if bar["nights"] < MIN_NIGHTS:
        need, have = MIN_NIGHTS, bar["nights"]
    elif bar.get("paired_yes", MIN_PAIRED_YES) < MIN_PAIRED_YES:
        need, have = MIN_PAIRED_YES, bar["paired_yes"]
    else:
        return f"{name}: no result ({TIED if bar.get('tied') else UNCHANGED})."
    return f"{name}: not enough data ({have} of the {need} nights it needs)."


# ---------- The upload window (claude/upload-box.md, okayed Dec 4) ----------
UPLOAD = "Upload your export"
BACK_TO_DEMO = "Back to the demo"
UPLOAD_HELP = "The zip you downloaded from Oura, or the CSV files in it."
READING = "Reading your export…"
SEE_MINE = "See my page"
UPLOAD_NOTE = (
    "Your export is used for this visit only and isn't saved. The site never opens "
    "your tags or notes."
)
NO_SLEEP_FILE = (
    "This doesn't look like an Oura export: there's no sleepmodel.csv in it."
)
UNREADABLE = "This doesn't look like an Oura export: its files couldn't be read."
NO_NIGHTS = "This export has no nights in it."
TWICE = "This upload has two files named {name}. Upload one export at a time."
NO_MEASURES = (
    "This export has no sleep data the site can use: each sleep measure is blank, or "
    "the same every night."
)
TOO_BIG = (
    "This export is too big for the site: its files come to more than 500 MB unpacked."
)
# Each file the site reads besides sleepmodel.csv, and what's missing without it.
WITHOUT = {
    "daytimestress.csv": "no stress readings, so there are no stress or calm rows",
    "heartrate.csv": "no heart rate, so there's no heart rate before bed row",
    "stepcount.csv": "no steps, so there are no steps rows",
    "dailysleep.csv": "no sleep scores, so sleep score isn't in the menu",
    "importedheartrate.csv": "no watch heart rate, so there's no workouts row",
}
# When the list has no rows (okayed Dec 6).
HIDDEN = (
    "Hide weak links hid every row: none has strong or some evidence in this date "
    "range."
)
NO_RESULT = "No row has a result in this date range yet."
SHORT_HEAD = "Not enough data yet"
SHORT_WHY = (
    f"A row needs at least {MIN_NIGHTS} nights that have everything it's compared on, "
    "and the first week of an export is mostly lost. Most rows show up once an export "
    "covers about two and a half months."
)
SHORT_TOP = "The averages and the chart in the top card already use every night."


def nights(count):
    """'1 night' or '45 nights'."""
    return f"{count} night" if count == 1 else f"{count} nights"


def full_date(when):
    """A date as the page writes it: 'Sep 29, 2026'."""
    return f"{when:%b} {when.day}, {when.year}"


def span(first, last):
    """An export's dates: 'Jan 3 to Sep 29, 2026', 'Sep 29, 2026' for a single night,
    and both years when they differ: 'Mar 4, 2025 to Sep 29, 2026'."""
    if first == last:
        return full_date(last)
    if first.year == last.year:
        return f"{first:%b} {first.day} to {full_date(last)}"
    return f"{full_date(first)} to {full_date(last)}"


def data_range(count, first, last):
    """The top card's line on the export: 'Data range · 269 nights, Jan 3 to Sep 29,
    2026'."""
    return f"Data range · {nights(count)}, {span(first, last)}"


def loaded(count, first, last, files):
    """What the upload window read: the nights, the files found and, for a short export,
    that most rows will say not enough data."""
    lines = [f"Read {nights(count)}, {span(first, last)}."]
    missing = [why for name, why in WITHOUT.items() if name not in files]
    if missing:
        found = len(WITHOUT) + 1 - len(missing)
        lines.append(
            f"Found {found} of the {len(WITHOUT) + 1} files: {'; '.join(missing)}."
        )
    else:
        lines.append(f"Found all {len(WITHOUT) + 1} files.")
    if count < MIN_NIGHTS:
        lines.append(
            f"Most rows need {MIN_NIGHTS} nights, so most will say not enough data yet."
        )
    return lines


def short_line(count, dates=None):
    """The list's line when the export, or the date range picked (dates, such as 'Last 3
    months'), has too few nights for any row."""
    whose = "Your export has" if dates is None else f"The {dates.lower()} have"
    return (
        f"{whose} {nights(count)}. Every row needs at least {MIN_NIGHTS}, so none has "
        "a result yet."
    )


def empty_list(count, dates, hidden, missing):
    """What the Upstream list says instead of rows: that Hide weak links hid them all,
    that the date range (count nights; dates as for short_line) is too short, or that
    no row has a result, with each row's reason (missing)."""
    if hidden:
        return HIDDEN
    if count < MIN_NIGHTS:
        return short_line(count, dates)
    return " ".join([NO_RESULT, *missing])


def short_sentence(count, first, last):
    """Box 3's sentence when the export has too few nights for any row."""
    return f"Your export has {nights(count)}, {span(first, last)}."


# ---------- Page 2: Compare periods (his pick, Dec 11: Look A) ----------
# Just the numbers side by side (his words, Dec 7: "it doesn't need to interpret
# anything"): no links, no labels and no tests of whether a gap is real.
PAGES = ("One outcome", "Compare periods")
PERIODS = ("Period 1", "Period 2")
PERIODS_TITLE = "Your average night in each period"
PICK_PERIODS = "Pick both periods to see your average night in each."
TABLE_HEADS = ("Sleep measure", "Change", "2 minus 1")
NO_NUMBER = "–"
CHANGE_UNIT = {
    "average_hrv": "ms",
    "lowest_heart_rate": "bpm",
    "average_heart_rate": "bpm",
    "sleep_score": "points",
    "efficiency": "points",
}
# Why a sleep measure has a value on fewer of a period's nights than the period holds.
FEWER_WHY = {"sleep_score": "Oura gave no score on some nights."}
FEWER_WHY_ELSE = "Oura left it out on some nights."


def period_value(outcome, x):
    """A sleep measure's average night on page 2, to one decimal: '51.4 min', '4.7 h',
    '61.5', '88.2%', and the wake-up time to the minute: '12:53 AM'."""
    if outcome == "asleep_min":
        return f"{x / 60:.1f} h"
    if outcome == "wake_h":
        return clock(x)
    unit = {"sleep_score": "", "efficiency": "%"}.get(
        outcome, " " + LIST_UNIT.get(outcome, "min")
    )
    return f"{x:.1f}{unit}"


def period_change(outcome, first, second):
    """Period 2's average minus period 1's, worked out from the two numbers as shown,
    so it always matches them: '−4.2 min', '+2.9 points', and whole minutes for time
    asleep (shown in hours to one decimal) and the wake-up time: '+12 min'."""
    if outcome == "asleep_min":
        x, digits = (round(second / 60, 1) - round(first / 60, 1)) * 60, 0
    elif outcome == "wake_h":
        x, digits = round(second * 60) - round(first * 60), 0
    else:
        x, digits = round(second, 1) - round(first, 1), 1
    x = round(x, digits) + 0  # + 0 turns a −0.0 into 0.0
    sign = "+" if x > 0 else "−" if x < 0 else ""
    return f"{sign}{abs(x):.{digits}f} {CHANGE_UNIT.get(outcome, 'min')}"


def fewer_nights(outcome, counts):
    """The note under page 2's table on a sleep measure with a value on fewer nights
    than its periods hold: 'Sleep score: 156 and 105 nights. Oura gave no score on some
    nights.'"""
    why = FEWER_WHY.get(outcome, FEWER_WHY_ELSE)
    return f"{PICKER[outcome]}: {counts[0]} and {counts[1]} nights. {why}"

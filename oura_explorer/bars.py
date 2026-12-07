"""The bars in "What's linked to it": one per factor, how sure it is, and its label.

A bar compares nights at most 15 days apart. For every pair of the bar's nights 1 to 15
days apart, it takes the later night minus the earlier one, for the sleep measure, the
factor and everything the bar is matched on, and fits one slope through zero to all the
pairs' changes. Every night is in many pairs, so the standard error gets worked out
night by night, each night counted once: Newey-West with 7 lags, nights in date order.

How sure a bar is comes from counting, not from the normal curve, which is too sure
with a few months of nights. The bar's own comparison is fitted on 10,000 made-up sleep
measures with no link to the factor, built from the bar's own nights (see Null), and p
is how often one of them gives a result at least as strong as the real one. The 95%
range is as wide as those made-up results need, so it leaves out zero exactly when
p < 0.05.

The Advanced view also works out each bar four other ways, on the same nights: within
7 days, within 30 days, with no time limit, and within calendar months. A bar whose
label isn't the same every way gets a mark.
"""

import math
import zlib
from functools import cached_property, partial
from typing import Callable, NamedTuple

import numpy as np
import pandas as pd

WINDOW = 15
LAGS = 7
MIN_NIGHTS = 60
MIN_PAIRED_YES = 20
LOOKALIKE_R = 0.5
# How sure a result is: RUNS made-up outcomes, fitted BLOCK at a time to keep memory
# small, and some evidence when luck alone does it less than 1 time in LINE.
RUNS = 10_000
BLOCK = 2_500
LINE = 20
# Newey-West's weight for each lag (Bartlett).
WEIGHTS = 1 - np.arange(1, LAGS + 1) / (LAGS + 1)
# The day-to-day correlations the made-up outcomes can have (see Null).
LIKENESS = np.round(np.arange(-0.4, 0.9001, 0.05), 2)


class Bar(NamedTuple):
    """A bar's unit (how much of its factor box 3 talks about), its stage, whether it's
    yes/no, and its columns.

    Stages, in the order things happen: 0 background, 1 workouts, 2 the rest of the
    day, 3 bedtime, 4 the last hours before bed. Workouts come before the rest of the
    day: a hard workout can raise the day's stress readings, change calm time and
    steps, and lead to a nap, so the workouts bar doesn't hold those the same.
    """

    unit: float
    stage: int
    yes_no: bool
    terms: tuple[str, ...]


BARS = {
    "last_sleep_h": Bar(1.0, 0, False, ("last_sleep_h",)),  # an hour more sleep
    "weekend": Bar(1.0, 0, True, ("weekend",)),
    "spread_min": Bar(30.0, 0, False, ("spread_min",)),  # 30 minutes more spread
    "hard_min": Bar(15.0, 1, False, ("hard_min",)),  # 15 more hard minutes
    "stress_share": Bar(0.1, 2, False, ("stress_share",)),  # 10 points more
    "calm_share": Bar(0.1, 2, False, ("calm_share",)),  # 10 points more
    "steps_ph": Bar(100.0, 2, False, ("steps_ph",)),  # 100 more steps an hour
    "napped": Bar(1.0, 2, True, ("napped",)),
    "bedtime": Bar(1.0, 3, False, ("earlier", "later")),  # an hour
    "hours_awake": Bar(1.0, 3, False, ("hours_awake",)),  # an hour more awake
    "bb_stress": Bar(0.25, 4, False, ("bb_stress",)),  # 25 points more
    "bb_hr": Bar(5.0, 4, False, ("bb_hr",)),  # 5 bpm higher
    "bb_steps_k": Bar(0.5, 4, False, ("bb_steps_k",)),  # 500 steps more
    "evening_nap": Bar(1.0, 4, True, ("evening_nap",)),
}
# The bedtime bar has two sides. Look-alikes are judged on the signed distance from
# normal, and a later bar that holds it the same is matched on both sides and on the
# clock bedtime, so it compares nights that went to bed at the same time.
LOOKALIKE_COLUMN = {"bedtime": "dev"}
MATCHED_AS = {"bedtime": ("earlier", "later", "bed_h")}


def nightly_frame(con):
    """The nightly table, one row per night in date order, indexed by date."""
    query = "SELECT * FROM nightly ORDER BY night"
    frame = pd.DataFrame(con.execute(query).fetchnumpy())
    return frame.set_index(pd.DatetimeIndex(frame.pop("night")))


def day_numbers(dates):
    """Calendar day numbers of the nights' dates, to count the days between nights."""
    return dates.values.astype("datetime64[D]").astype(np.int64)


def month_numbers(dates):
    """One number per calendar month, counting years: same number, same month."""
    return np.asarray(dates.year * 12 + dates.month)


class Reach(NamedTuple):
    """Which nights a way compares each night with, and how.

    Night i is compared with the nights first[i] to last[i] - 1 in date order, itself
    included. The comparison L takes own[i] times the night's value minus each[i] times
    the sum over those nights. For pairs, that's the night's sum over its pairs of the
    night minus the other night; within months, the night minus its month's average.
    count[i] is how many comparisons the night is in (at least 1): its residual is the
    average over them.
    """

    first: np.ndarray
    last: np.ndarray
    own: np.ndarray
    each: np.ndarray
    count: np.ndarray


def near(days, window=WINDOW):
    """Compare each night with every night up to `window` days away. days must be
    sorted, one per night."""
    first = np.searchsorted(days, days - window, side="left")
    last = np.searchsorted(days, days + window, side="right")
    own = (last - first).astype(float)
    return Reach(first, last, own, np.ones(len(days)), np.maximum(own - 1, 1))


def same_month(months):
    """Compare each night with its calendar month's average, as with month indicators.
    months must be sorted (nights in date order)."""
    first = np.searchsorted(months, months, side="left")
    last = np.searchsorted(months, months, side="right")
    ones = np.ones(len(months))
    return Reach(first, last, ones, 1 / (last - first), ones)


def compared(reach):
    """Every two nights compared with each other, as (earlier, later) row numbers."""
    later_ones = np.maximum(reach.last - np.arange(1, len(reach.last) + 1), 0)
    earlier = np.repeat(np.arange(len(reach.last)), later_ones)
    start = np.repeat(np.cumsum(later_ones) - later_ones, later_ones)
    return earlier, earlier + 1 + np.arange(len(earlier)) - start


def pairs(days, window=WINDOW):
    """Every pair of nights 1 to `window` days apart, as (earlier, later) row numbers.

    days must be sorted, one per night.
    """
    return compared(near(days, window))


def in_a_pair(dates, window=WINDOW):
    """Which nights have at least one other night within `window` days of them."""
    earlier, later = pairs(day_numbers(dates), window)
    return np.bincount(np.concatenate([earlier, later]), minlength=len(dates)) > 0


def newey_west(scores, lags=LAGS):
    """Newey-West (Bartlett) sum of the outer products of score rows in date order."""
    total = scores.T @ scores
    for lag in range(1, lags + 1):
        cross = scores[lag:].T @ scores[:-lag]
        total = total + (1 - lag / (lags + 1)) * (cross + cross.T)
    return total


class Design:
    """A bar's nights and columns, compared one way, ready to fit many outcomes at once.

    With L the comparison (see Reach), the slopes are (X' L X)^-1 X' L y: for pairs, the
    same as fitting every pair's changes, without making the list of pairs. A night's
    residual is its average over its comparisons, (L y - L X b) / count, and the
    standard errors are Newey-West over the nights' scores, the night's row of L X
    times its residual. A night compared with no other night adds nothing.

    A column that doesn't change between the nights compared holds no information, so
    it's left out and the other slopes stay the same. Raises LinAlgError when the
    columns that do change always change together, so their slopes can't be told apart.
    """

    def __init__(self, X, reach, days):
        """X: the nights' columns (nights in date order). reach: whom each night is
        compared with. days: the nights' calendar day numbers."""
        earlier, later = compared(reach)
        dX = X[later] - X[earlier]
        self.moves = dX.any(axis=0)
        if np.linalg.matrix_rank(dX[:, self.moves]) < self.moves.sum():
            raise np.linalg.LinAlgError("columns that always change together")
        self.reach, self.days = reach, days
        self.X = X[:, self.moves]
        self.C = self.compare(self.X)
        self.bread = np.linalg.inv(self.X.T @ self.C)
        self.place = np.cumsum(self.moves) - 1  # a column's place among those that move

    def compare(self, Y):
        """L Y, one column per column of Y. Running sums do it without a nights-by-nights
        matrix: the nights a night is compared with sit next to it in date order."""
        r = self.reach
        Y = Y - Y.mean(axis=0)  # L takes nothing from a level, and the sums stay small
        running = np.zeros((len(Y) + 1, Y.shape[1]))
        np.cumsum(Y, axis=0, out=running[1:])
        Y *= r.own[:, None]
        Y -= r.each[:, None] * (running[r.last] - running[r.first])
        return Y

    @cached_property
    def matrix(self):
        """L as a nights-by-nights matrix, for the likeness table (see Null)."""
        r = self.reach
        column = np.arange(len(r.first))
        inside = (column >= r.first[:, None]) & (column < r.last[:, None])
        return np.diag(r.own) - r.each[:, None] * inside

    @cached_property
    def lags(self):
        """The days between every two nights, nights by nights."""
        return np.abs(self.days[:, None] - self.days[None, :])

    def _fit(self, Y):
        """The slopes of the columns that move, and each night's residual, for each
        outcome (column) of Y."""
        residuals = self.compare(Y)
        slopes = self.bread @ (self.X.T @ residuals)
        residuals -= self.C @ slopes
        residuals /= self.reach.count[:, None]
        return slopes, residuals

    def _error(self, j, E):
        """The standard error of the j-th moving column's slope, for each outcome's
        residuals (columns of E)."""
        U = (self.C @ self.bread[j])[:, None] * E
        var = np.einsum("ij,ij->j", U, U)
        for lag, weight in enumerate(WEIGHTS, start=1):
            var += 2 * weight * np.einsum("ij,ij->j", U[lag:], U[:-lag])
        return np.sqrt(var)

    def fit(self, y):
        """The slope and standard error of every column for the outcome y; NaN for a
        column that doesn't change."""
        slopes, E = self._fit(y[:, None])
        found = np.full(len(self.moves), np.nan), np.full(len(self.moves), np.nan)
        found[0][self.moves] = slopes[:, 0]
        found[1][self.moves] = [self._error(j, E)[0] for j in range(len(slopes))]
        return found

    def sizes(self, k, Y):
        """|slope over standard error| of column k, for each outcome (column) of Y."""
        j = self.place[k]
        slopes, E = self._fit(Y)
        return np.abs(slopes[j] / self._error(j, E))

    def estimate(self, k, y, name, runs=RUNS):
        """Column k's slope for the outcome y with its standard error, p and 95% range,
        or None when the column doesn't change.

        The odds come from runs made-up outcomes with no link to the column (see Null),
        drawn from a seed made from name, so the same nights always get the same odds.
        """
        if not self.moves[k]:
            return None
        slopes, errors = self.fit(y)
        seed = zlib.crc32(name.encode())
        return estimate(slopes[k], errors[k], Null(self, k).made_up(y, seed, runs))


class Null:
    """Column k of a design with its link set to zero, and made-up outcomes from it.

    A night's leftover is what's left of the outcome once everything else the bar takes
    into account and the nights around it are taken out: its residual in the fit
    without column k. A made-up outcome is built from the leftovers night by night:
    each night carries over its share of the made-up night before, as alike from one
    day to the next as the leftovers are, plus its own part of the leftover with a
    coin flip for its sign. So the made-up outcomes have no link to the column, but
    each night is as noisy as it really was and neighboring nights are as alike as they
    really are. (A wild bootstrap with the link set to zero and coin-flip signs,
    rebuilt day by day: the recursive-design wild bootstrap of Gonçalves and Kilian,
    2004.)
    """

    def __init__(self, design, k):
        others = np.delete(np.arange(design.X.shape[1]), design.place[k])
        self.design, self.k = design, k
        self.U = design.C[:, others]
        self.B = np.linalg.inv(design.X[:, others].T @ self.U)

    def leftovers(self, y):
        """Each night's leftover of the outcome y."""
        d = self.design
        Ly = d.compare(y[:, None])[:, 0]
        return (Ly - self.U @ (self.B @ (self.U.T @ y))) / d.reach.count

    def table(self):
        """How alike back-to-back days' leftovers come out, on average, when the noise
        behind them has each day-to-day correlation in LIKENESS. Exact, from the design:
        no random numbers.

        The leftovers are M y, with M = (L - L X0 B X0' L) / count. For noise whose
        correlation between nights t days apart is r to the power t, the expected sums
        of products of back-to-back leftovers are sums over every two nights of r to
        the power of the days between them, weighted by M's rows. Those weights are
        added up once by the days between the nights, so each correlation costs only a
        short sum.
        """
        d = self.design
        a = np.flatnonzero(np.diff(d.days) == 1)  # nights followed by the next day's
        M = (d.matrix - self.U @ self.B @ self.U.T) / d.reach.count[:, None]
        half = np.zeros(len(M))
        np.add.at(half, a, 0.5)
        np.add.at(half, a + 1, 0.5)
        lags = d.lags.ravel()
        cross = np.bincount(lags, weights=(M[a].T @ M[a + 1]).ravel())
        squares = np.bincount(lags, weights=((M * half[:, None]).T @ M).ravel())
        powers = LIKENESS[:, None] ** np.arange(len(cross))
        return (powers @ cross) / np.maximum(powers @ squares, 1e-300)

    def likeness(self, E):
        """The day-to-day correlation of the noise behind the leftovers E.

        Taking out the nights around a night makes the leftovers look less alike than
        the noise behind them, so the correlation of back-to-back days' leftovers is
        read back off the table. 0 with fewer than 5 back-to-back days.
        """
        a = np.flatnonzero(np.diff(self.design.days) == 1)
        if len(a) < 5:
            return 0.0
        table = self.table()
        if not np.all(np.diff(table) > 0):
            return 0.0
        squares = 0.5 * (E[a] @ E[a] + E[a + 1] @ E[a + 1])
        seen = E[a] @ E[a + 1] / squares if squares > 0 else 0.0
        return float(np.interp(seen, table, LIKENESS))

    def made_up(self, y, seed, runs=RUNS):
        """The sorted sizes (|slope over standard error|) of column k on runs made-up
        outcomes built from the outcome y."""
        E = self.leftovers(y)
        carry = self.likeness(E) ** np.diff(self.design.days)
        own = E - np.concatenate([[0.0], carry * E[:-1]])  # each night's own part
        rng = np.random.default_rng(seed)
        sizes = []
        for done in range(0, runs, BLOCK):
            Y = own[:, None] * coins(rng, (len(E), min(BLOCK, runs - done)))
            for night in range(1, len(Y)):
                Y[night] += carry[night - 1] * Y[night - 1]
            sizes.append(self.design.sizes(self.k, Y))
        return np.sort(np.concatenate(sizes))


def coins(rng, shape):
    """A fair coin flip for every entry: +1 or -1."""
    return rng.integers(0, 2, size=shape, dtype=np.int8) * 2.0 - 1.0


def fit_window(y, X, days, window=WINDOW):
    """Compare nights up to `window` days apart: a slope through zero per column of X.

    Fits every pair's changes (later night minus earlier). With window=math.inf every
    two nights are a pair, which gives the same slopes as one regression with no time
    control. Returns the slopes and their standard errors (see Design); a column that
    doesn't change gets NaN. Raises LinAlgError when the columns that do change always
    change together.
    """
    return Design(X, near(days, window), days).fit(y)


def paired_yes_nights(x, days, window=WINDOW):
    """How many yes nights can each get their own no night up to `window` days away.

    Going through the yes nights in date order and giving each the earliest free no
    night within reach pairs as many as possible.
    """
    no_days = days[x == 0]
    paired = free = 0
    for day in days[x == 1]:
        while free < len(no_days) and no_days[free] < day - window:
            free += 1
        if free < len(no_days) and no_days[free] <= day + window:
            paired += 1
            free += 1
    return paired


def paired_within_months(x, months):
    """How many yes nights can each get their own no night in the same month."""
    table = pd.crosstab(months, x)
    return 0 if table.shape[1] < 2 else int(table.min(axis=1).sum())


class Comparison(NamedTuple):
    """How a version compares nights: how it places nights, whom it compares each night
    with (from the places), and its yes/no rule."""

    place: Callable
    reach: Callable
    paired_yes: Callable


def within(window):
    """Compare nights at most `window` days apart, with the yes/no rule to match."""
    return Comparison(
        day_numbers,
        partial(near, window=window),
        partial(paired_yes_nights, window=window),
    )


# The page uses the first; the Advanced view shows them all.
COMPARISONS = {
    "15 days": within(WINDOW),
    "7 days": within(7),
    "30 days": within(30),
    "no time limit": within(math.inf),
    "same month": Comparison(month_numbers, same_month, paired_within_months),
}
MAIN = "15 days"


def lookalikes(nightly):
    """How each pair of the export's bars moves together (the correlation r), across
    all nights. Two bars from the same stage with |r| of LOOKALIKE_R or more are
    look-alikes.

    Only bars whose own columns vary in this export are in it. A bar whose columns are
    empty, such as workouts for an export without imported heart rate, is left out, so
    no bar shows it and no other bar holds it the same.
    """
    bars = [
        bar
        for bar, spec in BARS.items()
        if nightly[list(spec.terms)].nunique().min() > 1
    ]
    columns = [LOOKALIKE_COLUMN.get(bar, bar) for bar in bars]
    corr = nightly[columns].corr().to_numpy()
    return pd.DataFrame(corr, index=bars, columns=bars)


def lookalikes_in(nightly, everything):
    """The look-alikes for some of a person's nights, decided once from all of them.

    Which bars are look-alikes is worked out from every night (everything) and reused
    for any date range, so a range can't flip a pair near the cutoff. Only the bars
    whose columns vary in nightly are kept.
    """
    here = lookalikes(nightly).index
    full = lookalikes(everything)
    kept = [bar for bar in full.index if bar in here]
    return full.loc[kept, kept]


def held(bar, corr):
    """The bars a bar is matched on: those from earlier stages, and those from its own
    stage that aren't its look-alikes."""
    stage = BARS[bar].stage
    return [
        other
        for other in corr.index
        if other != bar
        and (
            BARS[other].stage < stage
            or (BARS[other].stage == stage and abs(corr.loc[bar, other]) < LOOKALIKE_R)
        )
    ]


def partners(bar, corr):
    """A bar's look-alikes, which it isn't matched on, with how each moves with it (the
    correlation r)."""
    return {
        other: float(corr.loc[bar, other])
        for other in corr.index
        if other != bar
        and BARS[other].stage == BARS[bar].stage
        and abs(corr.loc[bar, other]) >= LOOKALIKE_R
    }


def held_columns(bar, corr):
    """The columns behind the bars a bar is matched on."""
    return [
        column
        for other in held(bar, corr)
        for column in MATCHED_AS.get(other, BARS[other].terms)
    ]


def estimate(slope, error, made_up):
    """A slope with its standard error, 95% range and two-sided p.

    made_up holds the sorted sizes (|slope over standard error|) of the same fit on
    made-up outcomes with no link. p is the share of them at least as strong as this
    result, counting this one, so it's never 0. The range is the slope plus or minus
    the size a result has to beat for p < 1/LINE, times the standard error, so it
    leaves out zero exactly when p < 1/LINE. It needs at least LINE made-up results.
    """
    runs = len(made_up)
    as_strong = runs - np.searchsorted(made_up, abs(slope / error), side="left")
    most = -(-(runs + 1) // LINE) - 2  # the most as strong that still gives p < 1/LINE
    beat = made_up[runs - 1 - most]
    return {
        "effect": float(slope),
        "se": float(error),
        "low": float(slope - beat * error),
        "high": float(slope + beat * error),
        "p": float((1 + as_strong) / (runs + 1)),
    }


def bar_nights(nightly, outcome, bar, corr):
    """The nights behind a bar, and the usable nights it loses.

    A night is usable when it has the sleep measure, the bar's columns and everything
    the bar is matched on. A usable night with no other usable night within 15 days is
    lost. Returns the nights (those columns, indexed by date) and the lost nights'
    dates.
    """
    columns = [*BARS[bar].terms, *held_columns(bar, corr)]
    usable = nightly[[outcome, *columns]].dropna()
    in_pair = in_a_pair(usable.index)
    return usable[in_pair], usable.index[~in_pair]


def bar_design(nights, bar, corr, compare=MAIN):
    """The fit behind a bar on its nights (from bar_nights): its columns, which are the
    bar's terms in its steps and then what it's matched on, and the Design comparing
    them the compare way. Raises LinAlgError when the columns change together."""
    spec, way = BARS[bar], COMPARISONS[compare]
    columns = pd.concat(
        [nights[list(spec.terms)] / spec.unit, nights[held_columns(bar, corr)]], axis=1
    )
    reach = way.reach(way.place(nights.index))
    return columns, Design(columns.to_numpy(float), reach, day_numbers(nights.index))


def fit_bar(nightly, outcome, bar, corr, compare=MAIN):
    """One bar: what it's matched on, the nights behind it and, if enough, its terms.

    compare names one of COMPARISONS. Every way uses the same nights (see bar_nights).
    A yes/no bar also counts its yes nights.
    A bar with too few nights, or a yes/no bar with too few yes nights that can be
    paired with a no night, gets no terms: not enough data. With enough, a term whose
    column doesn't change between the nights compared gets no result either, and when
    the columns change together so that nothing can be told apart, the bar is marked
    tied and no term gets a result. Each term's odds come from its own made-up
    outcomes (Design.estimate), named after the sleep measure, the term and the way.
    """
    spec, way = BARS[bar], COMPARISONS[compare]
    terms = list(spec.terms)
    nights, lost = bar_nights(nightly, outcome, bar, corr)
    result = {
        "held": held(bar, corr),
        "partners": partners(bar, corr),
        "nights": len(nights),
        "lost": [f"{night:%Y-%m-%d}" for night in lost],
    }
    enough = len(nights) >= MIN_NIGHTS
    if spec.yes_no:
        result["yes"] = int((nights[terms[0]] == 1).sum())
        place = way.place(nights.index)
        result["paired_yes"] = way.paired_yes(nights[terms[0]].to_numpy(), place)
        enough = enough and result["paired_yes"] >= MIN_PAIRED_YES
    if enough:
        y = nights[outcome].to_numpy(float)
        try:
            _, design = bar_design(nights, bar, corr, compare)
        except np.linalg.LinAlgError:
            result["tied"] = True
        else:
            found = {
                term: design.estimate(k, y, f"{outcome} {term} {compare}")
                for k, term in enumerate(terms)
            }
            result["terms"] = {t: each for t, each in found.items() if each is not None}
    return result


def benjamini_hochberg(p):
    """Benjamini-Hochberg q values for a list of p values.

    A p value that's missing (NaN) gets no q value and isn't counted, so it can't
    change the others.
    """
    p = np.asarray(p, float)
    q = np.full_like(p, np.nan)
    order = np.flatnonzero(~np.isnan(p))
    order = order[np.argsort(p[order])]
    ranked = p[order] * len(order) / np.arange(1, len(order) + 1)
    q[order] = np.minimum(np.minimum.accumulate(ranked[::-1])[::-1], 1)
    return q


# The labels that say there's a link.
LINKS = ("Strong evidence", "Some evidence")


def label(q, p):
    """The evidence label on a bar."""
    if q < 0.05:
        return "Strong evidence"
    return "Some evidence" if p < 0.05 else "No clear link"


def linked_bars(nightly, outcome, compare=MAIN, corr=None):
    """Every bar for one sleep measure, labelled.

    Labels use Benjamini-Hochberg across every term tested for the sleep measure:
    strong evidence when q < 0.05, some evidence when p < 0.05, else no clear link.
    corr gives the look-alikes (see lookalikes_in); by default they come from these
    nights.
    """
    corr = lookalikes(nightly) if corr is None else corr
    bars = {bar: fit_bar(nightly, outcome, bar, corr, compare) for bar in corr.index}
    tested = [term for bar in bars.values() for term in bar.get("terms", {}).values()]
    for term, q in zip(tested, benjamini_hochberg([term["p"] for term in tested])):
        term["q"], term["label"] = float(q), label(q, term["p"])
    return bars


def bedtime_breakdown(nightly, outcome, compare=MAIN, corr=None):
    """Split each side of the bedtime bar: the part through time asleep, and the rest.

    Going to bed later than normal usually means a shorter night, and a shorter night
    changes most sleep measures. Each side of the bar (per hour earlier, per hour later)
    is the sum of two parts: the change in time asleep times what an hour of sleep goes
    with, and the rest, which goes with the bedtime at the same length of sleep. Both
    come from the bar's own nights and matching, each with its own made-up outcomes;
    the total's are named as the bar's, so it gets the bar's odds. A side whose column
    doesn't change is left out. Returns None for time asleep itself, when the export
    has no bedtime bar, or when there are too few nights. corr gives the look-alikes,
    as for linked_bars.
    """
    corr = lookalikes(nightly) if corr is None else corr
    if outcome == "asleep_min" or "bedtime" not in corr.index:
        return None
    way, sides = COMPARISONS[compare], list(BARS["bedtime"].terms)
    matched = held_columns("bedtime", corr)
    usable = nightly[[outcome, "asleep_min", *sides, *matched]].dropna()
    nights = usable[in_a_pair(usable.index)]
    if len(nights) < MIN_NIGHTS:
        return None
    reach, days = way.reach(way.place(nights.index)), day_numbers(nights.index)
    X = nights[[*sides, *matched]].to_numpy(float)
    y = nights[outcome].to_numpy(float)
    asleep = nights["asleep_min"].to_numpy(float)
    bar = Design(X, reach, days)
    same_sleep = Design(np.column_stack([X, asleep / 60]), reach, days)
    per_hour = same_sleep.fit(y)[0][-1]  # what an hour of sleep goes with
    split = {}
    for k, side in enumerate(sides):
        name = f"{outcome} {side} {compare}"
        sleep = bar.estimate(k, asleep, f"{name} time asleep")
        if sleep is not None:
            split[side] = {
                "total": bar.estimate(k, y, name),
                "sleep_min": sleep,
                "through_sleep": float(sleep["effect"] / 60 * per_hour),
                "rest": same_sleep.estimate(k, y, f"{name} the rest"),
            }
    return {"nights": len(nights), "sides": split}


def steady(found):
    """Whether results worked out several ways agree on whether there's a link: all a
    link (some or strong evidence) or all no clear link. found holds each way's result,
    or None where a way has none; those don't count. A move between strong and some
    evidence keeps a result steady (his call, Dec 6)."""
    return len({each["label"] in LINKS for each in found.values() if each}) < 2


def every_way(nightly, outcome, corr=None, known=None):
    """Each bar's terms worked out every way, and whether each one's link holds.

    The page's labels come from the 15-day comparison. The Advanced view shows every
    way side by side and marks a term that isn't steady. corr gives the look-alikes,
    as for linked_bars; known holds lists already worked out, by way, such as the
    page's own.
    """
    corr = lookalikes(nightly) if corr is None else corr
    known = known or {}
    ways = {
        way: known[way] if way in known else linked_bars(nightly, outcome, way, corr)
        for way in COMPARISONS
    }
    result = {}
    for bar in ways[MAIN]:
        for term in BARS[bar].terms:
            found = {
                way: bars[bar].get("terms", {}).get(term) for way, bars in ways.items()
            }
            result[term] = {"ways": found, "steady": steady(found)}
    return result

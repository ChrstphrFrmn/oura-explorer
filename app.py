"""Oura Explorer, page 1: pick a sleep measure and see what's linked to it.

Run it with: streamlit run app.py
"""

import base64
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from oura_explorer import charts, downstream_wording, summary
from oura_explorer.bars import (
    BARS,
    bar_nights,
    bedtime_breakdown,
    linked_bars,
    lookalikes_in,
    nightly_frame,
)
from oura_explorer.downstream import downstream, matched_columns, row_nights
from oura_explorer.linked_list import bar_list, word_list
from oura_explorer.load import load_export, night_summary
from oura_explorer.wording import (
    BAND_NOTE,
    FOOTNOTE,
    LIST_NOUN,
    MEASURES,
    PAIR_LEGEND,
    PAIR_MARK,
    PICKER,
    SHORT,
    SHOW_BY,
    TREND_TITLE,
    WEEKDAY_VERDICT,
    bar_of,
    box,
    chart_words,
    clock,
    list_value,
    missing_note,
    top_value,
)

HERE = Path(__file__).parent
DEMO_EXPORT = HERE / "demo-data"
# A logo for the header: a PNG twice as wide as it is tall. Without one, the header
# shows the moon and the name.
LOGO = HERE / "assets" / "logo.png"
STYLE = HERE / "style.css"
COLOR = {
    "Strong evidence": "#3442B0",
    "Some evidence": "#8D97E3",
    "No clear link": "#BCC2CC",
}
RANK = {"Strong evidence": 0, "Some evidence": 1, "No clear link": 2}
# The date ranges: how many days back from the last night (None: every night).
RANGES = {"All your data": None, "Last 6 months": 183, "Last 3 months": 92}


@st.cache_resource
def demo_database():
    """Load the demo export once and keep its database for every visit."""
    return load_export(DEMO_EXPORT)


@st.cache_resource
def demo_nightly():
    """The demo export's nightly table, one row per night."""
    return nightly_frame(demo_database())


def nights_in(days):
    """The demo export's nights in a date range: every one, or the last days days."""
    nightly = demo_nightly()
    if days is None:
        return nightly
    return nightly[nightly.index > nightly.index.max() - pd.Timedelta(days=days)]


@st.cache_data
def matching(days):
    """Which bars are look-alikes in a date range, decided from every night (Change 5)."""
    return lookalikes_in(nights_in(days), demo_nightly())


@st.cache_data
def upstream(outcome, days):
    """Every Upstream bar for a sleep measure in a date range, labelled, and the
    bedtime breakdown."""
    nightly, corr = nights_in(days), matching(days)
    return (
        linked_bars(nightly, outcome, corr=corr)["bars"],
        bedtime_breakdown(nightly, outcome, corr=corr),
    )


@st.cache_data
def next_day_rows(outcome, days):
    """Every Downstream row for a sleep measure in a date range, labelled."""
    return downstream(nights_in(days), outcome)


def normal_bedtime(con, days):
    """The normal bedtime as of a date range's last night, as a clock time."""
    return clock(summary.normal_bedtime(con, nights_in(days).index.max()))


def top_card(con):
    """The name, the sleep measure picker and its average night down the left; the
    export's dates, the Upload button and the chart of averages on the right.

    Returns the sleep measure picked.
    """
    count, first, last = night_summary(con)
    with st.container(horizontal=True, gap=28, height="stretch"):
        with st.container(
            width=196, height="stretch", vertical_alignment="distribute", gap=8
        ):
            st.html(f'<div class="brand">{brand_name()}</div>')
            with st.container(gap=12):
                outcome = st.selectbox(
                    "What matters to you?",
                    list(MEASURES),
                    format_func=PICKER.get,
                    key="outcome",
                )
                st.html(average_night(con, outcome))
        with st.container(height="stretch", gap=4):
            chart_side(con, outcome, count, first, last)
    return outcome


def chart_side(con, outcome, count, first, last):
    """The right of the top card: the export's dates, the Upload button and the chart of
    averages by week, month or day of week, stretched to the card's bottom."""
    with st.container(
        horizontal=True, vertical_alignment="center", wrap=False, key="export"
    ):
        st.html(
            f'<span class="export">Data range · {count} nights, {first:%b} '
            f"{first.day} to {last:%b} {last.day}, {last.year}</span>"
        )
        if st.button("Upload your export", type="primary", key="upload"):
            st.toast("Uploading your own export comes next.")
    with st.container(horizontal=True, vertical_alignment="center", key="trend"):
        st.html(
            f'<div class="chart-title">{TREND_TITLE[outcome]}'
            f"<span>{BAND_NOTE}</span></div>"
        )
        by = st.selectbox(
            "Show by",
            SHOW_BY,
            label_visibility="collapsed",
            key="show_by",
            width=144,
        )
    usual = summary.usual_range(con, outcome)
    if by == "By day of week":
        days, differ = summary.by_weekday(con, outcome)
        chart = charts.weekday_chart(days, outcome, usual, WEEKDAY_VERDICT.get(differ))
    else:
        points = summary.monthly if by == "By month" else summary.weekly
        chart = charts.trend_chart(points(con, outcome), outcome, usual)
    st.altair_chart(chart, width="content", theme=None)


def brand_name():
    """The header's name: the logo if assets/logo.png exists, else the moon and
    'Oura Explorer'."""
    if not LOGO.exists():
        return "<b>Oura Explorer</b>"
    picture = base64.b64encode(LOGO.read_bytes()).decode()
    return (
        f'<img class="logo" src="data:image/png;base64,{picture}" alt="Oura Explorer">'
    )


def average_night(con, outcome):
    """The numbers under the picker: the average night by period."""
    cells = "".join(
        f"<span>{period}</span><b>{top_value(outcome, value)}</b>"
        for period, value in summary.average_night(con, outcome)
    )
    return (
        '<div class="numbers"><h6>Average night</h6>'
        f'<div class="pairs">{cells}</div></div>'
    )


def bar_rows(outcome, bars, hide_weak):
    """The Upstream list's rows, strongest evidence first, and a note on rows without
    data."""
    rows, missing = [], []
    for bar, result in bars.items():
        for term in BARS[bar].terms:
            estimate = result.get("terms", {}).get(term)
            if estimate is None:
                missing.append(missing_note(term, result))
            elif not (hide_weak and estimate["label"] == "No clear link"):
                effect = estimate["effect"] * MEASURES[outcome].times
                name, per = SHORT[term]
                rows.append(
                    {
                        "id": term,
                        "name": name,
                        "per": per,
                        "effect": effect,
                        "value": list_value(outcome, effect),
                        "label": estimate["label"],
                        "color": COLOR[estimate["label"]],
                        "pair": PAIR_MARK if result["partners"] else "",
                    }
                )
    rows.sort(key=lambda row: (RANK[row["label"]], -abs(row["effect"])))
    end = max((abs(row["effect"]) for row in rows), default=1) * 1.1
    for row in rows:
        row["width"] = round(abs(row["effect"]) / end * 50, 1)
    return rows, missing


def linked_card(outcome):
    """'What's linked to your ...': the switches and the list.

    Returns the direction picked, the date range picked (as days back, from RANGES)
    and the row picked (None when no row is shown).
    """
    name = MEASURES[outcome].name
    with st.container(
        horizontal=True, vertical_alignment="center", wrap=False, key="linked_head"
    ):
        st.html(f"<h2>What's linked to your {escape(name)}</h2>")
        direction = st.segmented_control(
            "Direction",
            ["Upstream", "Downstream"],
            default="Upstream",
            required=True,
            label_visibility="collapsed",
            key="direction",
        )
    with st.container(
        horizontal=True, vertical_alignment="center", wrap=False, key="controls"
    ):
        st.html(
            f'<span class="hint">{direction}: what '
            + (
                f"may affect your {escape(name)} that night"
                if direction == "Upstream"
                else f"your {escape(name)} may affect the next day"
            )
            + "</span>"
        )
        dates = st.selectbox(
            "Dates",
            list(RANGES),
            label_visibility="collapsed",
            key="dates",
            width=130,
        )
        hide_weak = st.checkbox("Hide weak links", key="hide_weak")
        st.checkbox("Advanced", key="advanced", disabled=True)
    days = RANGES[dates]
    if direction == "Upstream":
        return direction, days, upstream_list(outcome, days, hide_weak)
    return direction, days, downstream_list(outcome, days, hide_weak)


def upstream_list(outcome, days, hide_weak):
    """The Upstream list: each factor's size as a bar. Returns the row picked."""
    bars, _ = upstream(outcome, days)
    rows, missing = bar_rows(outcome, bars, hide_weak)
    if not rows:
        st.html('<p class="hint">No rows to show.</p>')
        return None
    noun, measure = LIST_NOUN[outcome], MEASURES[outcome]
    picked = bar_list(
        rows,
        rows[0]["id"],
        f"{measure.down} {noun}",
        f"{measure.up} {noun}",
        key=f"rows-{outcome}",
    )
    legend = "".join(
        f'<span><i style="background: {color}"></i>{label}</span>'
        for label, color in COLOR.items()
    )
    if any(row["pair"] for row in rows):
        legend += f'<span><b class="pair">{PAIR_MARK}</b>{PAIR_LEGEND}</span>'
    footnote = " ".join(missing + [FOOTNOTE])
    st.html(
        f'<div class="footnote"><div class="legend">{legend}</div>'
        f"<span>{escape(footnote)}</span></div>"
    )
    shown = [row["id"] for row in rows]
    return picked if picked in shown else shown[0]


def downstream_list(outcome, days, hide_weak):
    """The Downstream list: each next-day thing's size in words and how sure, most sure
    first. Returns the row picked."""
    rows, _ = downstream_wording.list_rows(next_day_rows(outcome, days))
    if hide_weak:
        rows = [row for row in rows if row["label"] != "No clear link"]
    if not rows:
        st.html('<p class="hint">No rows to show.</p>')
        return None
    for row in rows:
        row["color"] = COLOR.get(row["label"])
    heads = downstream_wording.heads(outcome)
    picked = word_list(rows, rows[0]["id"], heads, key=f"next-{outcome}")
    st.html(f'<div class="footnote"><span>{escape(FOOTNOTE)}</span></div>')
    shown = [row["id"] for row in rows]
    return picked if picked in shown else shown[0]


def box_top(words):
    """Box 3's top as HTML: the title, its line and the finding, then how sure it is,
    or why there's no result yet."""
    top = (
        f'<span class="caps">{escape(words.title)}</span>'
        f'<span class="small">{escape(words.line)}</span>'
        f'<p class="sentence">{escape(words.sentence)}</p>'
    )
    if words.pair_head:
        top += (
            f'<span class="body"><b>{escape(words.pair_head)}:</b> '
            f"{escape(words.pair_line)}</span>"
        )
    if words.why:
        return top + f'<span class="body">{escape(words.why)}</span>'
    label, meaning = words.meaning.split(": ", 1)
    sure = [
        f'<span class="body"><i style="background: {COLOR[label]}"></i>'
        f"<b>{label}:</b> {escape(meaning)}</span>",
        f'<span class="small">{escape(words.range)}</span>',
    ]
    if words.scale:
        sure.append(f'<span class="small">{escape(words.scale)}</span>')
    return top + f'<div class="sure">{"".join(sure)}</div>'


def box3(con, outcome, days, term):
    """Box 3 for an Upstream row: what it found, how sure, its nights, how it compared."""
    bars, breakdown = upstream(outcome, days)
    bar = bars[bar_of(term)]
    tested = sum(len(found.get("terms", {})) for found in bars.values())
    normal = normal_bedtime(con, days)
    words = box(outcome, term, bar, tested, breakdown, normal, summary.hard_level(con))
    st.html(f'<div class="box">{box_top(words)}</div>')
    if words.why:
        return
    nightly = nights_in(days)
    nights, _ = bar_nights(nightly, outcome, bar_of(term), matching(days))
    shown = chart_words(outcome, term, bar)
    chart = charts.box_chart(nights, nightly, outcome, term, bar, shown)
    st.altair_chart(chart, width="content", theme=None, key=f"chart-{outcome}-{term}")
    parts = [f'<span class="small">{escape(shown.caption)}</span>']
    if words.note:
        parts.append(note(words.note))
    if words.split:
        parts.append(section(words.split_head, words.split))
    parts.append(section("How the nights were compared", words.compared))
    st.html(f'<div class="box">{"".join(parts)}</div>')


def next_day_box(con, outcome, days, column):
    """Box 3 for a Downstream row: what it found and how sure, its nights, how it
    compared. When no row has enough data, the list's summary line instead."""
    rows = next_day_rows(outcome, days)
    _, summary_line = downstream_wording.list_rows(rows)
    if summary_line:
        st.html(
            f'<div class="box"><span class="body">{escape(summary_line)}</span></div>'
        )
        return
    found = rows[column]
    tested = sum("estimate" in row for row in rows.values())
    normal = normal_bedtime(con, days)
    words = downstream_wording.box(
        outcome, column, found, tested, normal, summary.hard_level(con)
    )
    top = box_top(words) + (note(words.note) if words.note else "")
    st.html(f'<div class="box">{top}</div>')
    if words.why:
        return
    nightly = nights_in(days)
    nights, _ = row_nights(nightly, outcome, column, matched_columns(nightly))
    shown = downstream_wording.chart_words(outcome, column, found)
    chart = charts.next_day_chart(nights, outcome, column, found["estimate"], shown)
    st.altair_chart(
        chart, width="content", theme=None, key=f"next-chart-{outcome}-{column}"
    )
    compared = section("How the nights were compared", words.compared)
    st.html(
        f'<div class="box"><span class="small">{escape(shown.caption)}</span>'
        f"{compared}</div>"
    )


def note(text):
    """A shaded note, such as the one on stress and calm readings."""
    return f'<p class="note">{escape(text)}</p>'


def section(head, text):
    """A small heading with its paragraph."""
    return (
        f'<div class="section"><b>{escape(head)}</b>'
        f'<span class="body">{escape(text)}</span></div>'
    )


def main():
    """Draw page 1: the top card and the list on the left, box 3 on the right."""
    st.set_page_config(page_title="Oura Explorer", layout="wide")
    st.html(STYLE)
    con = demo_database()
    left, right = st.columns([702, 530], gap=12)
    with left.container(gap=10):
        with st.container(key="top", height=232, gap=6):
            outcome = top_card(con)
        with st.container(key="linked", height=450, gap=4):
            direction, days, picked = linked_card(outcome)
    with right:
        with st.container(key="box3", height=692, gap=6):
            if picked and direction == "Upstream":
                box3(con, outcome, days, picked)
            elif picked:
                next_day_box(con, outcome, days, picked)


if __name__ == "__main__":
    main()

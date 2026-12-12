"""Oura Explorer. Page 1, One outcome: pick a sleep measure and see what's linked to it.
Page 2, Compare periods: each sleep measure's average night in two date ranges.

Run it with: streamlit run app.py
"""

import base64
from datetime import date
from html import escape
from pathlib import Path
from typing import NamedTuple

import streamlit as st

from oura_explorer import advanced_wording, charts, downstream_wording, summary
from oura_explorer.bars import BARS, MIN_NIGHTS, bar_nights
from oura_explorer.downstream import matched_columns, row_nights
from oura_explorer.export import Export, NotAnExport
from oura_explorer.linked_list import bar_list, word_list
from oura_explorer.wording import (
    BACK_TO_DEMO,
    BAND_NOTE,
    FOOTNOTE,
    LIST_NOUN,
    MEASURES,
    NO_NUMBER,
    PAGES,
    PAIR_LEGEND,
    PAIR_MARK,
    PERIODS,
    PERIODS_TITLE,
    PICK_PERIODS,
    PICKER,
    READING,
    SEE_MINE,
    SHORT,
    SHORT_HEAD,
    SHORT_TOP,
    SHORT_WHY,
    HIDDEN,
    SHOW_BY,
    TABLE_HEADS,
    TREND_TITLE,
    UPLOAD,
    UPLOAD_HELP,
    UPLOAD_NOTE,
    WEEKDAY_VERDICT,
    bar_of,
    box,
    chart_words,
    clock,
    data_range,
    empty_list,
    fewer_nights,
    list_value,
    loaded,
    missing_note,
    nights,
    period_change,
    period_value,
    short_sentence,
    span,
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
MARK_LEGEND = (
    f'<span><b class="pair">{advanced_wording.MARK}</b>'
    f"{advanced_wording.MARK_LEGEND}</span>"
)
# The date ranges: how many days back from the last night (None: every night).
RANGES = {"All your data": None, "Last 6 months": 183, "Last 3 months": 92}


@st.cache_resource
def demo_export():
    """The demo export, read once and shared by every visit."""
    return Export.from_folder(DEMO_EXPORT)


def current_export():
    """The visitor's own upload while they're using it, otherwise the demo."""
    return st.session_state.get("uploaded") or demo_export()


def normal_bedtime(export, days):
    """The normal bedtime as of a date range's last night, as a clock time, or None
    when no night has one yet (then no row names it)."""
    last = export.nights_in(days).index.max()
    normal = summary.normal_bedtime(export.con, last)
    return None if normal is None else clock(normal)


def top_card(export):
    """The name, the sleep measure picker and its average night down the left; the
    export's dates, the Upload button and the chart of averages on the right.

    Returns the sleep measure picked.
    """
    count, first, last = export.summary()
    measures = export.measures()
    if st.session_state.get("outcome", measures[0]) not in measures:
        del st.session_state["outcome"]  # a sleep measure this export doesn't have
    with st.container(horizontal=True, gap=28, height="stretch"):
        with st.container(
            width=196, height="stretch", vertical_alignment="distribute", gap=8
        ):
            brand_row()
            with st.container(gap=12):
                outcome = st.selectbox(
                    "What matters to you?",
                    measures,
                    format_func=PICKER.get,
                    key="outcome",
                    persist_state="page",
                )
                st.html(average_night(export.con, outcome))
        with st.container(height="stretch", gap=4):
            chart_side(export.con, outcome, count, first, last)
    return outcome


def chart_side(con, outcome, count, first, last):
    """The right of the top card: the export's dates, the Upload button and the chart of
    averages by week, month or day of week, stretched to the card's bottom."""
    export_row(count, first, last)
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
            persist_state="page",
        )
    usual = summary.usual_range(con, outcome)
    if by == "By day of week":
        days, differ = summary.by_weekday(con, outcome)
        chart = charts.weekday_chart(days, outcome, usual, WEEKDAY_VERDICT.get(differ))
    else:
        points = summary.monthly if by == "By month" else summary.weekly
        chart = charts.trend_chart(points(con, outcome), outcome, usual)
    st.altair_chart(chart, width="content", theme=None)


def export_row(count, first, last):
    """The export's dates and the Upload button, or Back to the demo while the
    visitor's own upload is in use."""
    with st.container(
        horizontal=True, vertical_alignment="center", wrap=False, key="export"
    ):
        st.html(f'<span class="export">{escape(data_range(count, first, last))}</span>')
        if "uploaded" in st.session_state:
            if st.button(BACK_TO_DEMO, key="demo"):
                for key in ("uploaded", "read", "export_files"):
                    st.session_state.pop(key, None)
                st.rerun()
        elif st.button(UPLOAD, type="primary", key="upload"):
            upload_window()


@st.dialog(UPLOAD)
def upload_window():
    """The upload window: an Oura export in, what was read out, then the visitor's own
    page."""
    st.html(f'<p class="body">{escape(UPLOAD_HELP)}</p>')
    uploads = st.file_uploader(
        UPLOAD,
        type=["zip", "csv"],
        accept_multiple_files=True,
        label_visibility="collapsed",
        key="export_files",
    )
    if uploads:
        read = read_once(uploads)
        if isinstance(read, Export):
            first, *rest = loaded(*read.summary(), read.files)
            lines = [f"<b>{escape(first)}</b>", *map(escape, rest)]
            st.html(f'<p class="loaded">{"<br>".join(lines)}</p>')
            if st.button(SEE_MINE, type="primary", key="see_mine"):
                st.session_state.uploaded = read
                st.rerun()
        else:
            st.html(f'<p class="not-read">{escape(read)}</p>')
    st.html(f'<p class="small">{escape(UPLOAD_NOTE)}</p>')


def read_once(uploads):
    """The export in the uploaded files, or why it can't be read: worked out once for
    the same files, however often the window redraws."""
    files = tuple(upload.file_id for upload in uploads)
    if st.session_state.get("read", (None,))[0] != files:
        with st.spinner(READING):
            try:
                read = Export.from_upload(uploads)
            except NotAnExport as problem:
                read = str(problem)
        st.session_state.read = (files, read)
    return st.session_state.read[1]


def brand_row():
    """The logo and, beside it, the switch between the two pages (his pick, Dec 11: Look
    A). It sits in the same spot on both pages: the space page 1 had free right of the
    logo, so nothing on page 1 moved."""
    with st.container(horizontal=True, gap=4, wrap=False, key="brand_row"):
        st.html(f'<div class="brand">{brand_name()}</div>')
        st.segmented_control(
            "Page", PAGES, required=True, label_visibility="collapsed", key="page"
        )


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
    end = max((abs(row["effect"]) for row in rows), default=0) * 1.1 or 1
    for row in rows:
        row["width"] = round(abs(row["effect"]) / end * 50, 1)
    return rows, missing


def linked_card(export, outcome):
    """'What's linked to your ...': the switches and the list.

    Returns the direction picked, the date range picked (as days back, from RANGES)
    and the row picked (None when no row is shown).
    """
    name = MEASURES[outcome].name
    with st.container(
        horizontal=True, vertical_alignment="center", wrap=False, key="linked_head"
    ):
        st.html(f"<h2>What's linked to your {escape(name)}</h2>")
        st.session_state.setdefault("direction", "Upstream")
        direction = st.segmented_control(
            "Direction",
            ["Upstream", "Downstream"],
            required=True,
            label_visibility="collapsed",
            key="direction",
            persist_state="page",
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
            persist_state="page",
        )
        hide_weak = st.checkbox(
            "Hide weak links", key="hide_weak", persist_state="page"
        )
        st.checkbox(
            "Advanced", key="advanced", on_change=open_window, persist_state="page"
        )
    days = RANGES[dates]
    if direction == "Upstream":
        return direction, days, upstream_list(export, outcome, dates, hide_weak)
    return direction, days, downstream_list(export, outcome, days, hide_weak)


def upstream_list(export, outcome, dates, hide_weak):
    """The Upstream list: each factor's size as a bar. Returns the row picked, or None
    when no row shows, and then says why."""
    days = RANGES[dates]
    bars, _ = export.upstream(outcome, days)
    rows, missing = bar_rows(outcome, bars, hide_weak)
    if not rows:
        hidden = hide_weak and any(bar.get("terms") for bar in bars.values())
        count = len(export.nights_in(days))
        why = empty_list(count, None if days is None else dates, hidden, missing)
        st.html(f'<p class="body">{escape(why)}</p>')
        return None
    marks = st.session_state.get("advanced") and mark(
        rows, ways_of(export.ways, outcome, days)
    )
    noun, measure = LIST_NOUN[outcome], MEASURES[outcome]
    picked = bar_list(
        rows,
        f"{measure.down} {noun}",
        f"{measure.up} {noun}",
        key=f"rows-{outcome}",
        on_click=open_window,
    )
    legend = "".join(
        f'<span><i style="background: {color}"></i>{label}</span>'
        for label, color in COLOR.items()
    )
    if any(row["pair"] for row in rows):
        legend += f'<span><b class="pair">{PAIR_MARK}</b>{PAIR_LEGEND}</span>'
    if marks:
        legend += MARK_LEGEND
    footnote = " ".join(missing + [FOOTNOTE])
    st.html(
        f'<div class="footnote"><div class="legend">{legend}</div>'
        f"<span>{escape(footnote)}</span></div>"
    )
    return picked


def downstream_list(export, outcome, days, hide_weak):
    """The Downstream list: each next-day thing's size in words and how sure, most sure
    first. Returns the row picked."""
    rows, _ = downstream_wording.list_rows(export.next_day_rows(outcome, days))
    if not rows:
        st.html('<p class="hint">No rows to show.</p>')
        return None
    if hide_weak:
        rows = [row for row in rows if row["label"] != "No clear link"]
    if not rows:
        st.html(f'<p class="body">{escape(HIDDEN)}</p>')
        return None
    for row in rows:
        row["color"] = COLOR.get(row["label"])
    marks = st.session_state.get("advanced") and mark(
        rows, ways_of(export.next_day_ways, outcome, days)
    )
    heads = downstream_wording.heads(outcome)
    picked = word_list(rows, heads, key=f"next-{outcome}", on_click=open_window)
    legend = f'<div class="legend">{MARK_LEGEND}</div>' if marks else ""
    st.html(f'<div class="footnote">{legend}<span>{escape(FOOTNOTE)}</span></div>')
    return picked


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


def box3(export, outcome, days, term):
    """Box 3 for an Upstream row: the finding, how sure, the nights, the comparison."""
    bars, breakdown = export.upstream(outcome, days)
    bar = bars[bar_of(term)]
    tested = sum(len(found.get("terms", {})) for found in bars.values())
    normal = normal_bedtime(export, days)
    hard = summary.hard_level(export.con)
    words = box(outcome, term, bar, tested, breakdown, normal, hard)
    st.html(f'<div class="box">{box_top(words)}</div>')
    if words.why:
        return
    nightly = export.nights_in(days)
    nights, _ = bar_nights(nightly, outcome, bar_of(term), export.matching(days))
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


def next_day_box(export, outcome, days, column):
    """Box 3 for a Downstream row: what it found and how sure, its nights, how it
    compared. When no row has enough data, the list's summary line instead."""
    rows = export.next_day_rows(outcome, days)
    _, summary_line = downstream_wording.list_rows(rows)
    if summary_line:
        st.html(
            f'<div class="box"><span class="body">{escape(summary_line)}</span></div>'
        )
        return
    found = rows[column]
    tested = sum("estimate" in row for row in rows.values())
    normal = normal_bedtime(export, days)
    words = downstream_wording.box(
        outcome, column, found, tested, normal, summary.hard_level(export.con)
    )
    top = box_top(words) + (note(words.note) if words.note else "")
    st.html(f'<div class="box">{top}</div>')
    if words.why:
        return
    nightly = export.nights_in(days)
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


def short_box(export):
    """Box 3 for an export too short for any row: why, and what already works."""
    sentence = short_sentence(*export.summary())
    return (
        f'<div class="box"><span class="caps">{SHORT_HEAD}</span>'
        f'<p class="sentence">{escape(sentence)}</p>'
        f'<span class="body">{escape(SHORT_WHY)}</span>'
        f'<span class="small">{escape(SHORT_TOP)}</span></div>'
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


def open_window():
    """Open the Advanced window on the next run, if Advanced is on: called when the
    Advanced box is ticked and on every click on a row of the list."""
    st.session_state["window"] = True


def ways_of(worked_out, outcome, days):
    """The list's every-way results for the Advanced marks (worked_out is the export's
    ways or next_day_ways), with a wait message the first time."""
    with st.spinner(advanced_wording.WORKING_WAYS):
        return worked_out(outcome, days)


def mark(rows, ways):
    """Put the mark after the name of each row whose link depends on the comparison.
    Returns whether any row got one."""
    moved = [row for row in rows if not ways[row["id"]]["steady"]]
    for row in moved:
        row["name"] = f"{row['name']} {advanced_wording.MARK}"
    return bool(moved)


def advanced_window(export, outcome, direction, dates, picked):
    """The Advanced window (#9; his pick, Dec 7: B, a window over page 1) for the row
    open on page 1: its label every way of comparing nights, then the whole regression
    behind it. Page 1 stays as it is underneath, and the × closes the window."""
    days = RANGES[dates]
    top = advanced_wording.context(outcome, direction, dates)
    upstream = direction == "Upstream"
    name = SHORT[picked][0] if upstream else downstream_wording.ROWS[picked].title

    @st.dialog(advanced_wording.title(name), width="large")
    def window():
        """The two tables, each worked out once per export and then kept."""
        with st.spinner(advanced_wording.WORKING_TABLE):
            if upstream:
                bar = bar_of(picked)
                q = export.upstream(outcome, days)[0][bar]["terms"][picked]["q"]
                found = export.table(outcome, days, bar)
                ways = export.ways(outcome, days)[picked]
                html = advanced_wording.upstream_window(
                    top, ways, found, picked, outcome, q, COLOR
                )
            else:
                row = export.next_day_rows(outcome, days)[picked]
                has = "estimate" in row
                found = export.next_day_table(outcome, days, picked) if has else None
                q = row["estimate"]["q"] if has else None
                ways = export.next_day_ways(outcome, days)[picked]
                html = advanced_wording.next_day_window(
                    top, ways, found, picked, outcome, q, COLOR
                )
        st.html(html)

    window()


class Period(NamedTuple):
    """One of page 2's date ranges: its first and last night, how many nights it holds,
    and each sleep measure's (average, nights) there (see summary.period)."""

    start: date
    end: date
    nights: int
    averages: dict


def period_picker(i, first, last, con):
    """Period i's name, its dates and how many nights it holds. Returns the period, or
    None until both of its dates are picked: page 2 opens blank (his call, Dec 12)."""
    with st.container(horizontal=True, vertical_alignment="center", width="content"):
        st.html(f'<b class="period">{PERIODS[i]}</b>')
        dates = st.date_input(
            PERIODS[i],
            [],
            min_value=first,
            max_value=last,
            key=f"period{i + 1}-{first}-{last}",  # a new export starts blank again
            format="MM/DD/YYYY",
            required=True,
            label_visibility="collapsed",
            width=212,
            persist_state="page",
        )
        if len(dates) < 2:
            return None
        period = Period(*dates, *summary.period(con, *dates))
        st.html(f'<span class="nights">{nights(period.nights)}</span>')
    return period


def period_table(measures, periods):
    """Page 2's table: each sleep measure's average night in both periods and the
    change, in the menu's order. Returns it, and a note on each measure with a value on
    fewer nights than its periods hold."""
    measure_head, change_head, change_note = TABLE_HEADS
    heads = [f"<th>{measure_head}</th>"] + [
        f"<th>{name}<small>{escape(span(period.start, period.end))}</small></th>"
        for name, period in zip(PERIODS, periods)
    ]
    heads.append(f"<th>{change_head}<small>{change_note}</small></th>")
    rows, notes = [], []
    for outcome in measures:
        one, two = (period.averages.get(outcome) for period in periods)
        cells = [PICKER[outcome]]
        cells += [period_value(outcome, x[0]) if x else NO_NUMBER for x in (one, two)]
        cells += [period_change(outcome, one[0], two[0]) if one and two else NO_NUMBER]
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
        counts = [x[1] if x else 0 for x in (one, two)]
        if counts != [period.nights for period in periods]:
            notes.append(fewer_nights(outcome, counts))
    table = f'<table class="periods"><tr>{"".join(heads)}</tr>{"".join(rows)}</table>'
    return f"<h2>{PERIODS_TITLE}</h2>{table}", notes


def compare_page(export):
    """Page 2, Compare periods (his pick, Dec 11: Look A): two date ranges the visitor
    picks, and each sleep measure's average night in both, side by side, with the
    change. Just the numbers (his words, Dec 7: "it doesn't need to interpret
    anything"): no links, no labels and no tests of whether a gap is real."""
    count, first, last = export.summary()
    with st.container(gap=10):
        with st.container(key="periods_top", height=118, gap=12):
            with st.container(horizontal=True, gap=28):
                with st.container(width=196):  # as on page 1, so the switch stays put
                    brand_row()
                export_row(count, first, last)
            with st.container(horizontal=True, gap=34, key="pickers"):
                periods = [period_picker(i, first, last, export.con) for i in (0, 1)]
        with st.container(key="periods", height=564, vertical_alignment="distribute"):
            if None in periods:
                st.html(f'<h2>{PERIODS_TITLE}</h2><p class="pick">{PICK_PERIODS}</p>')
                return
            table, notes = period_table(export.measures(), periods)
            st.html(table)
            st.html("".join(f'<p class="small">{escape(text)}</p>' for text in notes))


def outcome_page(export):
    """Page 1, One outcome: the top card and the list on the left, box 3 on the right.
    With Advanced on, ticking it or clicking a row opens the Advanced window over page
    1."""
    opening = st.session_state.pop("window", False)
    left, right = st.columns([702, 530], gap=12)
    with left.container(gap=10):
        with st.container(key="top", height=232, gap=6):
            outcome = top_card(export)
        with st.container(key="linked", height=450, gap=4):
            direction, days, picked = linked_card(export, outcome)
    with right:
        with st.container(key="box3", height=692, gap=6):
            if picked and direction == "Upstream":
                box3(export, outcome, days, picked)
            elif picked:
                next_day_box(export, outcome, days, picked)
            elif export.summary()[0] < MIN_NIGHTS:
                st.html(short_box(export))
    if opening and picked and st.session_state.get("advanced"):
        advanced_window(export, outcome, direction, st.session_state["dates"], picked)


def main():
    """Draw the page the switch beside the logo picks: page 1 first."""
    st.set_page_config(page_title="Oura Explorer", layout="wide")
    st.html(STYLE)
    st.session_state.setdefault("page", PAGES[0])
    if st.session_state["page"] == PAGES[1]:
        compare_page(current_export())
    else:
        outcome_page(current_export())


if __name__ == "__main__":
    main()

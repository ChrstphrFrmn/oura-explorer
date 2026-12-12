"""Smoke tests: page 1 runs from top to bottom, for every sleep measure, and so does
page 2."""

import csv
import io
import json
import re
from datetime import date
from pathlib import Path

from html import escape

import pytest
from streamlit.testing.v1 import AppTest

from oura_explorer.advanced_wording import MARK, NO_RESULT, NO_TABLE
from oura_explorer.export import Export
from oura_explorer.load import folder_files
from oura_explorer.wording import HIDDEN, MEASURES, PICK_PERIODS, SHORT_HEAD, short_line

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"


def box_html(app):
    """The HTML parts of box 3 that the run drew."""
    return [
        html.proto.body for html in app.get("html") if 'class="box"' in html.proto.body
    ]


def picked(app):
    """The row the list highlights, and the title box 3 opens with."""
    row = json.loads(app.get("bidi_component")[0].proto.json)["selected"]
    return row, re.search(r'class="caps">([^<]*)<', box_html(app)[0]).group(1)


@pytest.fixture(scope="module")
def app():
    """Run app.py the way Streamlit would.

    Loading the demo export takes a few seconds (it has 1.5 million heart-rate readings
    from a watch), so the run gets more than Streamlit's default 3 seconds.
    """
    return AppTest.from_file("../app.py", default_timeout=60).run()


def test_page_opens_on_rem_with_its_first_row_in_box_3(app):
    """REM is picked first, and box 3 explains the top row: going to bed later."""
    assert not app.exception
    assert app.selectbox(key="outcome").value == "rem_min"
    assert "Later than your normal bedtime" in box_html(app)[0]


@pytest.mark.parametrize("outcome", list(MEASURES))
def test_every_sleep_measure_draws_its_page(app, outcome):
    """Picking any sleep measure redraws the page without an error."""
    app.selectbox(key="outcome").select(outcome).run()
    assert not app.exception
    assert box_html(app)


def test_box_3_opens_the_row_the_list_highlights():
    """Hours awake clicked, then Last 6 months, then Hide weak links. Hours awake stays
    picked until Hide weak links hides it, and then the first row is picked. Box 3
    opens the highlighted row every time."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["rows-rem_min"] = {"row": "hours_awake"}  # what a click leaves
    app.run()
    assert picked(app) == ("hours_awake", "Hours awake")
    app.selectbox(key="dates").select("Last 6 months").run()
    assert picked(app) == ("hours_awake", "Hours awake")
    app.checkbox(key="hide_weak").check().run()
    assert picked(app) == ("later", "Later than your normal bedtime")


def test_before_any_click_the_first_row_is_picked_in_each_date_range():
    """Downstream for REM: the first row is the daytime nap over all the data, and the
    workouts over the last 6 months."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["direction"] = "Downstream"
    app.run()
    assert picked(app) == ("napped", "Daytime nap the next day")
    app.selectbox(key="dates").select("Last 6 months").run()
    assert picked(app) == ("hard_min", "Workouts the next day")


def test_downstream_opens_on_its_most_certain_row(app):
    """Downstream for REM: box 3 opens on the row with the strongest evidence."""
    app.session_state["direction"] = "Downstream"
    app.selectbox(key="outcome").select("rem_min").run()
    assert not app.exception
    assert "Daytime nap the next day" in box_html(app)[0]


@pytest.mark.parametrize("outcome", list(MEASURES))
def test_every_sleep_measure_draws_its_downstream_list(app, outcome):
    """Downstream: picking any sleep measure redraws the list and box 3."""
    app.session_state["direction"] = "Downstream"
    app.selectbox(key="outcome").select(outcome).run()
    assert not app.exception
    assert box_html(app)


@pytest.mark.parametrize("dates", ["Last 6 months", "Last 3 months"])
@pytest.mark.parametrize("direction", ["Upstream", "Downstream"])
def test_shorter_date_ranges_draw(app, direction, dates):
    """A shorter date range redraws both lists and box 3."""
    app.session_state["direction"] = direction
    app.selectbox(key="outcome").select("rem_min")
    app.selectbox(key="dates").select(dates).run()
    assert not app.exception
    assert box_html(app)


def test_hide_weak_links_says_when_it_hid_every_row():
    """Sleep efficiency over the last 6 months has no clear link on any row."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["outcome"] = "efficiency"
    app.session_state["dates"] = "Last 6 months"
    app.session_state["hide_weak"] = True
    app.run()
    assert not app.exception
    assert HIDDEN in " ".join(html.proto.body for html in app.get("html"))


@pytest.mark.parametrize("by", ["By month", "By day of week", "By week"])
def test_every_way_to_show_the_averages_draws(app, by):
    """The top card's chart by week, month or day of week."""
    app.selectbox(key="outcome").select("wake_h")
    app.selectbox(key="show_by").select(by).run()
    assert not app.exception


def test_the_header_shows_a_logo_when_there_is_one(tmp_path, monkeypatch):
    """No assets/logo.png: the moon and the name. With one: the picture instead."""
    import app as page

    monkeypatch.setattr(page, "LOGO", tmp_path / "logo.png")
    assert page.brand_name() == "<b>Oura Explorer</b>"
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    assert page.brand_name() == (
        '<img class="logo" src="data:image/png;base64,iVBORw0KGgo=" '
        'alt="Oura Explorer">'
    )


def uploaded(since, skip=()):
    """An upload made from the demo export's nights since a date, without the files in
    skip and without the two biggest, which these tests don't need."""
    files = {}
    for name, path in folder_files(DEMO_EXPORT).items():
        if name in {"stepcount.csv", "importedheartrate.csv", *skip}:
            continue
        rows = list(csv.reader(Path(path).open(newline=""), delimiter=";"))
        day = rows[0].index("day" if "day" in rows[0] else "timestamp")
        kept = io.StringIO()
        csv.writer(kept, delimiter=";").writerows(
            [rows[0], *(row for row in rows[1:] if row[day][:10] >= since)]
        )
        files[name] = io.BytesIO(kept.getvalue().encode())
    return Export(files)


def test_a_short_upload_says_why_its_list_is_empty():
    """45 nights: the page still opens, and the list and box 3 say why nothing shows."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["uploaded"] = uploaded("2026-08-16")
    app.run()
    assert not app.exception
    page = " ".join(html.proto.body for html in app.get("html"))
    assert short_line(45) in page
    assert SHORT_HEAD in page
    assert app.button(key="demo").label == "Back to the demo"


def test_a_sleep_measure_the_upload_lacks_leaves_the_menu():
    """Sleep score was picked, and the upload has no sleep scores: the menu drops it."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["uploaded"] = uploaded("2026-05-01", skip={"dailysleep.csv"})
    app.session_state["outcome"] = "sleep_score"
    app.run()
    assert not app.exception
    assert app.selectbox(key="outcome").options == [
        "REM sleep",
        "Time asleep",
        "Deep sleep",
        "HRV",
        "Lowest heart rate",
        "Average heart rate",
        "Time to fall asleep",
        "Final wake-up time",
        "Sleep efficiency",
    ]
    assert app.selectbox(key="outcome").value == "rem_min"


@pytest.mark.parametrize("since", ["2026-09-29", "2026-09-27"])
def test_an_upload_of_one_or_three_nights_still_draws(since):
    """Only the sleep file, for one night or three: no row has a result, there's no
    bedtime bar, and the chart of averages has a single point or three."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    sleep_only = {"daytimestress.csv", "heartrate.csv", "dailysleep.csv"}
    app.session_state["uploaded"] = uploaded(since, skip=sleep_only)
    app.run()
    assert not app.exception


def advanced_html(app):
    """What the Advanced window drew, if it's open: one part with both tables."""
    return [h.proto.body for h in app.get("html") if 'class="adv"' in h.proto.body]


def list_rows(app):
    """The rows the list shows, names and marks as drawn."""
    return json.loads(app.get("bidi_component")[0].proto.json)["rows"]


def marks_match(rows, ways):
    """Whether exactly the rows whose link depends on the comparison carry the mark."""
    marked = [row["name"].endswith(MARK) for row in rows]
    return marked == [not ways[row["id"]]["steady"] for row in rows]


def test_ticking_advanced_marks_the_list_and_opens_the_window():
    """HRV over the last 6 months, Hours awake open: ticking Advanced marks the rows
    whose link depends on the comparison and opens the window on Hours awake, every
    way and then the regression. Page 1 stays drawn underneath."""
    app = AppTest.from_file("../app.py", default_timeout=180)
    app.session_state["rows-average_hrv"] = {"row": "hours_awake"}
    app.run()
    app.selectbox(key="outcome").select("average_hrv").run()
    app.selectbox(key="dates").select("Last 6 months").run()
    app.checkbox(key="advanced").check().run()
    assert not app.exception
    (window,) = advanced_html(app)
    assert "HRV · Upstream · Last 6 months" in window
    assert "Every way of comparing nights" in window
    assert "<tr class=own><td>Hours awake" in window
    assert picked(app) == ("hours_awake", "Hours awake")
    ways = Export.from_folder(DEMO_EXPORT).ways("average_hrv", 183)  # Last 6 months
    assert marks_match(list_rows(app), ways)


def test_the_window_opens_only_on_a_tick_or_a_click():
    """Once closed, the window stays shut while other things change; a click on a row
    opens it again on that row; unticking takes the marks away."""
    app = AppTest.from_file("../app.py", default_timeout=180)
    app.run()
    app.checkbox(key="advanced").check().run()
    assert advanced_html(app)
    app.selectbox(key="show_by").select("By month").run()  # neither a tick nor a click
    assert not advanced_html(app)
    app.session_state["rows-rem_min"] = {"row": "hard_min"}
    app.session_state["window"] = True  # what a click on a row leaves (open_window)
    app.run()
    (window,) = advanced_html(app)
    assert "<tr class=own><td>Workouts" in window
    app.checkbox(key="advanced").uncheck().run()
    assert not advanced_html(app)
    assert not any(MARK in row["name"] for row in list_rows(app))


def test_advanced_works_on_downstream_too():
    """On Downstream, Advanced marks the Downstream list and opens the window on its
    open row, with the sleep measure's line first (his call, Dec 7: Downstream back
    in)."""
    app = AppTest.from_file("../app.py", default_timeout=180)
    app.session_state["direction"] = "Downstream"
    app.run()
    app.checkbox(key="advanced").check().run()
    assert not app.exception
    (window,) = advanced_html(app)
    assert "REM sleep · Downstream · All your data" in window
    assert "<tr class=own><td>REM that night" in window
    assert picked(app) == ("napped", "Daytime nap the next day")
    ways = Export.from_folder(DEMO_EXPORT).next_day_ways("rem_min", None)
    assert marks_match(list_rows(app), ways)


def test_a_row_without_a_result_says_so_in_its_window():
    """The evening nap row has too few nights: its window shows every way, all without
    a result, and says there's no regression behind it."""
    app = AppTest.from_file("../app.py", default_timeout=180)
    app.session_state["direction"] = "Downstream"
    app.session_state["next-rem_min"] = {"row": "evening_nap"}
    app.session_state["advanced"] = True
    app.session_state["window"] = True
    app.run()
    assert not app.exception
    (window,) = advanced_html(app)
    assert escape(NO_TABLE) in window
    assert window.count(NO_RESULT) == 5


def page_html(app):
    """Every HTML part the run drew, as one text."""
    return " ".join(html.proto.body for html in app.get("html"))


def test_page_2_opens_blank_until_both_periods_are_picked():
    """Compare periods opens with no dates (his call, Dec 12). One period picked shows
    its nights; the table, a row for each sleep measure, waits for both."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["page"] = "Compare periods"
    app.run()
    assert not app.exception
    assert [len(picker.value) for picker in app.date_input] == [0, 0]
    assert PICK_PERIODS in page_html(app) and "<table" not in page_html(app)
    app.date_input[0].set_value((date(2026, 1, 3), date(2026, 6, 12))).run()
    assert "160 nights" in page_html(app) and "<table" not in page_html(app)
    app.date_input[1].set_value((date(2026, 6, 13), date(2026, 9, 29))).run()
    assert page_html(app).count("<tr>") == 1 + len(MEASURES)


def test_page_2_shows_his_split_with_the_change_and_the_sleep_score_note():
    """His split (Dec 11): the numbers in dec11/data/page2_numbers.csv."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["page"] = "Compare periods"
    app.run()
    app.date_input[0].set_value((date(2026, 1, 3), date(2026, 6, 12)))
    app.date_input[1].set_value((date(2026, 6, 13), date(2026, 9, 29))).run()
    assert not app.exception
    page = page_html(app)
    for row in [
        ("REM sleep", "51.4 min", "47.2 min", "−4.2 min"),
        ("Time asleep", "4.7 h", "4.9 h", "+12 min"),
        ("Final wake-up time", "12:53 AM", "1:50 AM", "+57 min"),
        ("Sleep score", "61.5", "64.4", "+2.9 points"),
        ("Sleep efficiency", "88.2%", "88.1%", "−0.1 points"),
    ]:
        assert f"<tr><td>{'</td><td>'.join(row)}</td></tr>" in page
    assert "160 nights" in page and "109 nights" in page
    assert "Sleep score: 156 and 105 nights. Oura gave no score on some nights." in page


def test_page_1_keeps_its_sleep_measure_while_page_2_is_open():
    """Going to page 2 and back keeps the sleep measure and the direction picked."""
    app = AppTest.from_file("../app.py", default_timeout=60).run()
    app.selectbox(key="outcome").select("average_hrv")
    app.session_state["direction"] = "Downstream"
    app.run()
    app.session_state["page"] = "Compare periods"
    app.run()
    assert not app.selectbox and not app.exception
    app.session_state["page"] = "One outcome"
    app.run()
    assert app.selectbox(key="outcome").value == "average_hrv"
    assert app.session_state["direction"] == "Downstream"


def test_page_2_works_on_an_upload_too():
    """A 45-night upload: page 2 opens blank on it too, and compares its nights."""
    app = AppTest.from_file("../app.py", default_timeout=60)
    app.session_state["uploaded"] = uploaded("2026-08-16")
    app.session_state["page"] = "Compare periods"
    app.run()
    assert not app.exception and PICK_PERIODS in page_html(app)
    app.date_input[0].set_value((date(2026, 8, 16), date(2026, 9, 7)))
    app.date_input[1].set_value((date(2026, 9, 8), date(2026, 9, 29))).run()
    assert not app.exception
    assert "23 nights" in page_html(app) and "22 nights" in page_html(app)

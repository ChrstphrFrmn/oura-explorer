"""Smoke tests: page 1 runs from top to bottom, for every sleep measure."""

import pytest
from streamlit.testing.v1 import AppTest

from oura_explorer.wording import MEASURES


def box_html(app):
    """The HTML parts of box 3 that the run drew."""
    return [
        html.proto.body for html in app.get("html") if 'class="box"' in html.proto.body
    ]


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
        '<img class="logo" src="data:image/png;base64,iVBORw0KGgo=" alt="Oura Explorer">'
    )

"""Tests for an export's results: worked out once, for the nights in a date range."""

from pathlib import Path

import pytest

from oura_explorer.export import Export

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"


@pytest.fixture(scope="module")
def export():
    """The demo export, read from its folder."""
    return Export.from_folder(DEMO_EXPORT)


def test_a_date_range_counts_back_from_the_last_night(export):
    """The last 92 days end on the export's last night and start after 92 days back."""
    nights, last = export.nights_in(92), export.nightly.index.max()
    assert nights.index.max() == last
    assert (last - nights.index.min()).days < 92
    assert export.nights_in(None) is export.nightly


def test_each_result_is_worked_out_once(export):
    """Asking again for the same result gives back the one already worked out."""
    assert export.next_day_rows("rem_min", 92) is export.next_day_rows("rem_min", 92)

"""One Oura export: its database, its nightly table and the results worked out from them.

The demo export is read from its folder once and shared by every visit.
"""

from functools import wraps

import pandas as pd

from oura_explorer.bars import (
    bedtime_breakdown,
    linked_bars,
    lookalikes_in,
    nightly_frame,
)
from oura_explorer.downstream import downstream
from oura_explorer.load import folder_files, load_files, night_summary


def keep(method):
    """Work a result out once for each export, and keep it with the export."""

    @wraps(method)
    def kept(self, *args):
        key = (method.__name__, *args)
        if key not in self.results:
            self.results[key] = method(self, *args)
        return self.results[key]

    return kept


class Export:
    """One export's database and nightly table, with each result worked out once."""

    def __init__(self, files):
        self.con = load_files(files)
        self.nightly = nightly_frame(self.con)
        self.results = {}

    @classmethod
    def from_folder(cls, folder):
        """The export in a folder, such as the demo export."""
        return cls(folder_files(folder))

    def summary(self):
        """The number of nights and the dates of the first and the last one."""
        return night_summary(self.con)

    def nights_in(self, days):
        """The nights in a date range: every one, or the last days days."""
        if days is None:
            return self.nightly
        last = self.nightly.index.max()
        return self.nightly[self.nightly.index > last - pd.Timedelta(days=days)]

    @keep
    def matching(self, days):
        """Which bars are look-alikes in a date range, decided from every night
        (Change 5)."""
        return lookalikes_in(self.nights_in(days), self.nightly)

    @keep
    def upstream(self, outcome, days):
        """Every Upstream bar for a sleep measure in a date range, labelled, and the
        bedtime breakdown."""
        nightly, corr = self.nights_in(days), self.matching(days)
        return (
            linked_bars(nightly, outcome, corr=corr)["bars"],
            bedtime_breakdown(nightly, outcome, corr=corr),
        )

    @keep
    def next_day_rows(self, outcome, days):
        """Every Downstream row for a sleep measure in a date range, labelled."""
        return downstream(self.nights_in(days), outcome)

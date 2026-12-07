"""One Oura export: its database, nightly table and results worked out from them.

The demo export is read from its folder once and shared by every visit. An upload is
read in memory, never written to disk, and kept only in the visit that uploaded it.
"""

import io
import zipfile
import zlib
from functools import partial, wraps
from pathlib import PurePosixPath

import duckdb
import pandas as pd

from oura_explorer import advanced
from oura_explorer.bars import (
    MAIN,
    bedtime_breakdown,
    every_way,
    linked_bars,
    lookalikes_in,
    nightly_frame,
)
from oura_explorer.downstream import downstream, next_day_every_way
from oura_explorer.load import EXPORT_FILES, folder_files, load_files, night_summary
from oura_explorer.wording import (
    MEASURES,
    NO_MEASURES,
    NO_NIGHTS,
    NO_SLEEP_FILE,
    TOO_BIG,
    TWICE,
    UNREADABLE,
)

READ = set(EXPORT_FILES.values())
# The most the files the site reads may come to once unpacked, so that an upload can't
# fill the server's memory. The demo export's come to about 95 MB.
MAX_UNPACKED = 500_000_000
# What reading a zip can raise when it isn't one, is damaged, is locked with a password,
# is packed in a way Python can't unpack, or is cut short.
ZIP_ERRORS = (
    zipfile.BadZipFile,
    zlib.error,
    RuntimeError,
    NotImplementedError,
    EOFError,
)


class NotAnExport(ValueError):
    """An upload the site can't read as an Oura export. Its message says why."""


def uploaded_files(uploads):
    """The export files the site reads, by name, from uploaded files: a zip, with them
    at its top or in a folder inside it, or the CSV files themselves. Each is a file
    object in memory.

    Every file is picked by its name before anything is read, so no other file in an
    upload is ever opened. Still before reading, two files with the same name are
    refused (one export at a time), and so are files that come to more than
    MAX_UNPACKED in all. A zip that can't be read gets its plain reason.
    """
    found = [entry for upload in uploads for entry in export_entries(upload)]
    names = [name for name, _, _ in found]
    twice = next((name for name in names if names.count(name) > 1), None)
    if twice:
        raise NotAnExport(TWICE.format(name=twice))
    if sum(size for _, size, _ in found) > MAX_UNPACKED:
        raise NotAnExport(TOO_BIG)
    return {name: io.BytesIO(read_zip(read)) for name, _, read in found}


def export_entries(upload):
    """The files the site reads in one uploaded file, found by name without reading
    them: (name, size, read), where read() gives the bytes. A zip gives the ones inside
    it, by their sizes in its list of contents; a CSV file gives itself if the site
    reads it; anything else gives nothing."""
    if not upload.name.lower().endswith(".zip"):
        wanted = upload.name in READ and upload.size
        return [(upload.name, upload.size, upload.getvalue)] if wanted else []
    archive = read_zip(partial(zipfile.ZipFile, upload))
    members = [(PurePosixPath(m.filename).name, m) for m in archive.infolist()]
    return [
        (name, member.file_size, partial(archive.read, member))
        for name, member in members
        if name in READ and member.file_size
    ]


def read_zip(step):
    """What step() gives, where step opens a zip or reads a file in one. A zip that
    can't be read gives NotAnExport with the plain reason instead of an error."""
    try:
        return step()
    except ZIP_ERRORS as error:
        raise NotAnExport(UNREADABLE) from error


def keep(method):
    """Work a result out once for each export, and keep it with the export."""

    @wraps(method)
    def kept(self, *args):
        """The result for these arguments: worked out the first time, then kept."""
        key = (method.__name__, *args)
        if key not in self.results:
            self.results[key] = method(self, *args)
        return self.results[key]

    return kept


class Export:
    """One export's database and nightly table, with each result worked out once."""

    def __init__(self, files):
        """Load the export's files (by name, each a path or a file object in memory)
        into its own database, and build its nightly table."""
        self.files = set(files)
        self.con = load_files(files)
        self.nightly = nightly_frame(self.con)
        self.results = {}

    @classmethod
    def from_folder(cls, folder):
        """The export in a folder, such as the demo export."""
        return cls(folder_files(folder))

    @classmethod
    def from_upload(cls, uploads):
        """The export in uploaded files. Raises NotAnExport when it can't be read."""
        files = uploaded_files(uploads)
        if "sleepmodel.csv" not in files:
            raise NotAnExport(NO_SLEEP_FILE)
        try:
            export = cls(files)
        except duckdb.Error as error:
            raise NotAnExport(UNREADABLE) from error
        if export.nightly.empty:
            raise NotAnExport(NO_NIGHTS)
        if not export.measures():
            raise NotAnExport(NO_MEASURES)
        return export

    def summary(self):
        """The number of nights and the dates of the first and the last one."""
        return night_summary(self.con)

    def measures(self):
        """The sleep measures the page can show: each needs a value on at least one
        night, and two different values once it has values on two or more. One that's
        the same every night has nothing to compare."""
        return [
            name
            for name in MEASURES
            if self.nightly[name].nunique() > 1 or self.nightly[name].count() == 1
        ]

    def nights_in(self, days):
        """The nights in a date range: every one, or the last days days."""
        if days is None:
            return self.nightly
        last = self.nightly.index.max()
        return self.nightly[self.nightly.index > last - pd.Timedelta(days=days)]

    @keep
    def matching(self, days):
        """Which bars are look-alikes in a date range, decided once from every night, so
        a shorter range can't flip a pair near the cutoff."""
        return lookalikes_in(self.nights_in(days), self.nightly)

    @keep
    def upstream(self, outcome, days):
        """Every Upstream bar for a sleep measure in a date range, labelled, and the
        bedtime breakdown."""
        nightly, corr = self.nights_in(days), self.matching(days)
        return (
            linked_bars(nightly, outcome, corr=corr),
            bedtime_breakdown(nightly, outcome, corr=corr),
        )

    @keep
    def next_day_rows(self, outcome, days):
        """Every Downstream row for a sleep measure in a date range, labelled."""
        return downstream(self.nights_in(days), outcome)

    @keep
    def ways(self, outcome, days):
        """For the Advanced view: every Upstream bar in a date range worked out every
        way of comparing nights, with whether each link holds."""
        nightly, corr = self.nights_in(days), self.matching(days)
        page = {MAIN: self.upstream(outcome, days)[0]}
        return every_way(nightly, outcome, corr, page)

    @keep
    def table(self, outcome, days, bar):
        """For the Advanced view: the whole regression behind an Upstream bar."""
        corr = self.matching(days)
        return advanced.bar_table(self.nights_in(days), outcome, bar, corr)

    @keep
    def next_day_ways(self, outcome, days):
        """For the Advanced view: every Downstream row in a date range worked out every
        way of comparing nights, with whether each link holds."""
        page = {MAIN: self.next_day_rows(outcome, days)}
        return next_day_every_way(self.nights_in(days), outcome, page)

    @keep
    def next_day_table(self, outcome, days, column):
        """For the Advanced view: the whole regression behind a Downstream row."""
        return advanced.next_day_table(self.nights_in(days), outcome, column)

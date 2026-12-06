"""Tests for an export: an upload read in memory, from a zip or the CSV files, what
can't be read, and the results worked out from it."""

import csv
import gzip
import io
import re
import zipfile
from functools import partial
from pathlib import Path

import pandas as pd
import pytest

from oura_explorer import export as export_module
from oura_explorer.export import Export, NotAnExport, uploaded_files
from oura_explorer.load import folder_files
from oura_explorer.wording import (
    NO_MEASURES,
    NO_NIGHTS,
    NO_SLEEP_FILE,
    TOO_BIG,
    TWICE,
    UNREADABLE,
)

DEMO_EXPORT = Path(__file__).parent.parent / "demo-data"


class Upload(io.BytesIO):
    """An uploaded file, as Streamlit hands it over: bytes with a name and a size."""

    def __init__(self, name, data):
        """The file's bytes, with its name and its size."""
        super().__init__(data)
        self.name, self.size = name, len(data)


class Unread:
    """An uploaded file with a name and a size that fails the test if anything reads it:
    every other method it has fails when it's called."""

    def __init__(self, name, size=100):
        """A file with this name and size, and nothing in it to read."""
        self.name, self.size = name, size

    def __getattr__(self, method):
        """Any method it doesn't have: one that fails the test when it's called."""
        return partial(self.fail, method)

    def fail(self, method, *args):
        """Fail the test: something called a method that reads the file."""
        raise AssertionError(f"{self.name} was read ({method})")


def demo_bytes():
    """The demo export's files the site reads, by name, unpacked."""
    files = {}
    for name, path in folder_files(DEMO_EXPORT).items():
        data = Path(path).read_bytes()
        files[name] = gzip.decompress(data) if path.endswith(".gz") else data
    return files


def zipped(files, folder="oura_export/"):
    """An uploaded zip holding files, in a folder as Oura's own export does."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(folder + name, data)
    return Upload("oura-export.zip", buffer.getvalue())


@pytest.fixture(scope="module")
def demo():
    """The demo export's files, unpacked, and the demo export read from its folder."""
    return demo_bytes(), Export.from_folder(DEMO_EXPORT)


def test_a_zip_gives_the_same_nights_as_the_demo_folder(demo):
    """Read in memory from a zip, the demo export gives exactly the demo's nights."""
    files, from_folder = demo
    from_zip = Export.from_upload([zipped(files)])
    pd.testing.assert_frame_equal(from_zip.nightly, from_folder.nightly)
    assert from_zip.files == set(files)


def test_the_csv_files_work_too(demo):
    """The CSV files themselves, uploaded together, give the same nights as the zip."""
    files, from_folder = demo
    from_csvs = Export.from_upload([Upload(name, data) for name, data in files.items()])
    pd.testing.assert_frame_equal(from_csvs.nightly, from_folder.nightly)


def test_only_the_files_the_site_reads_are_taken():
    """Tags, notes and anything else in the zip are left where they are."""
    upload = zipped(
        {
            "sleepmodel.csv": b"id;day\n",
            "tag.csv": b"secret",
            "note.csv": b"secret",
            "__MACOSX/._sleepmodel.csv": b"junk",
        }
    )
    assert set(uploaded_files([upload])) == {"sleepmodel.csv"}


def test_a_zip_too_big_once_unpacked_is_refused(monkeypatch):
    """The sizes are checked before anything is unpacked."""
    monkeypatch.setattr(export_module, "MAX_UNPACKED", 10)
    with pytest.raises(NotAnExport, match=re.escape(TOO_BIG)):
        uploaded_files([zipped({"sleepmodel.csv": b"x" * 11})])


@pytest.mark.parametrize(
    "upload, why",
    [
        (Upload("photo.zip", b"not a zip"), UNREADABLE),
        (zipped({"workout.csv": b"id;day\n1;2026-01-01\n"}), NO_SLEEP_FILE),
        (
            Upload("sleepmodel.csv", b"id,day,type\n1,2026-01-01,long_sleep\n"),
            UNREADABLE,
        ),
        (zipped({"sleepmodel.csv": b"id;day;type\n"}), UNREADABLE),
    ],
)
def test_what_isnt_an_oura_export_says_why(upload, why):
    """No sleep file, or one the site can't read, gives a plain reason."""
    with pytest.raises(NotAnExport, match=re.escape(why)):
        Export.from_upload([upload])


def test_a_file_the_site_doesnt_read_is_never_opened():
    """A loose note or tag file is passed over by its name alone."""
    assert uploaded_files([Unread("note.csv"), Unread("tag.csv")]) == {}


def test_the_size_limit_counts_every_file_before_reading_any(monkeypatch):
    """Two files under the limit alone but over it together are refused unread."""
    monkeypatch.setattr(export_module, "MAX_UNPACKED", 10)
    with pytest.raises(NotAnExport, match=re.escape(TOO_BIG)):
        uploaded_files([Unread("sleepmodel.csv", 6), Unread("heartrate.csv", 6)])


SMALL = {"sleepmodel.csv": b"id;day\n", "heartrate.csv": b"timestamp;bpm\n"}


@pytest.mark.parametrize(
    "uploads",
    [
        [zipped({"a/sleepmodel.csv": b"id;day\n", "b/sleepmodel.csv": b"id;day\n"})],
        [zipped(SMALL), zipped(SMALL)],
        [zipped(SMALL), *(Upload(name, data) for name, data in SMALL.items())],
    ],
    ids=["two in one zip", "two zips", "a zip and its CSV files"],
)
def test_two_files_with_the_same_name_are_refused(uploads):
    """One export at a time: a second file with a name already taken is refused."""
    with pytest.raises(
        NotAnExport, match=re.escape(TWICE.format(name="sleepmodel.csv"))
    ):
        uploaded_files(uploads)


# A sleep file that doesn't pack down to almost nothing, so a zip of it has real
# packed data to damage.
NUMBERS = "".join(f"{i};{i * 7919 % 10007}\n" for i in range(3000)).encode()


def damaged(data):
    """The zip with part of its packed data overwritten."""
    broken = bytearray(data)
    broken[100:140] = bytes(40)
    return bytes(broken)


def locked(data):
    """The zip marked as locked with a password, the way a password-protected zip is."""
    marked = bytearray(data)
    for header, flags in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        marked[marked.find(header) + flags] |= 1
    return bytes(marked)


@pytest.mark.parametrize("spoil", [damaged, locked])
def test_a_zip_that_cant_be_read_says_so(spoil):
    """A damaged zip, or one locked with a password, gets the plain reason."""
    data = spoil(zipped({"sleepmodel.csv": NUMBERS}).getvalue())
    with pytest.raises(NotAnExport, match=re.escape(UNREADABLE)):
        Export.from_upload([Upload("oura-export.zip", data)])


def test_a_sleep_file_with_no_nights_says_so(demo):
    """A sleep file with its columns but no rows has no nights to show."""
    files, _ = demo
    header = files["sleepmodel.csv"].split(b"\n")[0] + b"\n"
    with pytest.raises(NotAnExport, match=re.escape(NO_NIGHTS)):
        Export.from_upload([zipped({"sleepmodel.csv": header})])


def test_a_missing_file_leaves_out_only_what_needs_it(demo):
    """Without the sleep score file, the export has every sleep measure but that one."""
    files, from_folder = demo
    without = {name: data for name, data in files.items() if name != "dailysleep.csv"}
    export = Export.from_upload([zipped(without)])
    assert export.measures() == [
        m for m in from_folder.measures() if m != "sleep_score"
    ]


def with_rem(sleep_file, seconds):
    """The sleep file with every period's REM set to the same number of seconds."""
    rows = list(csv.DictReader(io.StringIO(sleep_file.decode()), delimiter=";"))
    out = io.StringIO()
    writer = csv.DictWriter(out, rows[0].keys(), delimiter=";", lineterminator="\n")
    writer.writeheader()
    writer.writerows([row | {"rem_sleep_duration": seconds} for row in rows])
    return out.getvalue().encode()


def test_a_sleep_measure_that_never_changes_leaves_the_menu(demo):
    """No REM on any night leaves nothing to compare, so the menu drops it."""
    files, from_folder = demo
    flat = files | {"sleepmodel.csv": with_rem(files["sleepmodel.csv"], "0")}
    export = Export.from_upload([zipped(flat)])
    assert export.measures() == [m for m in from_folder.measures() if m != "rem_min"]


# Two nights the same in every way: no sleep measure changes.
SAME_TWO_NIGHTS = """\
id;day;type;bedtime_start;bedtime_end;time_in_bed;total_sleep_duration;\
rem_sleep_duration;deep_sleep_duration;latency;efficiency;average_hrv;\
average_heart_rate;lowest_heart_rate
a;2026-01-03;long_sleep;2026-01-02T22:00:00.000-06:00;2026-01-03T06:00:00.000-06:00;\
28800;25200;5400;3600;600;88;40;60;50
b;2026-01-04;long_sleep;2026-01-03T22:00:00.000-06:00;2026-01-04T06:00:00.000-06:00;\
28800;25200;5400;3600;600;88;40;60;50
"""


def test_an_export_with_no_sleep_measure_that_changes_says_so():
    """Nothing to compare on any sleep measure: a plain reason instead of a page."""
    with pytest.raises(NotAnExport, match=re.escape(NO_MEASURES)):
        Export.from_upload([zipped({"sleepmodel.csv": SAME_TWO_NIGHTS.encode()})])


def test_a_date_range_counts_back_from_the_last_night(demo):
    """The last 92 days end on the export's last night and start after 92 days back."""
    _, export = demo
    nights, last = export.nights_in(92), export.nightly.index.max()
    assert nights.index.max() == last
    assert (last - nights.index.min()).days < 92
    assert export.nights_in(None) is export.nightly


def test_each_result_is_worked_out_once(demo):
    """Asking again for the same result gives back the one already worked out."""
    _, export = demo
    assert export.next_day_rows("rem_min", 92) is export.next_day_rows("rem_min", 92)

"""Load an Oura export into a DuckDB database that lives only for this visit.

The SQL is in the sql/ folder next to this file, one file per table. Each export file
is read here, every column as text, into a view called raw that its SQL reads from.
"""

from importlib.resources import files
from pathlib import Path

import duckdb

SQL = files(__package__) / "sql"
EXPORT_FILES = {
    "sleep_periods": "sleepmodel.csv",
    "readings": "daytimestress.csv",
    "heart_rate": "heartrate.csv",
    "steps": "stepcount.csv",
    "daily_sleep": "dailysleep.csv",
    "imported_heart_rate": "importedheartrate.csv",
}
BUILT_TABLES = [
    "nights",
    "naps",
    "night_times",
    "awake_readings",
    "hard_readings",
    "day_factors",
    "before_bed",
    "nightly",
    "measures",
]


def sql(name):
    """Return the text of one file in the sql/ folder, given its name without .sql."""
    return (SQL / f"{name}.sql").read_text()


def folder_files(folder):
    """The export files the site reads that are in folder, by name, with their paths."""
    files = {name: export_file(folder, name) for name in EXPORT_FILES.values()}
    return {name: str(path) for name, path in files.items() if path}


def export_file(folder, name):
    """Return the path of an export file, or of its gzipped copy, if it has any content.

    The demo export keeps its large imported heart-rate file gzipped.
    """
    for path in (Path(folder) / name, Path(folder) / f"{name}.gz"):
        if path.is_file() and path.stat().st_size > 0:
            return path
    return None


def load_export(folder):
    """Load the Oura export in folder into a new in-memory DuckDB database."""
    return load_files(folder_files(folder))


def load_files(files):
    """Load an Oura export's files into a new in-memory DuckDB database.

    files maps the name of each export file the site reads to its path or to a file
    object holding it, so an upload is read without touching the disk. Reads the files
    into tables, then builds the nights, the naps and, from them, the nightly table: one
    row per night with the sleep measures and factors. A missing file gives an empty
    table. Returns the open connection.
    """
    con = duckdb.connect()
    con.execute(sql("schema"))
    for table, name in EXPORT_FILES.items():
        if name in files:
            raw = con.read_csv(files[name], sep=";", header=True, all_varchar=True)
            raw.create_view("raw")
            con.execute(sql(table))
    con.execute("DROP VIEW IF EXISTS raw")
    for table in BUILT_TABLES:
        con.execute(sql(table))
    return con


def night_summary(con):
    """Return the number of nights and the dates of the first and the last one."""
    query = "SELECT count(*), min(night), max(night) FROM nights"
    return con.cursor().execute(query).fetchone()

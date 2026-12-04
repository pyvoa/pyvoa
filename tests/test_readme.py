"""Consistency between README.md and the catalogue it advertises.

The table of supported databases is the list a user reads before installing
anything, and the manuscript takes its database count from it. Both drift the
moment a JSON descriptor is added or removed.

These tests read files only — no import of the heavy stack, no network — so
they run in the default offline job.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DATADIR = ROOT / "pyvoa" / "data"

READ_FROM = {"archive and live", "archive and live (live recommended)", "archive only",
             "live only"}


@pytest.fixture(scope="module")
def readme() -> str:
    return README.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def columns(readme: str) -> list[str]:
    """Return the names of the database table's columns after 'Key'."""
    m = re.search(r"^\|\s*Key\s*\|(.*)\|\s*$", readme, re.MULTILINE)
    assert m, "no header line '| Key | ...' in README.md"
    return [c.strip() for c in m.group(1).split("|")]


@pytest.fixture(scope="module")
def rows(readme: str) -> dict[str, list[str]]:
    """Return the database table, as {key: its cells after the key, 'read from' last}."""
    found = {}
    for line in readme.splitlines():
        m = re.match(r"^\|\s*`([^`]+)`\s*\|(.*)\|\s*$", line)
        if m:
            found[m.group(1)] = [c.strip() for c in m.group(2).split("|")]
    assert found, "no database table found in README.md"
    return found


def test_table_lists_every_shipped_database(rows: dict[str, list[str]]) -> None:
    shipped = {p.stem for p in DATADIR.glob("*.json")}
    assert set(rows) == shipped, (
        f"only in README: {sorted(set(rows) - shipped)}; "
        f"only in pyvoa/data/: {sorted(shipped - set(rows))}"
    )


def test_announced_count_matches_the_table(readme: str, rows: dict) -> None:
    m = re.search(
        r"(\d+)\s+databases are shipped with pyvoa|pyvoa includes\s+(\d+)\s+databases",
        readme,
    )
    assert m, "README no longer announces how many databases ship"
    announced = int(m.group(1) or m.group(2))
    assert announced == len(rows), (
        f"README announces {announced} databases and tables {len(rows)}"
    )


def test_every_row_says_where_the_data_are_read_from(rows: dict[str, list[str]]) -> None:
    wrong = {db: cells[-1] for db, cells in rows.items() if cells[-1] not in READ_FROM}
    assert not wrong, f"unknown 'read from' value: {wrong}, expected one of {READ_FROM}"


@pytest.mark.parametrize("column, key", [
    ("Disease", "disease"), ("Provider", "provider"), ("Licence", "licence")])
def test_disease_provider_and_licence_are_those_of_the_descriptor(
    rows: dict[str, list[str]], columns: list[str], column: str, key: str,
) -> None:
    """The descriptor is the source of all three: listwhom(detailed=True) reads them there.

    Every descriptor declares them, so that the catalogue is known offline
    (reviewers 2 and 4, points 2 and 10, of the SoftwareX revision).
    """
    at = columns.index(column)
    for path in sorted(DATADIR.glob("*.json")):
        with open(path, encoding="utf-8") as handle:
            meta = json.load(handle)
        assert meta.get(key), f"{path.name} declares no {key!r}"
        assert rows[path.stem][at] == meta[key], (
            f"{path.name}: {key} {meta[key]!r}, README {rows[path.stem][at]!r}"
        )


def test_databases_with_no_mirror_are_marked_live_only(
    rows: dict[str, list[str]],
) -> None:
    """A descriptor whose urldata is not a Zenodo file has nothing archived.

    That half of the column is derivable, so it is checked rather than trusted;
    'archive only' is not, since it depends on an upstream server being gone.
    """
    for path in sorted(DATADIR.glob("*.json")):
        with open(path, encoding="utf-8") as handle:
            datasets = json.load(handle)["datasets"]
        mirrored = all("zenodo.org" in d["urldata"] for d in datasets)
        announced = rows[path.stem][-1]
        if not mirrored:
            assert announced == "live only", (
                f"{path.name} has no Zenodo mirror but README says {announced!r}"
            )
        else:
            assert announced != "live only", (
                f"{path.name} is mirrored on Zenodo but README says 'live only'"
            )


def test_databases_whose_live_source_is_gone_are_marked_archive_only(
    rows: dict[str, list[str]],
) -> None:
    """A descriptor with a dataset marked 'archiveonly' cannot be read live in full."""
    for path in sorted(DATADIR.glob("*.json")):
        with open(path, encoding="utf-8") as handle:
            datasets = json.load(handle)["datasets"]
        gone = any(d.get("archiveonly") for d in datasets)
        announced = rows[path.stem][-1]
        assert gone == (announced == "archive only"), (
            f"{path.name}: README says {announced!r}, "
            f"but {'a' if gone else 'no'} dataset is marked archiveonly"
        )


def test_the_contributing_guide_lists_every_key_of_the_descriptors() -> None:
    """Every key a shipped descriptor uses is in the reference of CONTRIBUTING.md.

    The guide is where a contributor learns the keys (reviewer 4, point 5, of
    the SoftwareX revision): a key added to a descriptor must be added there.
    """
    guide = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| \*{0,2}`([a-z0-9_]+)`", guide, re.MULTILINE))
    used = set()
    for path in sorted(DATADIR.glob("*.json")):
        with open(path, encoding="utf-8") as handle:
            meta = json.load(handle)
        used |= set(meta) | set(meta["geoinfo"])
        for dataset in meta["datasets"]:
            used |= set(dataset)
            for column in dataset["columns"]:
                used |= set(column)
    assert not used - listed, f"keys missing from CONTRIBUTING.md: {sorted(used - listed)}"

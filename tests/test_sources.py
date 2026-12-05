"""Every shipped database, against a direct read of the files it is parsed from.

The parser is checked here against a second reader of the same files, written
independently of it: ``read_raw`` takes the cached payload a database reads
and applies the rules of its JSON description (separator, selections, drop,
replace, melt, splitwhere, cumulative) with plain pandas. Three checks follow,
per database:

* dates: the raw date strings parse as the parser parses them, with no NaT,
  and none of them is a day-first date read month-first — the govcy defect;
* totals: summed over every location, each variable equals the raw file
  date by date. Summing over locations keeps the check free of the
  geographic name resolution;
* get: the last value ``get()`` hands out for each location is the last
  value of the parsed database.

Some sources ship rows that pyvoa leaves out on purpose — a national total
among the regions, a cruise ship among the countries. ``LEFT_OUT`` names them,
database by database, and the raw read drops them before the totals are
compared, so that the comparison stays exact. A location that stops resolving
shows up as a new gap rather than hiding behind a tolerance.

These tests parse all the databases, which downloads their payloads and takes
a few minutes: they are marked ``network`` and run in the scheduled job.

With the environment variable ``PYVOA_SOURCES_LIVE=1`` the module runs in
live mode: each database is read from its provider (its archive when the
provider's file is gone, ``archiveonly``), so that a change of format
upstream shows here before a user meets it. The weekly job runs it so.

What the comparisons covered is written once the module has run: as JSON to
the file the environment variable ``PYVOA_SOURCES_REPORT`` names, and as a
table to the summary of a GitHub job. Per database: the variables and the
period compared, how many date totals and last values were compared and the
largest relative gap found in each, the rows left out on purpose, the rows
that give no place and the records given twice that ``keeplast`` gathered.
"""

from __future__ import annotations

import datetime
import functools
import json
import os
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.network

DATADIR = Path(__file__).resolve().parents[1] / "pyvoa" / "data"
DATABASES = sorted(p.stem for p in DATADIR.glob("*.json"))
RTOL = 1e-6

# what the comparisons covered, database by database (action A2.1 of the
# SoftwareX revision), and the rows 'keeplast' gathered, by dataset
REPORT = {}
GATHERED = {}

# the locations of a source that pyvoa leaves out, as the raw file spells them
LEFT_OUT = {
    # a national row shipped among the states, and cases with no state
    "covid19india": {"India", "State Unassigned"},
    # a national row, which holds most deaths (on 2022-05-16 it is the
    # opposite of the regions' sum, a slip of the source), Mount Athos, a
    # cruise ship and the points of entry
    "imed": {"ΕΛΛΑΔΑ", "ΑΥΤΟΒΟΥΛΩΣ", "ΚΡΟΥΑΖΙΕΡΟΠΛΟΙΟ", "ΠΥΛΕΣ ΕΙΣΟΔΟΥ"},
    # entities that are not countries
    "jhu": {"Antarctica", "Diamond Princess", "MS Zaandam",
            "Summer Olympics 2020", "Winter Olympics 2022"},
    # the two cruise ships listed among the states
    "jhu-usa": {"Diamond Princess", "Grand Princess"},
}


# the columns of a source whose rows, several for one place and one date, the
# parser sums into that place: anything else given twice is one record given
# twice, which the descriptor's 'keeplast' must settle (audit of November 2026)
SUMMED = {
    "dgs": ["concelho"],                    # municipalities, summed by district
    "europa": ["Region"],                   # regions, summed by country
    "jhu": ["Province/State"],              # provinces and territories
    "jhu-usa": ["Admin2"],                  # counties, summed by state
    "sciensano": ["AGEGROUP", "SEX"],       # age and sex classes, no total row
}


def _metadata(db):
    """Return the JSON description of a shipped database."""
    with open(DATADIR / f"{db}.json", encoding="utf-8") as handle:
        return json.load(handle)


# the place names each database had pycountry guess while it loaded
GUESSED = {}


@functools.cache
def _parsed(db):
    """Return the parsed database, selecting it once for the whole module.

    Every name pycountry's fuzzy search resolves meanwhile is recorded in
    ``GUESSED``.
    """
    import pycountry

    import pyvoa.front as pf

    guessed, fuzzy = [], pycountry.countries.search_fuzzy

    def recorded(query):
        found = fuzzy(query)
        guessed.append((query, [c.name for c in found]))
        return found

    pycountry.countries.search_fuzzy = recorded
    try:
        pf.setwhom(db)
    finally:
        pycountry.countries.search_fuzzy = fuzzy
    GUESSED[db] = guessed
    return pf.getdatabase()


def _is_week(dataset):
    """Tell whether a dataset is indexed by week rather than by day."""
    return any(c.get("alias") in ("semaine", "week") for c in dataset["columns"])


def _parse_dates(dates, dataset):
    """Parse date strings as jsondb_parser does."""
    from pyvoa.tools import week_to_date

    dates = pd.Series(dates)
    if _is_week(dataset):
        return pd.to_datetime(pd.Series([week_to_date(i) for i in dates]),
                              errors="coerce")
    return pd.to_datetime(dates, errors="coerce",
                          format=dataset.get("dateformat", "mixed"))


def read_source(dataset):
    """Read the rows of one dataset as its source gives them, all strings.

    Applies only what picks the rows out of the file: 'drop', 'selections'
    and 'keeplast', which gathers the rows the source gives for one place, one
    date and one value of its columns into one, each column keeping the last
    value given. Every column of the file is kept.

    Parameters
    ----------
    dataset : dict
        one entry of the 'datasets' list of the JSON description.

    Returns
    -------
    tuple
        the frame, and the dict from the file's column names to pyvoa's.
    """
    from pyvoa.tools import get_live_mode, get_local_from_url

    url = dataset["urldata"]
    live = get_live_mode() or "zenodo.org" not in url
    if get_live_mode() and dataset.get("urlparent") and not dataset.get("archiveonly"):
        url = dataset["urlparent"]
    names = dataset.get("names")
    raw = pd.read_csv(get_local_from_url(url, 10000, live=live),
                      sep=dataset.get("separator", ";"), dtype=str,
                      keep_default_na=False, na_values=dataset.get("na_values", ""),
                      header=0 if names is None else None, names=names,
                      low_memory=False, comment="#")
    alias = {c.get("alias", c["name"]): c["name"] for c in dataset["columns"]}

    for key, val in dataset.get("drop", {}).items():
        if key in raw.columns:
            for i in (val if isinstance(val, list) else [val]):
                raw = raw.dropna(subset=[key])
                raw = raw[~raw[key].str.startswith(i)]
    for key, val in dataset.get("selections", {}).items():
        # the json may give the value as a number, the raw read is all strings
        raw = raw.loc[raw[key] == str(val)]
    if "keeplast" in dataset:
        keys = [a for a, n in alias.items() if n in ("where", "date") and a in raw.columns]
        record = keys + list(dataset["keeplast"])
        again = raw.duplicated(subset=record, keep=False) & raw[keys].notna().all(axis=1)
        if again.any():
            last = (raw.loc[again].groupby(record, sort=False, dropna=False)
                    .last().reset_index())
            GATHERED[dataset["urldata"]] = int(again.sum()) - len(last)
            raw = pd.concat([raw.loc[~again], last], ignore_index=True)
    return raw, alias


def read_raw(dataset, metadata):
    """Read one dataset as a long frame date / where / variables, without the parser.

    Parameters
    ----------
    dataset : dict
        one entry of the 'datasets' list of the JSON description.
    metadata : dict
        the whole JSON description, for its 'replace' and 'geoinfo' keys.

    Returns
    -------
    tuple
        the frame, all strings, and a dict telling for each variable whether
        the JSON asks for it to be cumulated.
    """
    raw, alias = read_source(dataset)
    cols = dataset["columns"]
    replace = {k: (np.nan if v == "np.nan" else v)
               for k, v in metadata.get("replace", {}).items()}
    if replace:
        # the parser reads numbers as numbers, so a rule such as spf's
        # '987' -> '980' only ever touches a location code or a date string
        # there; this read is all strings, so restrict the renaming rules to
        # those two columns, and apply the blanking ones everywhere
        keyed = [a for a, n in alias.items()
                 if n in ("where", "date") and a in raw.columns]
        blank = {k: v for k, v in replace.items() if pd.isna(v)}
        rename = {k: v for k, v in replace.items() if not pd.isna(v)}
        if blank:
            raw = raw.replace(blank)
        if rename and keyed:
            raw[keyed] = raw[keyed].replace(rename)

    if "namedata" in dataset:
        value = dataset.get("renamedata", dataset["namedata"])
        raw = raw.rename(columns=alias)
        if dataset.get("dropcolumns"):
            raw = raw.drop(columns=dataset["dropcolumns"])
        if "var_name" in dataset:
            if "11000" in raw.columns:
                # rki ships Berlin (11000) and its twelve districts, which
                # add up to it exactly: counting both would count Berlin twice
                raw = raw.drop(columns=[str(c) for c in range(11001, 11013)
                                        if str(c) in raw.columns])
            raw = raw.melt(id_vars="date", var_name="where", value_name=value)
        else:
            raw = raw.melt(id_vars="where", var_name="date", value_name=value)
        variables = {value: False}
    else:
        raw = raw[[a for a in alias if a in raw.columns]].rename(columns=alias)
        variables = {c["name"]: bool(c.get("cumulative")) for c in cols
                     if c["name"] not in ("date", "where")}
        if "where" not in raw.columns:
            raw["where"] = metadata["geoinfo"]["iso3"]
    if "splitwhere" in dataset:
        sw = dataset["splitwhere"]
        raw["where"] = (raw["where"].astype(str).str.split(sw.get("separator", ","))
                        .str[sw.get("keep", -1)].str.strip())
    into = {s: t for t, sources in metadata.get("merge", {}).items() for s in sources}
    if into and raw["where"].isin(into).any():
        intensive = {c["name"] for c in cols if c.get("intensive")}
        raw = merge_raw(raw, into, intensive, dataset)
    return raw, variables


def merge_raw(raw, into, intensive, dataset):
    """Fold the merged locations into their country, as the 'merge' key asks.

    Each part's running totals ('tot_', 'total_') are carried forward over the
    dates its country has, since the parts do not report on the same days; then
    counts are summed, and an intensive column, a rate per inhabitant, is
    averaged over the merged rows that have a value, weighted by population.
    """
    from pyvoa.geo import GeoInfo

    codes = sorted(set(into) | set(into.values()))
    pop = GeoInfo().add_field(input=pd.DataFrame({"where": codes}),
                              field="population", geofield="where")
    pop = dict(zip(pop["where"], pop["population"]))
    touched = raw["where"].isin(codes)
    part = raw[touched].rename(columns={"where": "part"})
    part["where"] = part["part"].replace(into)
    part["day"] = _parse_dates(part["date"].to_numpy(), dataset).to_numpy()
    values = [c for c in part.columns if c not in ("where", "date", "part", "day")]
    for v in values:
        part[v] = pd.to_numeric(part[v].astype(str).str.replace(",", ".", regex=False),
                                errors="coerce")
    running = [v for v in values if v.startswith(("tot_", "total_")) and v not in intensive]
    rows = []
    for where, country in part.dropna(subset=["day"]).groupby("where"):
        country = country.groupby(["day", "part"])[values].sum(min_count=1)
        full = pd.MultiIndex.from_product(
            [sorted(country.index.get_level_values("day").unique()),
             country.index.get_level_values("part").unique()], names=["day", "part"])
        country = country.reindex(full)
        country[running] = country[running].groupby(level="part").ffill()
        country = country.reset_index()
        country["w"] = country["part"].map(pop).astype(float)
        for day, group in country.groupby("day"):
            row = {"where": where, "date": day.strftime("%Y-%m-%d")}
            several = (group["part"] != where).any()
            for v in values:
                ok = group[v].notna() & group["w"].notna()
                if v in intensive and several:
                    row[v] = ((group[v][ok] * group["w"][ok]).sum() / group["w"][ok].sum()
                              if ok.any() else np.nan)
                else:
                    row[v] = group[v].sum(min_count=1)
            rows.append(row)
    return pd.concat([raw[~touched], pd.DataFrame(rows)], ignore_index=True)


def raw_totals(raw, variables, dataset):
    """Return, for each date, the sum over every location of the raw file.

    Increments are cumulated where the JSON says so, and a running total is
    carried over the dates a sparse source has no row for, as the parsed
    database does.
    """
    raw = raw.copy()
    raw["date"] = _parse_dates(raw["date"], dataset).dt.normalize()
    if raw["date"].dt.tz is not None:
        # rki stamps its dates in UTC, the parsed database is tz-naive
        raw["date"] = raw["date"].dt.tz_localize(None)
    raw = raw.dropna(subset=["date"])
    for v in variables:
        raw[v] = pd.to_numeric(raw[v].astype(str).str.replace(",", ".", regex=False),
                               errors="coerce")
    raw = raw.groupby(["where", "date"])[list(variables)].sum(min_count=1).reset_index()
    raw = raw.sort_values(["where", "date"])
    cumulated = [v for v, cum in variables.items() if cum]
    if cumulated:
        raw[cumulated] = raw.groupby("where")[cumulated].cumsum()
        alldates = np.sort(raw["date"].unique())
        full = (raw.set_index(["where", "date"])[cumulated].unstack("where")
                .reindex(alldates).ffill())
        full = full.stack("where", future_stack=True).reset_index()
        raw = raw.drop(columns=cumulated).merge(full, on=["date", "where"], how="right")
    return raw.groupby("date")[list(variables)].sum(min_count=1)


def _entry(db):
    """Return the record of what the comparisons of ``db`` covered."""
    return REPORT.setdefault(db, {
        "variables": [], "first": None, "last": None,
        "totals": 0, "totals_gap": 0.0, "last_values": 0, "last_values_gap": 0.0,
        "rows": 0, "left_out": 0, "no_place": 0, "gathered": 0})


def _relative_gap(a, b):
    """Return the largest relative difference of two aligned series, 0 where both are 0."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    scale = np.maximum(np.abs(a), np.abs(b))
    gap = np.divide(np.abs(a - b), scale, out=np.zeros_like(scale), where=scale > 0)
    return float(gap.max()) if gap.size else 0.0


def report_markdown(report, run):
    """Return the record of the comparisons as a Markdown table.

    Parameters
    ----------
    report : dict
        ``REPORT``, or the union of several runs' ``databases``.
    run : dict
        the version of pyvoa, the mode and the tolerance of the run.

    Returns
    -------
    str
        a heading, the table, one row per database and a total.
    """
    def gap(x):
        return "0" if x == 0 else f"{x:.1e}"

    title = (f"### Agreement with the sources (pyvoa {run['pyvoa']}, {run['mode']} "
             f"data, relative tolerance {run['rtol']:g})")
    head = ("| Database | Variables | Period | Date totals compared | Largest gap "
            "| Last values compared | Largest gap | Rows | Left out on purpose "
            "| Without a place | Given twice, gathered |")
    lines = [title, "", head, "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    total = dict.fromkeys(("variables", "totals", "last_values", "rows",
                           "left_out", "no_place", "gathered"), 0)
    worst = {"totals_gap": 0.0, "last_values_gap": 0.0}
    for db in sorted(report):
        e = report[db]
        lines.append(
            f"| `{db}` | {len(e['variables'])} | {e['first'] or ''} – {e['last'] or ''} "
            f"| {e['totals']:,} | {gap(e['totals_gap'])} | {e['last_values']:,} "
            f"| {gap(e['last_values_gap'])} | {e['rows']:,} | {e['left_out']:,} "
            f"| {e['no_place']:,} | {e['gathered']:,} |")
        for k, n in total.items():
            total[k] = n + (len(e[k]) if k == "variables" else e[k])
        for k, w in worst.items():
            worst[k] = max(w, e[k])
    lines.append(
        f"| **{len(report)} databases** | {total['variables']} | | {total['totals']:,} "
        f"| {gap(worst['totals_gap'])} | {total['last_values']:,} "
        f"| {gap(worst['last_values_gap'])} | {total['rows']:,} | {total['left_out']:,} "
        f"| {total['no_place']:,} | {total['gathered']:,} |")
    return "\n".join(lines) + "\n"


LIVE = os.environ.get("PYVOA_SOURCES_LIVE") == "1"


@pytest.fixture(autouse=True)
def _live_if_asked(archived_data_source):
    """Switch to live mode for each test when ``PYVOA_SOURCES_LIVE`` is 1.

    After conftest's ``archived_data_source``, which sets the archive for
    every test and restores the mode afterwards.
    """
    from pyvoa.tools import set_live_mode

    if LIVE:
        set_live_mode(True)
    yield


@pytest.fixture(scope="module", autouse=True)
def _write_report():
    """Write what the comparisons covered, once the module has run."""
    yield
    write_report(LIVE)


def write_report(live):
    """Write REPORT to PYVOA_SOURCES_REPORT and to the summary of a GitHub job.

    Parameters
    ----------
    live : bool
        whether the module ran in live mode, said in the heading.
    """
    if not REPORT:
        return
    from pyvoa import __version__

    run = {"pyvoa": __version__, "mode": "live" if live else "archive",
           "pandas": pd.__version__, "python": platform.python_version(),
           "date": datetime.date.today().isoformat(), "rtol": RTOL}
    path = os.environ.get("PYVOA_SOURCES_REPORT")
    if path:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"run": run, "databases": REPORT}, handle, indent=1)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(report_markdown(REPORT, run))


def _datasets(db):
    """Yield each dataset of a database with its raw read."""
    metadata = _metadata(db)
    for dataset in metadata["datasets"]:
        raw, variables = read_raw(dataset, metadata)
        yield dataset, raw, variables


@pytest.mark.parametrize("db", DATABASES)
def test_no_record_is_given_twice(db):
    """No source gives one record twice, unless its descriptor says which to keep.

    Rows of one place on one date are either sub-units the parser sums into
    the place, told apart by the columns of ``SUMMED``, or one record given
    twice, which a sum would count twice: spf's vaccination counts its age
    classes with their total, europa gives Austria's regions twice in
    2020-2021, minciencia every commune twice on 8 January 2021, owid the
    Faroe Islands and East Timor in two rows, both with their GDP. Two rows
    count as one record given twice when they share the place, the date and
    the ``SUMMED`` columns, and both give a value of the same variable; a row
    that leaves the variable empty is no second record. A wide file, one row
    per place, must not give a place twice.
    """
    for n, dataset in enumerate(_metadata(db)["datasets"]):
        raw, alias = read_source(dataset)
        where = [a for a, name in alias.items() if name == "where" and a in raw.columns]
        date = [a for a, name in alias.items() if name == "date" and a in raw.columns]
        # a row without a place or a date is no record of one, for the
        # parser either (minciencia's unknown commune of each region)
        raw = raw.dropna(subset=where + date)
        key = [c for c in SUMMED.get(db, []) + list(dataset.get("keeplast", []))
               if c in raw.columns]
        if "namedata" in dataset:
            key = (date if "var_name" in dataset else where) + key
            twice = raw[raw.duplicated(subset=key, keep=False)]
        else:
            key = where + date + key
            values = [a for a, name in alias.items()
                      if name not in ("where", "date") and a in raw.columns]
            counts = raw.groupby(key, dropna=False)[values].count()
            twice = counts[(counts > 1).any(axis=1)]
        assert twice.empty, (
            f"{db}, dataset {n}: {len(twice)} records given twice on {key}, "
            f"first {twice.head(3).reset_index().to_dict('records')}: sub-units "
            "to add to SUMMED, or a 'keeplast' for the descriptor")


@pytest.mark.parametrize("db", DATABASES)
def test_no_place_name_is_guessed(db):
    """Every place name of a database resolves by a rule, none by a guess.

    pycountry's fuzzy search resolved thirteen names, all rightly; they are
    now in the common aliases of GeoManager.first_db_translation. A name a
    source starts to use would be guessed again: it belongs there too, once
    checked (audit of the geographic matching, November 2026).
    """
    _parsed(db)
    assert GUESSED[db] == [], (
        f"{db}: names left to pycountry's fuzzy search: {GUESSED[db]}; check "
        "each and add it to the common aliases of first_db_translation")


@pytest.mark.parametrize("db", DATABASES)
def test_raw_dates_parse_as_the_parser_reads_them(db):
    for dataset, raw, _ in _datasets(db):
        dates = pd.Series(pd.unique(raw["date"].astype(str)))
        dates = dates[dates.str.strip() != ""]
        parsed = _parse_dates(dates, dataset)
        assert parsed.notna().all(), (
            f"{db}: unparsed dates {list(dates[parsed.isna()][:5])}")
        if _is_week(dataset):
            continue
        # a day-first file read month-first scatters its dates over a longer
        # span than the day-first reading would: that is how govcy went wrong
        dayfirst = pd.to_datetime(dates, errors="coerce", format="mixed",
                                  dayfirst=True)
        differ = (parsed != dayfirst) & dayfirst.notna()
        if differ.any():
            span = (parsed.max() - parsed.min()).days
            span_dayfirst = (dayfirst.max() - dayfirst.min()).days
            assert span <= span_dayfirst, (
                f"{db}: dates look day-first, e.g. {dates[differ].iloc[0]!r} "
                f"read as {parsed[differ].iloc[0].date()}; set 'dateformat'")


@pytest.mark.parametrize("db", DATABASES)
def test_totals_equal_the_raw_file(db):
    parsed = _parsed(db).copy()
    parsed["date"] = pd.to_datetime(parsed["date"]).dt.normalize()
    entry = _entry(db)
    for dataset, raw, variables in _datasets(db):
        out = raw["where"].isin(LEFT_OUT.get(db, set()))
        entry["rows"] += len(raw)
        entry["left_out"] += int(out.sum())
        entry["gathered"] += GATHERED.get(dataset["urldata"], 0)
        raw = raw[~out]
        # the rows that give no place, which neither side counts
        entry["no_place"] += int(raw["where"].isna().sum())
        ref = raw_totals(raw, variables, dataset)
        mine = parsed.groupby("date")[[v for v in variables if v in parsed.columns]]\
            .sum(min_count=1)
        for v in variables:
            assert v in mine.columns, f"{db}: {v} missing from the parsed database"
            both = pd.concat([ref[v].rename("raw"), mine[v].rename("pyvoa")],
                             axis=1, join="inner").dropna()
            assert not both.empty, f"{db}: {v} has no date in common with the source"
            if v not in entry["variables"]:
                entry["variables"].append(v)
            entry["totals"] += len(both)
            entry["totals_gap"] = max(entry["totals_gap"], _relative_gap(both.raw, both.pyvoa))
            first, last = str(both.index.min().date()), str(both.index.max().date())
            entry["first"] = min(entry["first"] or first, first)
            entry["last"] = max(entry["last"] or last, last)
            bad = both[~np.isclose(both.raw, both.pyvoa, rtol=RTOL, atol=1e-9)]
            assert bad.empty, (
                f"{db}: {v} differs from the source on {len(bad)} of "
                f"{len(both)} dates, first {bad.index[0].date()}: raw "
                f"{bad.raw.iloc[0]:.6g}, pyvoa {bad.pyvoa.iloc[0]:.6g}")


@pytest.mark.parametrize("db", DATABASES)
def test_get_hands_out_the_last_parsed_value(db):
    import pyvoa.front as pf

    parsed = _parsed(db)
    pf.setwhom(db, reload=False)
    variables = {v for dataset, _, variables in _datasets(db) for v in variables}
    for v in sorted(variables & set(parsed.columns)):
        got = pf.get(which=v)
        last_db = parsed.dropna(subset=[v]).sort_values("date").groupby("where")[v].last()
        last_get = got.sort_values("date").groupby("where")[v].last()
        both = pd.concat([last_db.rename("db"), last_get.rename("viaget")],
                         axis=1, join="inner").dropna()
        entry = _entry(db)
        entry["last_values"] += len(both)
        entry["last_values_gap"] = max(entry["last_values_gap"],
                                       _relative_gap(both.db, both.viaget))
        bad = both[~np.isclose(both.db, both.viaget, rtol=RTOL, atol=1e-9)]
        assert bad.empty, (
            f"{db}: get({v!r}) differs for {len(bad)} of {len(both)} locations, "
            f"e.g. {bad.index[0]}: database {bad.db.iloc[0]:.6g}, "
            f"get {bad.viaget.iloc[0]:.6g}")

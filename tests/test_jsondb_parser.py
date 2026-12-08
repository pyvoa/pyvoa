"""Unit tests for pyvoa.jsondb_parser.

These tests run entirely offline. The most valuable one is
``test_every_shipped_database_description_is_valid``: it re-parses all the
JSON descriptions shipped in ``pyvoa/data/`` and fails as soon as one of
them stops matching the expected structure.
"""

import datetime
import json
from pathlib import Path
from typing import ClassVar

import pandas as pd
import pytest
import shapely.geometry as sg

from pyvoa import jsondb_parser, tools
from pyvoa.jsondb_parser import MetaInfo
from pyvoa.tools import PyvoaError

DATA = Path(__file__).parent / "data"


# --------------------------------------------------------------------------
# structural validation
# --------------------------------------------------------------------------

def _load(name):
    with open(DATA / name, encoding="utf-8") as handle:
        return json.load(handle)


def test_checkmetadatastructure_accepts_a_valid_description():
    sig, msg = MetaInfo.checkmetadatastructure(_load("good_db.json"))
    assert sig == 1
    assert "validated" in msg


@pytest.mark.parametrize(
    "fixture, missing",
    [
        ("no_geoinfo.json", "geoinfo"),
        ("no_locationmode.json", "locationmode"),
        ("unnamed_column.json", "name"),
    ],
)
def test_checkmetadatastructure_reports_the_missing_key(fixture, missing):
    sig, msg = MetaInfo.checkmetadatastructure(_load(fixture))
    assert sig == 0
    assert missing in msg


@pytest.mark.parametrize("broken, missing", [("urldata", "urldata"), ("name", "name")])
def test_a_later_dataset_does_not_hide_a_key_missing_from_an_earlier_one(broken, missing):
    # the last dataset checked used to decide alone
    meta = _load("good_db.json")
    first = json.loads(json.dumps(meta["datasets"][0]))
    if broken == "urldata":
        del first["urldata"]
    else:
        del first["columns"][0]["name"]
    meta["datasets"] = [first, meta["datasets"][0]]
    sig, msg = MetaInfo.checkmetadatastructure(meta)
    assert sig == 0
    assert missing in msg and "dataset 0" in msg


def test_checkmetadatastructure_requires_datasets():
    sig, msg = MetaInfo.checkmetadatastructure({"geoinfo": {}})
    assert sig == 0
    assert "datasets" in msg


# --------------------------------------------------------------------------
# parsejson
# --------------------------------------------------------------------------

def test_parsejson_returns_the_content_of_a_valid_file():
    parsed = MetaInfo.parsejson(str(DATA / "good_db.json"))
    assert list(parsed) == [1]
    assert parsed[1]["geoinfo"]["iso3"] == "FRA"


def test_parsejson_rejects_a_structurally_invalid_file():
    parsed = MetaInfo.parsejson(str(DATA / "no_geoinfo.json"))
    assert list(parsed) == [0]
    assert "incompatible" in parsed[0]


def test_parsejson_rejects_a_malformed_file():
    parsed = MetaInfo.parsejson(str(DATA / "malformed.json"))
    assert list(parsed) == [0]
    assert "Invalid json file" in parsed[0]


def test_parsejson_reports_a_missing_file():
    parsed = MetaInfo.parsejson(str(DATA / "no-such-file.json"))
    assert list(parsed) == [0]
    assert "do not exist" in parsed[0]


# --------------------------------------------------------------------------
# the shipped database descriptions
# --------------------------------------------------------------------------

def test_no_shipped_description_repeats_a_key():
    """json.load keeps the last of two equal keys and says nothing.

    escovid19data mapped 'Alicante/Alacant' twice, to two different names,
    and only the second one was ever applied.
    """
    def refuse_repeats(pairs):
        keys = [k for k, _ in pairs]
        repeated = sorted({k for k in keys if keys.count(k) > 1})
        assert not repeated, f"repeated keys {repeated}"
        return dict(pairs)

    for path in sorted((Path(__file__).parents[1] / "pyvoa" / "data").glob("*.json")):
        with open(path, encoding="utf-8") as handle:
            try:
                json.load(handle, object_pairs_hook=refuse_repeats)
            except AssertionError as error:
                raise AssertionError(f"{path.name}: {error}") from None


def test_every_shipped_database_description_is_valid():
    """No database description in pyvoa/data/ may regress to BAD."""
    catalogue = MetaInfo.getallmetadata()
    invalid = catalogue.loc[catalogue.validejson != "GOOD"]
    assert invalid.empty, "invalid database descriptions: " + ", ".join(
        f"{row['name']} ({row.parsingjson})" for _, row in invalid.iterrows()
    )


def test_shipped_descriptions_read_alike_under_a_windows_locale(monkeypatch):
    """The descriptions are utf-8, whatever the locale says.

    open() without an encoding decodes with the locale's, cp1252 on most
    Windows machines: escovid19data and imed then failed to decode, and
    ``import pyvoa.front`` raised KeyError: 1. The others decoded into
    mojibake, 'Ã©' for 'é'. Defaulting open() to cp1252 here does what Windows
    does.
    """
    reference = MetaInfo.getallmetadata()

    def windows_open(file, mode="r", *args, **kwargs):
        if "b" not in mode and len(args) < 2:
            kwargs.setdefault("encoding", "cp1252")
        return open(file, mode, *args, **kwargs)

    monkeypatch.setattr(jsondb_parser, "open", windows_open, raising=False)
    under_windows = MetaInfo.getallmetadata()
    assert list(under_windows.validejson) == list(reference.validejson)
    assert list(under_windows.parsingjson) == list(reference.parsingjson)


def test_an_invalid_description_is_marked_bad_rather_than_raising(monkeypatch):
    """A description parsejson rejects is listed as BAD, not raised.

    parsejson answers {0: message} for a bad file, and getallmetadata() caught
    IndexError, which a dict never raises, so a single bad description made the
    import of the front fail with KeyError: 1.
    """
    monkeypatch.setattr(MetaInfo, "parsejson",
                        staticmethod(lambda file: {0: "Invalid json file"}))
    catalogue = MetaInfo.getallmetadata()
    assert set(catalogue.validejson) == {"BAD"}
    assert set(catalogue.parsingjson) == {"Invalid json file"}


def test_every_shipped_dataset_declares_a_live_source():
    """Live mode reads urlparent, so every dataset must carry one.

    It must be the data file itself, not the human-readable page of the
    provider: those are kept in urlmaster.
    """
    missing = []
    for path in sorted((Path(__file__).parents[1] / "pyvoa" / "data").glob("*.json")):
        with open(path, encoding="utf-8") as handle:
            metadata = json.load(handle)
        for index, dataset in enumerate(metadata.get("datasets", [])):
            if not dataset.get("urlparent"):
                missing.append(f"{path.name} #{index}")
    assert not missing, "datasets with no live source: " + ", ".join(missing)


def test_getallmetadata_lists_the_well_known_databases():
    names = set(MetaInfo.getallmetadata().name)
    assert {"jhu", "owid", "spf", "rki"} <= names


def test_getallmetadata_columns():
    assert list(MetaInfo.getallmetadata().columns) == [
        "name",
        "validejson",
        "parsingjson",
    ]


# --------------------------------------------------------------------------
# getcurrentmetadata / getcurrentmetadatawhich
# --------------------------------------------------------------------------

def test_getcurrentmetadata_returns_the_parsed_description():
    metadata = MetaInfo().getcurrentmetadata("spfnational")
    assert metadata["geoinfo"]["granularity"] == "country"
    assert metadata["datasets"]


@pytest.mark.parametrize("empty", [None, ""])
def test_getcurrentmetadata_rejects_an_empty_name(empty):
    with pytest.raises(PyvoaError):
        MetaInfo().getcurrentmetadata(empty)


def test_getcurrentmetadata_rejects_an_unknown_database():
    with pytest.raises(PyvoaError) as excinfo:
        MetaInfo().getcurrentmetadata("no-such-database")
    assert "no-such-database" in str(excinfo.value)


def test_getcurrentmetadata_suggests_the_available_databases():
    """A typo in a database name must list what the user could have meant."""
    with pytest.raises(PyvoaError) as excinfo:
        MetaInfo().getcurrentmetadata("owidd")
    message = str(excinfo.value)
    assert "owid" in message
    assert "jhu" in message


def test_getcurrentmetadatawhich_lists_the_variables():
    meta = MetaInfo()
    which = meta.getcurrentmetadatawhich(_load("good_db.json"))
    assert which == ["tot_cases", "tot_deaths"]


def test_getcurrentmetadatawhich_drops_date_and_where():
    meta = MetaInfo()
    which = meta.getcurrentmetadatawhich(_load("good_db.json"))
    assert "date" not in which
    assert "where" not in which


def test_getcurrentmetadatawhich_includes_namedata():
    description = _load("good_db.json")
    description["datasets"][0]["namedata"] = "an_extra_variable"
    which = MetaInfo().getcurrentmetadatawhich(description)
    assert "an_extra_variable" in which


def test_getcurrentmetadatawhich_on_a_shipped_database():
    meta = MetaInfo()
    which = meta.getcurrentmetadatawhich(meta.getcurrentmetadata("spfnational"))
    assert "tot_dc_hosp" in which
    assert "date" not in which


# --------------------------------------------------------------------------
# DataParser, offline
# --------------------------------------------------------------------------
#
# The CSV -> pandas half of get_parsing() (column aliasing, date coercion,
# numeric coercion, aggregation, date filling) is genuine logic and is
# exercised here against a frozen 3-line payload.
#
# The geo half is not: normalising a location list needs GeoManager and
# GeoInfo, which download about ten upstream pages between them. Both are
# replaced by the small fakes below, whose return shapes were read off the
# real objects. They are collaborators of the parser, not the code under
# test; the real ones are exercised in test_network.py.


class _FakeGeoManager:
    """Stands in for coge.GeoManager, whose __init__ downloads region data."""

    _NAMES: ClassVar[dict] = {"FRA": "France"}

    def __init__(self, standard="name"):
        self.standard = standard

    def _code(self, item):
        """Return the iso3 code of a location given by its code or its name."""
        for code, name in self._NAMES.items():
            if item.upper() in (code, name.upper()):
                return code
        return item.upper()

    def to_standard(self, w, output="list", db=None, **kwargs):
        """Standardise a location, or a list of them, as the real one does.

        Two details of GeoManager.to_standard matter to the parser and are
        reproduced here: a bare string is a single location rather than a
        sequence of characters, and the dict output is keyed on the input,
        not on the standardised value.
        """
        if isinstance(w, str):
            w = [w]
        standard = [
            self._code(item) if self.standard == "iso3"
            else self._NAMES.get(self._code(item), item.title())
            for item in w
        ]
        if output == "dict":
            return dict(zip(w, standard))
        return standard


class _FakeGeoInfo:
    """Stands in for coge.GeoInfo, whose geometry field is a download."""

    def add_field(self, input=None, field=None, **kwargs):
        enriched = input.copy()
        enriched[field] = [
            sg.box(i, i, i + 1, i + 1) for i in range(len(enriched))
        ]
        return enriched


@pytest.fixture
def offline_parser(monkeypatch):
    """Build a DataParser from tests/data/good_db.json and tests/data/tiny.csv."""
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(DATA / "tiny.csv"),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    return jsondb_parser.DataParser("good_db")


def test_a_column_the_source_no_longer_has_is_named_in_the_error(
    monkeypatch, tmp_path,
):
    """A source that changed its format gives an error naming the file and the column."""
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    sep = metadata["datasets"][0].get("separator", ";")
    source = pd.read_csv(DATA / "tiny.csv", sep=sep).drop(columns="deaths")
    changed = tmp_path / "changed.csv"
    source.to_csv(changed, sep=sep, index=False)
    monkeypatch.setattr(MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata)
    monkeypatch.setattr(jsondb_parser, "get_local_from_url",
                        lambda url, *args, **kwargs: str(changed))
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    with pytest.raises(PyvoaError, match="deaths") as raised:
        jsondb_parser.DataParser("good_db")
    assert metadata["datasets"][0]["urldata"] in str(raised.value)


def test_dataparser_builds_the_expected_columns(offline_parser):
    columns = set(offline_parser.get_maingeopandas().columns)
    assert {"date", "where", "code", "tot_cases", "tot_deaths"} <= columns


def test_dataparser_orders_the_leading_columns(offline_parser):
    assert list(offline_parser.get_maingeopandas().columns)[:3] == [
        "date",
        "where",
        "code",
    ]


def test_dataparser_applies_the_column_aliases(offline_parser):
    """The CSV ships location/cases/deaths, the json renames them."""
    columns = offline_parser.get_maingeopandas().columns
    assert "cases" not in columns
    assert "tot_cases" in columns


def test_dataparser_reads_every_row_of_the_payload(offline_parser):
    frame = offline_parser.get_maingeopandas()
    assert len(frame) == 3


def test_dataparser_parses_the_values_as_numbers(offline_parser):
    frame = offline_parser.get_maingeopandas().sort_values("date")
    assert list(frame["tot_cases"]) == [100, 150, 210]
    assert list(frame["tot_deaths"]) == [10, 12, 15]


def test_dataparser_parses_the_dates(offline_parser):
    dates = sorted(offline_parser.get_maingeopandas()["date"])
    assert dates[0] == datetime.date(2020, 5, 1)
    assert dates[-1] == datetime.date(2020, 5, 3)


def test_dataparser_exposes_its_locations(offline_parser):
    assert offline_parser.get_locations() == ["France"]


def test_dataparser_exposes_its_dates(offline_parser):
    assert len(offline_parser.get_dates()) == 3


def test_dataparser_exposes_the_database_name(offline_parser):
    assert offline_parser.get_db() == "good_db"


def test_dataparser_is_flagged_as_worldwide(offline_parser):
    assert offline_parser.get_world_boolean() is True


def test_dataparser_exposes_its_keywords(offline_parser):
    keywords = offline_parser.get_available_keywords()
    assert "tot_cases" in keywords
    assert "date" not in keywords
    assert "where" not in keywords


def test_dataparser_puts_a_total_keyword_first(offline_parser):
    assert offline_parser.get_available_keywords()[0].startswith("tot_")


def test_dataparser_exposes_the_keyword_definitions(offline_parser):
    assert "Cumulative" in offline_parser.get_keyword_definition("tot_cases")


def test_dataparser_rejects_an_unknown_keyword(offline_parser):
    with pytest.raises(PyvoaError):
        offline_parser.get_keyword_definition("not_a_keyword")


def test_dataparser_exposes_the_keyword_urls(offline_parser):
    assert offline_parser.get_keyword_url("tot_cases").startswith("https://")


def test_dataparser_says_when_a_variable_has_no_definition(offline_parser):
    """A column without 'description' reads as such, never as a KeyError."""
    assert offline_parser.get_keyword_definition("tot_deaths") == "No description"


def _wide_parser(monkeypatch, tmp_path, **dataset):
    """Build a DataParser from a wide file, one column per date, as jhu ships."""
    wide = tmp_path / "wide.csv"
    wide.write_text("location,Lat,5/1/20,5/2/20,5/3/20\nFRA,46.2,10,12,15\n", encoding="utf-8")
    metadata = {
        "geoinfo": {"granularity": "country", "iso3": "FRA", "locationmode": "code"},
        "datasets": [{
            "urldata": "https://example.org/frozen/wide.csv",
            "separator": ",",
            "namedata": "tot_deaths",
            # as in every wide file shipped: it is what makes the parser read
            # the date columns, which the descriptor cannot name
            "dropcolumns": ["Lat"],
            "columns": [{"name": "where", "alias": "location"}],
            **dataset,
        }],
    }
    monkeypatch.setattr(MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata)
    monkeypatch.setattr(jsondb_parser, "get_local_from_url",
                        lambda url, *args, **kwargs: str(wide))
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    return jsondb_parser.DataParser("wide_db")


def test_a_wide_file_takes_its_definition_from_descriptiondata(monkeypatch, tmp_path):
    """The values of a wide file have no column: the dataset defines them."""
    parser = _wide_parser(monkeypatch, tmp_path,
                          descriptiondata="Cumulative number of deaths")
    assert parser.get_keyword_definition("tot_deaths") == "Cumulative number of deaths"
    assert parser.get_keyword_url("tot_deaths") == "https://example.org/frozen/wide.csv"


def test_a_wide_file_without_descriptiondata_is_undefined_not_an_error(monkeypatch, tmp_path):
    # getwhichinfo() raised a bare KeyError on jhu, rki, imed, jpnmhlw, jhu-usa
    parser = _wide_parser(monkeypatch, tmp_path)
    assert parser.get_keyword_definition("tot_deaths") == "No description"
    assert parser.get_keyword_url("tot_deaths") == "https://example.org/frozen/wide.csv"


def test_a_renamed_wide_file_is_defined_under_its_pyvoa_name(monkeypatch, tmp_path):
    parser = _wide_parser(monkeypatch, tmp_path, namedata="deaths",
                          renamedata="tot_deaths", descriptiondata="Deaths")
    assert parser.get_keyword_definition("tot_deaths") == "Deaths"


class _FakeWorldGeoManager(_FakeGeoManager):
    """A world whose geography holds a country the source never reports."""

    _NAMES: ClassVar[dict] = {"FRA": "France", "DEU": "Germany"}

    def get_GeoRegion(self):
        class _Region:
            def get_countries_from_region(self, region):
                return ["FRA", "DEU"]
        return _Region()


def test_dataparser_from_db_is_a_bool_column(monkeypatch):
    """from_db tells the rows of the source from those the geography adds.

    The rows added for a place the source never names come out of a left
    merge with a missing value; from_db must still be a bool column, not an
    object one holding True and False.
    """
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    metadata["geoinfo"]["iso3"] = "WLD"

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(DATA / "tiny.csv"),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeWorldGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    frame = jsondb_parser.DataParser("good_db").get_maingeopandas()

    assert frame["from_db"].dtype == bool
    assert dict(frame.groupby("code")["from_db"].all()) == {"DEU": False, "FRA": True}


def test_dataparser_exposes_the_parsed_urls(offline_parser):
    assert offline_parser.get_url() == ["https://example.org/frozen/tiny.csv"]


def _parse_recording_the_url(monkeypatch, metadata):
    """Build a DataParser on the given metadata, returning (url, live) fetched."""
    calls = []

    def fake_download(url, *args, live=False, **kwargs):
        calls.append((url, live))
        return str(DATA / "tiny.csv")

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(jsondb_parser, "get_local_from_url", fake_download)
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    jsondb_parser.DataParser("good_db")
    return calls


def _metadata_with_a_live_source():
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    metadata["datasets"][0]["urldata"] = "https://zenodo.org/records/1/files/tiny.csv"
    metadata["datasets"][0]["urlparent"] = "https://upstream.example.org/live.csv"
    return metadata


def test_dataparser_reads_the_archive_by_default(monkeypatch):
    calls = _parse_recording_the_url(monkeypatch, _metadata_with_a_live_source())
    assert calls == [("https://zenodo.org/records/1/files/tiny.csv", False)]


def test_dataparser_reads_the_urlparent_in_live_mode(monkeypatch):
    tools.set_live_mode(True)
    calls = _parse_recording_the_url(monkeypatch, _metadata_with_a_live_source())
    assert calls == [("https://upstream.example.org/live.csv", True)]


def test_dataparser_reads_an_unmirrored_dataset_live_in_archive_mode(monkeypatch):
    """A urldata that is not a Zenodo file has no mirror, so it is read live."""
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    upstream = "https://upstream.example.org/live.csv"
    metadata["datasets"][0]["urldata"] = upstream
    metadata["datasets"][0]["urlparent"] = upstream

    calls = []

    def fake_download(url, *args, live=None, **kwargs):
        calls.append((url, live))
        return str(DATA / "tiny.csv")

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(jsondb_parser, "get_local_from_url", fake_download)
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    assert tools.get_live_mode() is False
    jsondb_parser.DataParser("good_db")
    assert calls == [(upstream, True)]


def test_dataparser_falls_back_to_the_archive_without_a_urlparent(monkeypatch):
    """A dataset with no live source keeps using urldata, and warns about it."""
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    assert "urlparent" not in metadata["datasets"][0]

    warnings = []
    monkeypatch.setattr(
        jsondb_parser, "PyvoaWarning", lambda message: warnings.append(message)
    )
    tools.set_live_mode(True)
    calls = _parse_recording_the_url(monkeypatch, metadata)
    assert calls == [("https://example.org/frozen/tiny.csv", True)]
    assert len(warnings) == 1
    assert "good_db" in warnings[0]


def test_dataparser_reads_a_csv_without_a_header_line(monkeypatch):
    """Read a headerless csv through the 'names' key.

    The key names the columns of a csv shipped without a header line, as the
    DRC Ebola long files are.
    """
    with open(DATA / "headerless_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(DATA / "tiny_headerless.csv"),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)

    frame = jsondb_parser.DataParser("headerless_db").get_maingeopandas()
    # the three rows are data, none of them was eaten as a header
    assert len(frame) == 3
    assert {"date", "where", "tot_cases", "tot_deaths"} <= set(frame.columns)
    assert sorted(frame.tot_cases) == [100, 150, 210]


def _increments_parser(monkeypatch):
    with open(DATA / "increments_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(DATA / "increments.csv"),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    return jsondb_parser.DataParser("increments_db").get_maingeopandas()


def test_dataparser_splits_the_where_of_a_composite_location(monkeypatch):
    """"Paris, FRA" and "Lyon, FRA" are one location once split."""
    frame = _increments_parser(monkeypatch)
    # the three rows carry two cities of the same country, which the geo
    # resolution then names
    assert set(frame["where"]) == {"France"}


def test_dataparser_fills_and_cumulates_increments(monkeypatch):
    """Fillmissing turns a silent day into a zero, so the sum never stops.

    The payload has 1 case on the 1st, then 2 + 1 on the 3rd, and says
    nothing about the 2nd.
    """
    frame = _increments_parser(monkeypatch).sort_values("date")
    assert list(frame.tot_cases) == [1, 1, 4]
    # a column with fillmissing but no cumulative keeps its own values
    assert list(frame.cur_deaths) == [0, 0, 1]


def test_dataparser_exposes_the_description(offline_parser):
    assert "minimal" in offline_parser.get_dbdescription()


def test_dataparser_fills_the_missing_dates(monkeypatch, tmp_path):
    """A payload with a one-day hole is padded by fill_missing_dates."""
    gappy = tmp_path / "gappy.csv"
    gappy.write_text(
        "date,location,cases,deaths\n"
        "2020-05-01,FRA,100,10\n"
        "2020-05-04,FRA,210,15\n"
    )
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(gappy),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)

    frame = jsondb_parser.DataParser("good_db").get_maingeopandas()
    assert len(frame) == 4
    assert frame["tot_cases"].isna().sum() == 2


def test_dataparser_keeps_the_last_value_of_a_record_given_twice(monkeypatch, tmp_path):
    """'keeplast' gathers the rows of one record, each column its last value.

    Without the key the parser sums them: europa's Austria, given twice
    region by region in 2020-2021, came out doubled. Two regions of one place
    are still summed, and a row that leaves a value empty gives none.
    """
    twice = tmp_path / "twice.csv"
    twice.write_text(
        "date,location,region,cases,deaths\n"
        "2020-05-01,FRA,North,100,10\n"
        "2020-05-01,FRA,South,50,5\n"
        "2020-05-01,FRA,North,120,\n"
    )
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    metadata["datasets"][0]["keeplast"] = ["region"]

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(twice),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)

    frame = jsondb_parser.DataParser("good_db").get_maingeopandas()
    assert len(frame) == 1
    # North's cases corrected to 120, its deaths kept from the first row
    assert frame["tot_cases"].iloc[0] == 120 + 50
    assert frame["tot_deaths"].iloc[0] == 10 + 5
    assert "region" not in frame.columns


def test_dataparser_says_what_it_leaves_out(monkeypatch, tmp_path):
    """Rows without a location: a warning with their share; unmatched ones: a note.

    Both used to vanish silently in the join with the geography (sciensano's
    cases of no known province, 1.4 % of Belgium's; jhu's cruise ships).
    """
    partly = tmp_path / "partly.csv"
    partly.write_text(
        "date,location,cases,deaths\n"
        "2020-05-01,FRA,100,10\n"
        "2020-05-01,,7,\n"
        "2020-05-01,ATL,3,1\n"
    )
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(partly),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)
    warnings, notes = [], []
    monkeypatch.setattr(jsondb_parser, "PyvoaWarning", warnings.append)
    monkeypatch.setattr(jsondb_parser, "PyvoaInfo", notes.append)

    frame = jsondb_parser.DataParser("good_db").get_maingeopandas()
    assert frame["tot_cases"].tolist() == [100]
    assert len(warnings) == 1
    assert "1 row of good_db gives no location and is left out" in warnings[0]
    # 7 of the 110 cases; deaths, none of which is without a location, unsaid
    assert "6.4% of the values of tot_cases" in warnings[0]
    assert "tot_deaths" not in warnings[0]
    assert notes == [("1 location of good_db matches none of its geography and is "
                      "left out: ATL")]


def test_dataparser_reads_the_dates_with_the_declared_format(monkeypatch, tmp_path):
    """A day-first source is read day-first once 'dateformat' says so.

    Without the key, 9/3/2020 would be the 3rd of September and 13/3/2020
    the 13th of March, three days that are consecutive becoming six months
    apart.
    """
    dayfirst = tmp_path / "dayfirst.csv"
    dayfirst.write_text(
        "date,location,cases,deaths\n"
        "11/3/2020,FRA,100,10\n"
        "12/3/2020,FRA,150,12\n"
        "13/3/2020,FRA,210,15\n"
    )
    with open(DATA / "good_db.json", encoding="utf-8") as handle:
        metadata = json.load(handle)
    metadata["datasets"][0]["dateformat"] = "%d/%m/%Y"

    monkeypatch.setattr(
        MetaInfo, "getcurrentmetadata", lambda self, namedb: metadata
    )
    monkeypatch.setattr(
        jsondb_parser, "get_local_from_url",
        lambda url, *args, **kwargs: str(dayfirst),
    )
    monkeypatch.setattr(jsondb_parser.coge, "GeoManager", _FakeGeoManager)
    monkeypatch.setattr(jsondb_parser.coge, "GeoInfo", _FakeGeoInfo)

    frame = jsondb_parser.DataParser("good_db").get_maingeopandas()
    frame = frame.sort_values("date")
    assert len(frame) == 3
    assert [str(d) for d in pd.to_datetime(frame["date"]).dt.date] == [
        "2020-03-11", "2020-03-12", "2020-03-13"]
    assert list(frame["tot_cases"]) == [100, 150, 210]


def test_sum_rows_averages_the_intensive_columns_of_a_merge():
    """A merged country adds its counts, and weighs its rates by population."""
    frame = pd.DataFrame({
        "date": ["2021-01-01"] * 4,
        "where": ["FRA", "FRA", "FRA", "ITA"],
        "cases": [100.0, 20.0, 5.0, 7.0],
        "per_million": [10.0, 30.0, None, 4.0],
    })
    # FRA, then two of its territories merged into it, the second with no
    # rate; ITA alone, whose population is unknown here
    weight = pd.Series([100.0, 50.0, 10.0, None])
    merged = pd.Series([False, True, True, False])
    out = jsondb_parser.sum_rows(frame, ["date", "where"], ["per_million"], weight, merged)
    out = out.set_index("where")
    assert out.loc["FRA", "cases"] == 125.0
    assert out.loc["FRA", "per_million"] == pytest.approx((10 * 100 + 30 * 50) / 150)
    # a place nothing was merged into keeps its rate, weight or not
    assert out.loc["ITA", "per_million"] == 4.0


def test_sum_rows_without_intensive_columns_is_a_plain_sum():
    frame = pd.DataFrame({"date": ["d", "d"], "where": ["A", "A"], "rate": [1.0, 2.0]})
    out = jsondb_parser.sum_rows(frame, ["date", "where"])
    assert out["rate"].tolist() == [3.0]


def test_sum_rows_sums_a_place_listed_twice_as_it_did():
    """Sum a place the source lists twice, as owid does East Timor: no merge."""
    frame = pd.DataFrame({"date": ["d", "d"], "where": ["TLS", "TLS"],
                          "per_million": [1.0, 2.0]})
    out = jsondb_parser.sum_rows(frame, ["date", "where"], ["per_million"],
                                 pd.Series([None, None]), pd.Series([False, False]))
    assert out["per_million"].tolist() == [3.0]


def test_merged_parts_carry_their_running_totals_over_the_country_dates():
    """France reports on day 2 only, Guadeloupe on day 1 and 3: day 3 is not GLP's alone."""
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2021-01-02", "2021-01-01", "2021-01-03"]),
        "where": ["FRA", "FRA", "FRA"],
        "tot_cases": [1000.0, 10.0, 30.0],
        "cur_hosp": [5.0, 1.0, 2.0],
    })
    part = pd.Series(["FRA", "GLP", "GLP"])
    frame, part = jsondb_parser.carry_merged_totals(frame, part, {"FRA"}, ["tot_cases"])
    out = jsondb_parser.sum_rows(frame, ["date", "where"]).set_index("date")
    # France's 1000 holds on day 3, Guadeloupe's 10 on day 2; nothing before a first report
    assert out["tot_cases"].tolist() == [10.0, 1010.0, 1030.0]
    # a value of the day is not carried
    assert out["cur_hosp"].tolist() == [1.0, 5.0, 2.0]


def test_dataparser_reads_the_archive_of_a_live_source_known_gone(monkeypatch):
    """A dataset marked archiveonly is read from Zenodo in live mode, and says why."""
    metadata = _metadata_with_a_live_source()
    metadata["datasets"][0]["archiveonly"] = "its host no longer resolves"
    warnings = []
    monkeypatch.setattr(jsondb_parser, "PyvoaWarning", warnings.append)
    tools.set_live_mode(True)
    calls = _parse_recording_the_url(monkeypatch, metadata)
    assert calls == [("https://zenodo.org/records/1/files/tiny.csv", False)]
    assert len(warnings) == 1
    assert "its host no longer resolves" in warnings[0] and "Zenodo archive" in warnings[0]

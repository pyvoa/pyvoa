"""Unit tests for pyvoa.tools.

Every public function of the module is exercised here. None of these tests
touches the network: the conftest ``no_network`` fixture makes any socket
creation fail.
"""

import datetime
import hashlib
import inspect
import io
import json
import os
import re
import subprocess
import sys
import zlib

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import shapely.geometry as sg

from pyvoa import tools
from pyvoa.tools import PyvoaError

# --------------------------------------------------------------------------
# verbosity
# --------------------------------------------------------------------------

def test_set_verbose_mode_returns_the_new_value():
    assert tools.set_verbose_mode(2) == 2
    assert tools.get_verbose_mode() == 2


@pytest.mark.parametrize(
    "mode, expect_info, expect_verb",
    [(0, False, False), (1, True, False), (2, True, True)],
)
def test_info_and_verb_honour_the_verbosity(capsys, mode, expect_info, expect_verb):
    tools.set_verbose_mode(mode)
    tools.info("an info message")
    tools.verb("a debug message")
    out = capsys.readouterr().out
    assert ("an info message" in out) is expect_info
    assert ("a debug message" in out) is expect_verb


def cp1252_stdout(monkeypatch):
    """Replace stdout by what a redirected Windows script writes to: cp1252.

    Called from the test itself: pytest puts its own capture back on
    sys.stdout between the setup of a fixture and the test.
    """
    raw = io.BytesIO()
    # newline="\n": on Windows the default would write each "\n" as "\r\n"
    stream = io.TextIOWrapper(raw, encoding="cp1252", errors="strict", newline="\n")
    monkeypatch.setattr(sys, "stdout", stream)
    def written():
        stream.flush()
        return raw.getvalue().decode("cp1252")
    return written


def test_printable_keeps_what_stdout_can_encode(monkeypatch):
    cp1252_stdout(monkeypatch)
    assert tools.printable("Côte d'Ivoire") == "Côte d'Ivoire"
    assert tools.printable("Αθήνα \U0001F914") == "????? ?"


def test_an_error_banner_stdout_cannot_encode_still_raises_pyvoaerror(monkeypatch):
    written = cp1252_stdout(monkeypatch)
    # it raised UnicodeEncodeError from inside the banner, the message lost
    with pytest.raises(PyvoaError, match="selected"):
        raise PyvoaError("Does a Database has been selected ? \U0001F914")
    assert "Does a Database has been selected ? ?" in written()


def test_info_and_verb_print_what_stdout_cannot_encode(monkeypatch):
    written = cp1252_stdout(monkeypatch)
    tools.set_verbose_mode(2)
    tools.info("Αθήνα")
    tools.verb("東京")
    assert written() == "?????\n??\n"


# --------------------------------------------------------------------------
# kwargs validation
# --------------------------------------------------------------------------

def test_kwargs_keystesting_accepts_known_keys():
    assert tools.kwargs_keystesting({"a": 1}, ["a", "b"], "ctx.") is True


def test_kwargs_keystesting_rejects_unknown_keys():
    with pytest.raises(PyvoaError) as excinfo:
        tools.kwargs_keystesting({"nope": 1}, ["a"], "ctx.")
    assert "nope" in str(excinfo.value)


@pytest.mark.parametrize(
    "given, expected",
    [(["not a dict"], ["a"]), ({"a": 1}, "not a list")],
)
def test_kwargs_keystesting_rejects_wrong_container_types(given, expected):
    with pytest.raises(PyvoaError):
        tools.kwargs_keystesting(given, expected, "ctx.")


def test_kwargs_test_behaves_like_kwargs_keystesting():
    assert tools.kwargs_test({"a": 1}, ["a"], "ctx.") is True
    with pytest.raises(PyvoaError):
        tools.kwargs_test({"b": 1}, ["a"], "ctx.")


def test_kwargs_values_testing_accepts_allowed_values():
    assert tools.kwargs_values_testing("a", ["a", "b"], "ctx") is None
    assert tools.kwargs_values_testing(["a", "b"], ["a", "b"], "ctx") is None
    assert tools.kwargs_values_testing([["a"], ["b"]], ["a", "b"], "ctx") is None


def test_kwargs_values_testing_is_a_noop_without_a_reference_list():
    assert tools.kwargs_values_testing(None, ["a"], "ctx") is None
    assert tools.kwargs_values_testing("a", None, "ctx") is None
    assert tools.kwargs_values_testing("a", "not a container", "ctx") is None


@pytest.mark.parametrize("given", ["z", ["a", "z"], [["a"], ["z"]]])
def test_kwargs_values_testing_rejects_unknown_values(given):
    with pytest.raises(PyvoaError):
        tools.kwargs_values_testing(given, ["a", "b"], "ctx")


def test_kwargs_keyvaluestesting_accepts_matching_pairs():
    assert tools.kwargs_keyvaluestesting({"a": "x"}, {"a": "x"}, None, "ctx.") is True


def test_kwargs_keyvaluestesting_rejects_unknown_key_or_value():
    with pytest.raises(PyvoaError):
        tools.kwargs_keyvaluestesting({"zz": "x"}, {"a": "x"}, None, "ctx.")
    with pytest.raises(PyvoaError):
        tools.kwargs_keyvaluestesting({"a": "zz"}, {"a": "x"}, None, "ctx.")


def test_kwargs_keyvaluestesting_rejects_non_dict_arguments():
    with pytest.raises(PyvoaError):
        tools.kwargs_keyvaluestesting(["a"], {"a": "x"}, None, "ctx.")


def test_kwargs_keyvaluestesting_ignores_hidden_keys():
    given = {"a": "x", "secret": "whatever"}
    expected = {"a": "x", "secret": "something else"}
    assert tools.kwargs_keyvaluestesting(given, expected, ["secret"], "ctx.") is True


# --------------------------------------------------------------------------
# strings
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "given, expected",
    [
        ("France", "FRANCE"),
        ("Côte d'Ivoire", "COTE D'IVOIRE"),
        ("Guinea-Bissau", "GUINEA BISSAU"),
        ("  United   Kingdom  ", "UNITED KINGDOM"),
    ],
)
def test_tostdstring(given, expected):
    assert tools.tostdstring(given) == expected


# --------------------------------------------------------------------------
# dates
# --------------------------------------------------------------------------

def test_check_valid_date_returns_a_date():
    assert tools.check_valid_date("01/05/2020") == datetime.date(2020, 5, 1)


def test_check_valid_date_rejects_non_string():
    with pytest.raises(PyvoaError):
        tools.check_valid_date(20200501)


@pytest.mark.parametrize("given", ["2020-05-01", "1/5/2020", "01/05/20", "01/05"])
def test_check_valid_date_rejects_wrong_format(given):
    with pytest.raises(PyvoaError):
        tools.check_valid_date(given)


@pytest.mark.parametrize("given", ["31/02/2020", "01/13/2020", "32/01/2020"])
def test_check_valid_date_rejects_impossible_dates(given):
    with pytest.raises(PyvoaError):
        tools.check_valid_date(given)


def test_extract_dates_without_argument_spans_everything():
    first, last = tools.extract_dates(None)
    assert first == datetime.date(1, 1, 1)
    assert last == datetime.date.today()


def test_extract_dates_with_a_single_date_returns_it_twice():
    assert tools.extract_dates("01/05/2020") == (
        datetime.date(2020, 5, 1),
        datetime.date(2020, 5, 1),
    )


def test_extract_dates_with_a_range():
    assert tools.extract_dates("01/05/2020:04/05/2020") == (
        datetime.date(2020, 5, 1),
        datetime.date(2020, 5, 4),
    )


def test_extract_dates_with_an_open_range():
    first, last = tools.extract_dates(":04/05/2020")
    assert first == datetime.date(1, 1, 1)
    assert last == datetime.date(2020, 5, 4)

    first, last = tools.extract_dates("01/05/2020:")
    assert first == datetime.date(2020, 5, 1)
    assert last == datetime.date.today()


def test_extract_dates_rejects_reversed_range():
    with pytest.raises(PyvoaError):
        tools.extract_dates("04/05/2020:01/05/2020")


def test_extract_dates_rejects_more_than_two_dates():
    with pytest.raises(PyvoaError):
        tools.extract_dates("01/05/2020:02/05/2020:03/05/2020")


def test_extract_dates_rejects_non_string():
    with pytest.raises(PyvoaError):
        tools.extract_dates(20200501)


def test_week_to_date_rolling_week_returns_the_middle_day():
    assert tools.week_to_date("2020-01-01-2020-01-11") == datetime.date(2020, 1, 6)


def test_week_to_date_single_day_returns_the_middle_of_the_week():
    assert tools.week_to_date("2020-01-01") == datetime.date(2020, 1, 4)


def test_week_to_date_compact_week_number():
    # ISO week 1 of 2020 runs from Monday 30 December 2019
    assert tools.week_to_date("202001") == datetime.datetime(2019, 12, 30)


def test_week_to_date_iso_week_number():
    # the Monday of the week itself, as its docstring says and as Santé
    # publique France dates its weeks: it was the Monday after
    assert tools.week_to_date("2020-S01") == datetime.datetime(2019, 12, 30)
    assert tools.week_to_date("2022-S31") == datetime.datetime(2022, 8, 1)


def test_fill_missing_dates_inserts_the_missing_days():
    given = pd.DataFrame(
        {
            "date": [datetime.date(2020, 1, 1), datetime.date(2020, 1, 4)],
            "where": ["a", "a"],
            "v": [1, 2],
        }
    )
    filled = tools.fill_missing_dates(given)
    assert len(filled) == 4
    assert list(filled["where"]) == ["a"] * 4
    assert filled["v"].isna().sum() == 2


def test_fill_missing_dates_handles_several_locations():
    given = pd.DataFrame(
        {
            "date": [datetime.date(2020, 1, 1), datetime.date(2020, 1, 3)],
            "where": ["a", "b"],
            "v": [1, 2],
        }
    )
    filled = tools.fill_missing_dates(given)
    assert len(filled) == 6
    assert set(filled["where"]) == {"a", "b"}


def test_fill_missing_dates_keeps_the_values_of_a_timezone_aware_source():
    """A source stamped in UTC, as rki is, must not lose every value.

    The daily range the frame is reindexed on is naive: a tz-aware index
    would match none of its days.
    """
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2020-03-02T17:00:00+0000", "2020-03-04T17:00:00+0000"]
            ),
            "where": ["a", "a"],
            "v": [1, 2],
        }
    )
    filled = tools.fill_missing_dates(given)
    assert len(filled) == 3
    assert list(filled["v"].fillna(-1)) == [1, -1, 2]


def test_fill_missing_dates_does_not_propagate_values():
    """An inserted day is NaN : a value carried over would be cumulated twice."""
    given = pd.DataFrame(
        {
            "date": [datetime.date(2020, 1, 1), datetime.date(2020, 1, 3)],
            "where": ["a", "a"],
            "v": [5, 7],
        }
    )
    filled = tools.fill_missing_dates(given)
    assert pd.isna(filled["v"].iloc[1])


def test_fill_missing_dates_rejects_a_non_dataframe():
    with pytest.raises(PyvoaError):
        tools.fill_missing_dates("not a dataframe")


@pytest.mark.parametrize("kwargs", [{"date_field": "nope"}, {"loc_field": "nope"}])
def test_fill_missing_dates_rejects_unknown_columns(kwargs):
    given = pd.DataFrame(
        {"date": [datetime.date(2020, 1, 1)], "where": ["a"], "v": [1]}
    )
    with pytest.raises(PyvoaError):
        tools.fill_missing_dates(given, **kwargs)


def test_fill_missing_dates_rejects_reversed_boundaries():
    given = pd.DataFrame(
        {"date": [datetime.date(2020, 1, 1)], "where": ["a"], "v": [1]}
    )
    with pytest.raises(PyvoaError):
        tools.fill_missing_dates(
            given, d1=datetime.date(2020, 1, 4), d2=datetime.date(2020, 1, 1)
        )


def test_return_nonan_dates_pandas_drops_trailing_empty_dates():
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
            "v": [1.0, 2.0, np.nan],
        }
    )
    trimmed = tools.return_nonan_dates_pandas(given, "v")
    assert trimmed["date"].max() == pd.Timestamp("2020-01-02")


def test_return_nonan_dates_pandas_drops_leading_empty_dates():
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
            "v": [np.nan, 1.0, 2.0],
        }
    )
    trimmed = tools.return_nonan_dates_pandas(given, "v")
    assert trimmed["date"].min() == pd.Timestamp("2020-01-02")


def test_return_nonan_dates_pandas_drops_several_leading_empty_dates():
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]
            ),
            "v": [np.nan, np.nan, np.nan, 1.0],
        }
    )
    trimmed = tools.return_nonan_dates_pandas(given, "v")
    assert list(trimmed["date"]) == [pd.Timestamp("2020-01-04")]


def test_return_nonan_dates_pandas_trims_both_ends():
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]
            ),
            "v": [np.nan, 1.0, 2.0, np.nan],
        }
    )
    trimmed = tools.return_nonan_dates_pandas(given, "v")
    assert list(trimmed["date"]) == [
        pd.Timestamp("2020-01-02"),
        pd.Timestamp("2020-01-03"),
    ]


def test_return_nonan_dates_pandas_keeps_a_clean_frame_intact():
    """Nothing to trim must mean nothing trimmed."""
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
            "v": [1.0, 2.0, 3.0],
        }
    )
    trimmed = tools.return_nonan_dates_pandas(given, "v")
    assert len(trimmed) == 3


def test_return_nonan_dates_pandas_keeps_interior_gaps():
    """Only the edges are trimmed, a hole in the middle is data."""
    given = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
            "v": [1.0, np.nan, 3.0],
        }
    )
    trimmed = tools.return_nonan_dates_pandas(given, "v")
    assert len(trimmed) == 3


# --------------------------------------------------------------------------
# list helpers
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "lst1, lst2, expected",
    [
        (["a"], ["a", "b"], True),
        (["a", "b"], ["a", "b"], True),
        (["a", "z"], ["a", "b"], False),
        ([], ["a"], True),
    ],
)
def test_testsublist(lst1, lst2, expected):
    assert tools.testsublist(lst1, lst2) is expected


def test_flat_list_flattens_one_level_and_keeps_scalars():
    assert tools.flat_list([["a", "b"], "c", ["d"]]) == ["a", "b", "c", "d"]


@pytest.mark.parametrize(
    "given, expected",
    [([1, 2], True), ([[1], [2]], True), ([[1], 2], False), ([], True)],
)
def test_all_or_none_lists(given, expected):
    assert tools.all_or_none_lists(given) is expected


# --------------------------------------------------------------------------
# numeric / geometric helpers
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "a_min, a_max, expected",
    [
        (3, 7, (3.0, 7.0)),
        (0, 0, (-1, 1)),
        (-5, 120, (-10, 120)),
    ],
)
def test_min_max_range(a_min, a_max, expected):
    assert tools.min_max_range(a_min, a_max) == expected


def test_min_max_range_widens_a_degenerate_interval():
    low, high = tools.min_max_range(5, 5)
    assert low < 5 < high


def test_wgs84_to_web_mercator_maps_the_origin_to_the_origin():
    x, y = tools.wgs84_to_web_mercator((0, 0))
    assert x == 0
    assert y == pytest.approx(0, abs=1e-6)


def test_wgs84_to_web_mercator_clamps_the_south_pole():
    """Latitude -90 is infinite in Mercator, the code clamps it to -89.99."""
    _, y_pole = tools.wgs84_to_web_mercator((0, -90))
    _, y_clamp = tools.wgs84_to_web_mercator((0, -89.99))
    assert np.isfinite(y_pole)
    assert y_pole == pytest.approx(y_clamp)


def test_get_polycoords_returns_a_ring_for_a_polygon():
    polygon = sg.Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    coords = tools.get_polycoords({"geometry": polygon})
    assert isinstance(coords[0], tuple)
    assert coords[0] == coords[-1]  # closed ring


def test_get_polycoords_returns_one_ring_per_part_for_a_multipolygon():
    multi = sg.MultiPolygon(
        [
            sg.Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]),
            sg.Polygon([(2, 2), (3, 2), (3, 3), (2, 3)]),
        ]
    )
    coords = tools.get_polycoords({"geometry": multi})
    assert len(coords) == 2
    assert all(isinstance(ring, list) for ring in coords)


def test_convertmercator_reprojects_and_keeps_the_attributes():
    frame = gpd.GeoDataFrame(
        {"name": ["x", "y"]},
        geometry=[
            sg.Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]),
            sg.MultiPolygon(
                [
                    sg.Polygon([(2, 2), (3, 2), (3, 3), (2, 3)]),
                    sg.Polygon([(4, 4), (5, 4), (5, 5), (4, 5)]),
                ]
            ),
        ],
        crs="epsg:4326",
    )
    converted = tools.convertmercator(frame)
    assert converted.crs == "epsg:3857"
    assert list(converted["name"]) == ["x", "y"]
    assert converted.geometry.iloc[0].bounds[0] == pytest.approx(0)


def test_getnonnegfunc_leaves_a_monotonic_series_untouched():
    given = pd.DataFrame({"where": ["a"] * 4, "v": [0.0, 5.0, 10.0, 20.0]})
    assert list(tools.getnonnegfunc(given, "v")["v"]) == [0.0, 5.0, 10.0, 20.0]


def test_getnonnegfunc_rewrites_a_series_containing_a_drop():
    given = pd.DataFrame({"where": ["a"] * 4, "v": [0.0, 10.0, 5.0, 20.0]})
    rebuilt = tools.getnonnegfunc(given, "v")
    assert len(rebuilt) == 4
    # the trailing value is an anchor and must be preserved
    assert rebuilt["v"].iloc[-1] == 20.0
    assert list(rebuilt["v"]) != [0.0, 10.0, 5.0, 20.0]


def test_getnonnegfunc_handles_several_locations():
    given = pd.DataFrame(
        {"where": ["a", "a", "b", "b"], "v": [0.0, 5.0, 0.0, 7.0]}
    )
    rebuilt = tools.getnonnegfunc(given, "v")
    assert set(rebuilt["where"]) == {"a", "b"}


def test_getnonnegfunc_rejects_a_list_of_variables():
    given = pd.DataFrame({"where": ["a"], "v": [1.0]})
    with pytest.raises(PyvoaError):
        tools.getnonnegfunc(given, ["v", "w"])


# --------------------------------------------------------------------------
# caching : pickles and downloads
# --------------------------------------------------------------------------

def test_dumppkl_then_readpkl_round_trip(cache_dir):
    payload = {"a": [1, 2, 3]}
    tools.dumppkl("sample.pkl", payload)
    assert (cache_dir / "sample.pkl").exists()
    assert tools.readpkl("sample.pkl") == payload


def test_dumppkl_creates_the_cache_directory(tmp_path, monkeypatch):
    target = tmp_path / "does-not-exist-yet"
    monkeypatch.setattr(tools, "pklpath", str(target))
    tools.dumppkl("sample.pkl", [1])
    assert (target / "sample.pkl").exists()


def test_dumppkl_requires_both_arguments(cache_dir):
    with pytest.raises(PyvoaError):
        tools.dumppkl(None, [1])
    with pytest.raises(PyvoaError):
        tools.dumppkl("sample.pkl", None)


def test_readpkl_requires_a_filename(cache_dir):
    with pytest.raises(PyvoaError):
        tools.readpkl(None)


def test_readpkl_reports_a_missing_file(cache_dir):
    with pytest.raises(PyvoaError) as excinfo:
        tools.readpkl("never-written.pkl")
    assert "not found" in str(excinfo.value)


def test_readpkl_reports_a_corrupted_file(cache_dir):
    (cache_dir / "broken.pkl").write_bytes(b"this is not a pickle")
    with pytest.raises(PyvoaError):
        tools.readpkl("broken.pkl")


class _FakeResponse:
    def __init__(self, content, ok=True, status_code=None):
        self.content = content
        self.ok = ok
        self.status_code = status_code or (200 if ok else 503)

    def raise_for_status(self):
        if not self.ok:
            raise tools.requests.exceptions.HTTPError("503 Service Unavailable")


@pytest.fixture(autouse=True)
def _no_pause_between_tries(monkeypatch):
    # a server answering 429 or 5xx is tried again after a pause: none here
    monkeypatch.setattr(tools, "DOWNLOAD_RETRY_PAUSES", (0, 0))


def test_get_local_from_url_downloads_and_caches(cache_dir, monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return _FakeResponse(b"x" * 2000)

    monkeypatch.setattr(tools.requests, "get", fake_get)

    first = tools.get_local_from_url("https://example.org/data.csv")
    assert len(calls) == 1
    with open(first, "rb") as handle:
        assert handle.read() == b"x" * 2000

    # second call is served from the cache, no further download
    second = tools.get_local_from_url("https://example.org/data.csv")
    assert second == first
    assert len(calls) == 1


def test_get_local_from_url_redownloads_a_too_small_cached_file(cache_dir, monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return _FakeResponse(b"y" * 2000)

    monkeypatch.setattr(tools.requests, "get", fake_get)

    # a cached file below the 1000 characters threshold is considered empty
    tools.get_local_from_url("https://example.org/small.csv")
    calls.clear()
    monkeypatch.setattr(
        tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"z" * 2000)
    )
    path = tools.get_local_from_url("https://example.org/small.csv")
    with open(path, "wb") as handle:
        handle.write(b"tiny")

    tools.get_local_from_url("https://example.org/small.csv")
    with open(path, "rb") as handle:
        assert len(handle.read()) == 2000


def test_get_local_from_url_uses_a_distinct_file_per_url(cache_dir, monkeypatch):
    monkeypatch.setattr(
        tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"x" * 2000)
    )
    first = tools.get_local_from_url("https://example.org/a.csv")
    second = tools.get_local_from_url("https://example.org/b.csv")
    assert first != second


def test_get_local_from_url_does_not_cache_an_error_page(cache_dir, monkeypatch):
    # Zenodo under load answers with an html page longer than the 1000
    # characters threshold: cached, it would stand for the data for good
    error_page = b"<!DOCTYPE html>" + b" " * 2000
    monkeypatch.setattr(
        tools.requests, "get", lambda url, **kwargs: _FakeResponse(error_page, ok=False)
    )
    with pytest.raises(PyvoaError):
        tools.get_local_from_url("https://zenodo.org/records/1/files/data.csv")
    assert list(cache_dir.iterdir()) == []

    monkeypatch.setattr(
        tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"x" * 2000)
    )
    path = tools.get_local_from_url("https://zenodo.org/records/1/files/data.csv")
    with open(path, "rb") as handle:
        assert handle.read() == b"x" * 2000


def test_a_download_gives_up_after_a_timeout(cache_dir, monkeypatch):
    # without one, a server that stops answering hangs the session
    seen = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: seen.append(kwargs.get("timeout")) or _FakeResponse(b"x" * 2000),
    )
    tools.get_local_from_url("https://example.org/data.csv")
    assert seen and all(t == tools.DOWNLOAD_TIMEOUT for t in seen)


def test_a_download_cut_short_leaves_no_file_in_the_cache(cache_dir, monkeypatch):
    # a truncated file of more than 1000 characters would be taken for the
    # data for good in archive mode: the file is written aside then renamed
    class _Broken(_FakeResponse):
        @property
        def content(self):
            raise OSError("connection reset while reading")

        @content.setter
        def content(self, value):
            pass

    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _Broken(b""))
    with pytest.raises(PyvoaError):
        tools.get_local_from_url("https://zenodo.org/records/1/files/data.csv")
    assert list(cache_dir.iterdir()) == []

    monkeypatch.setattr(
        tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"x" * 2000)
    )
    path = tools.get_local_from_url("https://zenodo.org/records/1/files/data.csv")
    assert [p.name for p in cache_dir.iterdir() if p.name.endswith(".part")] == []
    with open(path, "rb") as handle:
        assert handle.read() == b"x" * 2000


def test_two_downloads_of_one_file_at_once_do_not_write_into_each_other(cache_dir, monkeypatch):
    # a second process downloads the file while the first renames its copy:
    # with one name aside for both, the second wrote into the first's copy
    url = "https://zenodo.org/records/1/files/data.csv"
    answers = iter([b"a" * 2000, b"b" * 3000])
    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _FakeResponse(next(answers)))
    real, renamed = os.replace, []

    def replace(src, dst):
        renamed.append(src)
        if len(renamed) == 1:
            tools.get_local_from_url(url)
        real(src, dst)

    monkeypatch.setattr(tools.os, "replace", replace)
    path = tools.get_local_from_url(url)
    assert len(set(renamed)) == 2
    assert [p.name for p in cache_dir.iterdir()] == [os.path.basename(path)]
    with open(path, "rb") as handle:
        assert handle.read() == b"a" * 2000


def test_a_write_that_fails_leaves_nothing_aside(cache_dir, monkeypatch):
    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"x" * 2000))

    def replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(tools.os, "replace", replace)
    with pytest.raises(PyvoaError):
        tools.get_local_from_url("https://zenodo.org/records/1/files/data.csv")
    assert list(cache_dir.iterdir()) == []


def test_a_file_from_the_archive_with_another_checksum_is_refused(cache_dir, monkeypatch):
    # the release names the files it reads by their checksum: a file Zenodo
    # gives with another content is never used, nor stored
    good, bad = b"x" * 2000, b"y" * 2000
    monkeypatch.setattr(tools, "archive_checksums",
                        lambda: {"1/data.csv": hashlib.md5(good).hexdigest()})
    url = "https://zenodo.org/records/1/files/data.csv?download=1"
    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _FakeResponse(bad))
    with pytest.raises(PyvoaError, match="not the one this release of pyvoa reads"):
        tools.get_local_from_url(url)
    assert list(cache_dir.iterdir()) == []

    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _FakeResponse(good))
    with open(tools.get_local_from_url(url), "rb") as handle:
        assert handle.read() == good


def test_a_geographic_file_is_checked_under_its_name_in_the_bulk(cache_dir, monkeypatch):
    url = "https://example.org/geometry.json"
    bulk = re.search(r"api/records/(\d+)/files", inspect.getsource(tools.get_local_from_url)).group(1)
    name = "example.org_" + str(zlib.crc32(url.encode()))
    monkeypatch.setattr(tools, "archive_checksums", lambda: {f"{bulk}/{name}": "0" * 32})
    asked = []
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, **kwargs: asked.append(url) or _FakeResponse(b"x" * 2000))
    with pytest.raises(PyvoaError, match=f"{name} of Zenodo record {bulk}"):
        tools.get_local_from_url(url)
    assert asked == [f"https://zenodo.org/api/records/{bulk}/files/{name}/content"]


def test_a_file_the_release_does_not_name_is_not_checked(cache_dir, monkeypatch):
    # a provider's file, read live, or a record deposited after the release
    monkeypatch.setattr(tools, "archive_checksums", lambda: {"1/data.csv": "0" * 32})
    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"x" * 2000))
    tools.get_local_from_url("https://example.org/data.csv", live=True)
    tools.get_local_from_url("https://zenodo.org/records/2/files/data.csv")
    # nor are their stored copies read
    read = []
    monkeypatch.setattr(tools, "file_md5", lambda path: read.append(path))
    tools.get_local_from_url("https://example.org/data.csv", live=True)
    tools.get_local_from_url("https://zenodo.org/records/2/files/data.csv")
    assert read == []


def _bulk_address(name):
    bulk = re.search(r"api/records/(\d+)/files", inspect.getsource(tools.get_local_from_url)).group(1)
    return f"{bulk}/{name}", f"https://zenodo.org/api/records/{bulk}/files/{name}/content"


@pytest.mark.parametrize("url", ["https://zenodo.org/records/1/files/data.csv?download=1",
                                 "https://example.org/geometry.json"])
def test_a_stored_copy_that_is_not_the_archived_file_is_downloaded_again(
    cache_dir, monkeypatch, capsys, url,
):
    # an older release stored a provider's page under the archive's name (a
    # geography read live before 23 October 2026, a page read when Zenodo
    # failed): no download ever replaced it, reload=True included
    good, bad = b"x" * 2000, b"y" * 2000
    name = re.sub(r"https://([^/]+)/.*", r"\1", url) + "_" + str(zlib.crc32(url.encode()))
    key, address = ("1/data.csv", url) if "zenodo" in url else _bulk_address(name)
    monkeypatch.setattr(tools, "archive_checksums", lambda: {key: hashlib.md5(good).hexdigest()})
    (cache_dir / name).write_bytes(bad)
    asked = []
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, **kwargs: asked.append(url) or _FakeResponse(good))
    tools.set_verbose_mode(1)
    capsys.readouterr()
    path = tools.get_local_from_url(url)
    assert "Downloading it again" in capsys.readouterr().out
    assert asked == [address]
    with open(path, "rb") as handle:
        assert handle.read() == good
    tools.get_local_from_url(url)
    assert asked == [address]


@pytest.mark.parametrize("failure", ["unreachable", "failing"])
def test_a_stored_copy_that_differs_is_not_used_even_when_the_archive_fails(
    cache_dir, monkeypatch, failure,
):
    url = "https://zenodo.org/records/1/files/data.csv"
    monkeypatch.setattr(tools, "archive_checksums", lambda: {"1/data.csv": "0" * 32})
    (cache_dir / ("zenodo.org_" + str(zlib.crc32(url.encode())))).write_bytes(b"y" * 2000)

    def get(url, **kwargs):
        if failure == "unreachable":
            raise tools.requests.exceptions.ConnectionError("unreachable")
        return _FakeResponse(b"<html>", ok=False, status_code=500)

    monkeypatch.setattr(tools.requests, "get", get)
    with pytest.raises(PyvoaError):
        tools.get_local_from_url(url)


def test_a_stored_copy_is_read_in_full_once_in_a_session(cache_dir, monkeypatch):
    url = "https://zenodo.org/records/1/files/data.csv"
    good = b"x" * 2000
    monkeypatch.setattr(tools, "archive_checksums", lambda: {"1/data.csv": hashlib.md5(good).hexdigest()})
    path = cache_dir / ("zenodo.org_" + str(zlib.crc32(url.encode())))
    path.write_bytes(good)

    def get(url, **kwargs):
        raise AssertionError("a good copy is not downloaded again")

    monkeypatch.setattr(tools.requests, "get", get)
    real, read = tools.file_md5, []
    monkeypatch.setattr(tools, "file_md5", lambda p: read.append(p) or real(p))
    for _ in range(3):
        assert tools.get_local_from_url(url) == str(path)
    assert len(read) == 1
    # written anew, by another process: read again
    os.utime(path, (1_700_000_000, 1_700_000_000))
    tools.get_local_from_url(url)
    assert len(read) == 2


def test_every_archived_file_a_descriptor_reads_has_its_checksum():
    # archive.json is written by scripts/archive_manifest.py
    data = os.path.join(os.path.dirname(tools.__file__), "data")
    missing = []
    for name in sorted(os.listdir(data)):
        if name.endswith(".json"):
            with open(os.path.join(data, name), encoding="utf-8") as handle:
                for dataset in json.load(handle)["datasets"]:
                    record, file = tools.zenodo_file(dataset["urldata"])
                    if record and f"{record}/{file}" not in tools.archive_checksums():
                        missing.append((name, dataset["urldata"]))
    assert missing == [], "run python -I scripts/archive_manifest.py"


def test_an_unreachable_source_falls_back_on_the_stored_copy_with_its_date(
    cache_dir, monkeypatch, capsys,
):
    monkeypatch.setattr(
        tools.requests, "get", lambda url, **kwargs: _FakeResponse(b"x" * 2000)
    )
    first = tools.get_local_from_url("https://example.org/live.csv", 10, live=True)
    # an expired copy, and a source that no longer answers
    os.utime(first, (1_700_000_000, 1_700_000_000))

    def unreachable(url, **kwargs):
        raise tools.requests.exceptions.ConnectionError("unreachable")

    monkeypatch.setattr(tools.requests, "get", unreachable)
    tools.set_verbose_mode(1)
    capsys.readouterr()
    again = tools.get_local_from_url("https://example.org/live.csv", 10, live=True)
    out = capsys.readouterr().out
    assert again == first
    assert "Cannot reach" in out and "2023-11-1" in out


def _zenodo_answers(status, calls):
    def fake_get(url, **kwargs):
        calls.append(url)
        if "zenodo.org" in url:
            return _FakeResponse(b"<html>" + b" " * 2000, ok=status < 400, status_code=status)
        return _FakeResponse(b"live" * 600)
    return fake_get


def test_a_failing_archive_is_never_replaced_by_the_provider(cache_dir, monkeypatch):
    # Zenodo answered 500 on CI: pyvoa read the provider's live page instead,
    # and cached it under the archive's name, for good
    calls = []
    monkeypatch.setattr(tools.requests, "get", _zenodo_answers(500, calls))
    with pytest.raises(PyvoaError):
        tools.get_local_from_url("https://example.org/data.csv")
    assert calls and all("zenodo.org" in u for u in calls)
    assert len(calls) == 1 + len(tools.DOWNLOAD_RETRY_PAUSES)
    assert list(cache_dir.iterdir()) == []


def test_a_file_the_archive_lacks_is_read_from_its_provider(cache_dir, monkeypatch):
    calls = []
    monkeypatch.setattr(tools.requests, "get", _zenodo_answers(404, calls))
    path = tools.get_local_from_url("https://example.org/data.csv")
    assert calls[-1] == "https://example.org/data.csv"
    with open(path, "rb") as handle:
        assert handle.read().startswith(b"live")


def _http_answer(url, status, content=b""):
    """Return a real requests answer, whose raise_for_status says what requests says."""
    answer = tools.requests.models.Response()
    answer.status_code = status
    answer.reason = {404: "NOT FOUND", 429: "TOO MANY REQUESTS",
                     500: "INTERNAL SERVER ERROR"}.get(status, "OK")
    answer.url = url
    answer._content = content
    return answer


def test_a_failing_archive_is_named_with_its_status(cache_dir, monkeypatch):
    # the error named the provider's address and blamed the internet
    # connection, while Zenodo had answered 500
    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: _http_answer(url, 500))
    with pytest.raises(PyvoaError) as excinfo:
        tools.get_local_from_url("https://example.org/data.csv")
    message = str(excinfo.value)
    assert "https://example.org/data.csv, through its archive https://zenodo.org/api/records/" in message
    assert "500 Server Error: INTERNAL SERVER ERROR for url: https://zenodo.org/" in message


def _ci_rerun_pattern():
    """Return the pattern of the errors the network jobs of the CI run again."""
    workflow = os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "ci.yml")
    with open(workflow, encoding="utf-8") as handle:
        found = re.search(r"^\s*ZENODO_FAILING: '(.+)'$", handle.read(), re.MULTILINE)
    assert found, "ci.yml no longer sets ZENODO_FAILING"
    return found.group(1).replace("''", "'")


def _error_of(monkeypatch, fake_get, url, live=False):
    monkeypatch.setattr(tools.requests, "get", fake_get)
    with pytest.raises(PyvoaError) as excinfo:
        tools.get_local_from_url(url, live=live)
    return f"{type(excinfo.value).__name__}: {excinfo.value}"


def test_the_ci_runs_a_test_again_only_when_zenodo_fails(cache_dir, monkeypatch):
    # pytest-rerunfailures matches --only-rerun against "<type>: <message>"
    # of the error the test raised, the PyvoaError of get_local_from_url
    pattern = _ci_rerun_pattern()

    def timeout(url, **kwargs):
        raise tools.requests.exceptions.ConnectTimeout(
            "HTTPSConnectionPool(host='zenodo.org', port=443): Max retries exceeded")

    zenodo_failing = [
        _error_of(monkeypatch, lambda url, **kwargs: _http_answer(url, 500),
                  "https://example.org/a.csv"),
        _error_of(monkeypatch, lambda url, **kwargs: _http_answer(url, 429),
                  "https://zenodo.org/records/1/files/b.csv?content"),
        _error_of(monkeypatch, timeout, "https://example.org/c.csv"),
    ]
    for error in zenodo_failing:
        assert re.search(pattern, error), error

    # a provider failing, or a file missing from the archive and gone
    # upstream, is a finding: never run again
    not_zenodo = [
        _error_of(monkeypatch, lambda url, **kwargs: _http_answer(url, 500),
                  "https://example.org/d.csv", live=True),
        _error_of(monkeypatch, lambda url, **kwargs: _http_answer(url, 404),
                  "https://example.org/e.csv"),
    ]
    for error in not_zenodo:
        assert not re.search(pattern, error), error


def test_an_overloaded_server_is_tried_again(cache_dir, monkeypatch):
    answers = [_FakeResponse(b"", ok=False, status_code=503), _FakeResponse(b"x" * 2000)]
    monkeypatch.setattr(tools.requests, "get", lambda url, **kwargs: answers.pop(0))
    path = tools.get_local_from_url("https://zenodo.org/records/1/files/data.csv")
    with open(path, "rb") as handle:
        assert handle.read() == b"x" * 2000


def test_live_mode_defaults_to_the_archive():
    assert tools.get_live_mode() is False


def test_set_live_mode_returns_the_new_value():
    assert tools.set_live_mode(True) is True
    assert tools.get_live_mode() is True
    assert tools.set_live_mode(False) is False


def test_get_local_from_url_redirects_to_the_archive_by_default(cache_dir, monkeypatch):
    """Out of live mode, any url is served by the frozen Zenodo record."""
    calls = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: calls.append(url) or _FakeResponse(b"x" * 2000),
    )
    tools.get_local_from_url("https://example.org/data.csv")
    assert len(calls) == 1
    # the archived filename embeds the original netloc, hence the startswith
    assert calls[0].startswith("https://zenodo.org/api/records/")


def test_get_local_from_url_keeps_the_original_url_in_live_mode(cache_dir, monkeypatch):
    calls = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: calls.append(url) or _FakeResponse(b"x" * 2000),
    )
    tools.get_local_from_url("https://example.org/data.csv", live=True)
    assert calls == ["https://example.org/data.csv"]


def test_get_local_from_url_reads_the_archive_whatever_the_global_mode(
    cache_dir, monkeypatch
):
    """Only the database parser follows the live mode, never geo.py."""
    calls = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: calls.append(url) or _FakeResponse(b"x" * 2000),
    )
    tools.set_live_mode(True)
    tools.get_local_from_url("https://example.org/data.csv")
    assert len(calls) == 1
    assert calls[0].startswith("https://zenodo.org/api/records/")


def test_get_local_from_url_ignores_the_expiration_out_of_live_mode(cache_dir, monkeypatch):
    """The archive never changes, so a negative expiration is not honoured."""
    calls = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: calls.append(url) or _FakeResponse(b"x" * 2000),
    )
    tools.get_local_from_url("https://example.org/data.csv", -1)
    tools.get_local_from_url("https://example.org/data.csv", -1)
    assert len(calls) == 1


def test_get_local_from_url_honours_the_expiration_in_live_mode(cache_dir, monkeypatch):
    """Upstream data do change, so the caller's expiration time is obeyed."""
    calls = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: calls.append(url) or _FakeResponse(b"x" * 2000),
    )
    tools.get_local_from_url("https://example.org/data.csv", -1, live=True)
    tools.get_local_from_url("https://example.org/data.csv", -1, live=True)
    assert len(calls) == 2


def test_get_local_from_url_live_argument_overrides_the_archive_mode(cache_dir, monkeypatch):
    """A file with no archived copy is fetched live, and kept up to date."""
    calls = []
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: calls.append(url) or _FakeResponse(b"x" * 2000),
    )
    assert tools.get_live_mode() is False
    tools.get_local_from_url("https://example.org/data.csv", -1, live=True)
    tools.get_local_from_url("https://example.org/data.csv", -1, live=True)
    assert calls == ["https://example.org/data.csv"] * 2


def test_get_local_from_url_caches_the_two_modes_apart(cache_dir, monkeypatch):
    """Switching mode must not make one source overwrite the other's file."""
    monkeypatch.setattr(
        tools.requests, "get",
        lambda url, **kwargs: _FakeResponse(b"x" * 2000),
    )
    archived = tools.get_local_from_url("https://example.org/data.csv")
    live = tools.get_local_from_url("https://upstream.example.org/data.csv", live=True)
    assert archived != live


def test_get_local_from_url_falls_back_when_nothing_is_archived(cache_dir, monkeypatch):
    """A database added after the last archive run has no zenodo copy."""
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if "zenodo.org" in url:
            return _FakeResponse(b"404: Not Found", ok=False, status_code=404)
        return _FakeResponse(b"live payload" + b"x" * 2000)

    monkeypatch.setattr(tools.requests, "get", fake_get)

    path = tools.get_local_from_url("https://example.org/brand-new.csv")
    assert len(calls) == 2
    assert calls[0].startswith("https://zenodo.org/api/records/")
    assert calls[1] == "https://example.org/brand-new.csv"
    with open(path, "rb") as handle:
        assert handle.read().startswith(b"live payload")


def test_get_local_from_url_falls_back_on_a_too_small_archive(cache_dir, monkeypatch):
    """An archived answer below the threshold is an error page, not data."""
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if "zenodo.org" in url:
            return _FakeResponse(b"{}")  # ok, but far too short to be data
        return _FakeResponse(b"y" * 2000)

    monkeypatch.setattr(tools.requests, "get", fake_get)
    tools.get_local_from_url("https://example.org/tiny-archive.csv")
    assert len(calls) == 2


def test_get_local_from_url_reports_a_connection_failure(cache_dir, monkeypatch):
    def fake_get(url, **kwargs):
        raise tools.requests.exceptions.RequestException("no route to host")

    monkeypatch.setattr(tools.requests, "get", fake_get)
    with pytest.raises(PyvoaError) as excinfo:
        tools.get_local_from_url("https://example.org/unreachable.csv")
    assert "Cannot access" in str(excinfo.value)


# --------------------------------------------------------------------------
# messages and error display
# --------------------------------------------------------------------------

def test_dotdict_supports_attribute_access():
    d = tools.dotdict({"a": 1})
    assert d.a == 1
    d.b = 2
    assert d["b"] == 2
    del d.b
    assert "b" not in d
    assert d.missing is None


def test_pyvoaerror_is_a_real_exception():
    assert issubclass(PyvoaError, Exception)


def test_pyvoaerror_keeps_its_message():
    error = PyvoaError("something went wrong")
    assert str(error) == "something went wrong"


def test_pyvoaerror_joins_several_arguments():
    error = PyvoaError("bad location:", "France")
    assert str(error) == "bad location: France"


def test_pyvoaerror_displays_a_banner(capsys):
    PyvoaError("visible message")
    out = capsys.readouterr().out
    assert "PYVOA Error" in out
    assert "visible message" in out


def test_pyvoawarning_is_shown_only_when_verbose(capsys):
    tools.set_verbose_mode(0)
    tools.PyvoaWarning("hidden warning")
    assert "hidden warning" not in capsys.readouterr().out

    tools.set_verbose_mode(1)
    tools.PyvoaWarning("shown warning")
    assert "shown warning" in capsys.readouterr().out


def test_pyvoainfo_is_shown_only_in_debug_mode(capsys):
    tools.set_verbose_mode(1)
    tools.PyvoaInfo("hidden info")
    assert "hidden info" not in capsys.readouterr().out

    tools.set_verbose_mode(2)
    tools.PyvoaInfo("shown info")
    assert "shown info" in capsys.readouterr().out


def test_blinking_centered_text_falls_back_to_a_default_width(capsys, monkeypatch):
    def no_terminal(*args, **kwargs):
        raise OSError("not a terminal")

    monkeypatch.setattr(tools.shutil, "get_terminal_size", no_terminal)
    tools.blinking_centered_text("TITLE", "body")
    assert "body" in capsys.readouterr().out


def test_error_display_works_without_a_tty():
    """Regression test for the missing ``shutil`` import.

    Outside a TTY the terminal-size lookup takes its fallback branch. It used
    to raise ``UnboundLocalError: cannot access local variable 'shutil'``,
    hiding the real error. Run in a subprocess with the streams redirected so
    that there is genuinely no controlling terminal.
    """
    script = (
        "import pyvoa.tools as t\n"
        "try:\n"
        "    t.check_valid_date('2020-05-01')\n"
        "except t.PyvoaError as e:\n"
        "    print('CAUGHT', e)\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert "UnboundLocalError" not in completed.stderr
    assert "NameError" not in completed.stderr
    assert "CAUGHT" in completed.stdout
    assert "PYVOA Error" in completed.stdout


# --------------------------------------------------------------------------
# remaining public helpers and branches
# --------------------------------------------------------------------------

def test_debug_prints_the_value_and_the_message(capsys):
    tools.debug([1, 2], "a label")
    out = capsys.readouterr().out
    assert "a label" in out
    assert "[1, 2]" in out


def test_debug_works_without_a_message(capsys):
    tools.debug("a value")
    assert "a value" in capsys.readouterr().out


def test_kwargs_keyvaluestesting_accepts_a_list_of_values():
    given = {"a": ["x", "y"]}
    expected = {"a": ["x", "y"], "b": ""}
    assert tools.kwargs_keyvaluestesting(given, expected, None, "ctx.") is True


def test_kwargs_keyvaluestesting_rejects_a_bad_value_inside_a_list():
    given = {"a": ["x", "unknown"]}
    expected = {"a": ["x", "y"], "b": ""}
    with pytest.raises(PyvoaError):
        tools.kwargs_keyvaluestesting(given, expected, None, "ctx.")


class _FakeHead:
    def __init__(self, status_code):
        self.status_code = status_code


def test_exists_from_url_is_true_for_a_reachable_url(monkeypatch):
    monkeypatch.setattr(tools.requests, "head", lambda url: _FakeHead(200))
    assert tools.exists_from_url("https://example.org/data.csv") is True


def test_exists_from_url_is_false_for_a_missing_url(monkeypatch):
    monkeypatch.setattr(tools.requests, "head", lambda url: _FakeHead(404))
    assert tools.exists_from_url("https://example.org/nope.csv") is False


@pytest.mark.parametrize(
    "a_min, a_max",
    [(0, 250), (-250, 0), (-90, -10), (0.002, 0.05)],
)
def test_min_max_range_brackets_the_data(a_min, a_max):
    low, high = tools.min_max_range(a_min, a_max)
    assert low <= a_min
    assert high >= a_max


def test_blinking_centered_text_renders_html_in_a_notebook(monkeypatch):
    """In a notebook the banner is displayed as HTML rather than ANSI."""
    displayed = []

    class _Shell:
        pass

    _Shell.__name__ = "ZMQInteractiveShell"

    monkeypatch.setattr(tools, "get_ipython", lambda: _Shell(), raising=False)

    import IPython.display

    monkeypatch.setattr(
        IPython.display, "display", lambda obj: displayed.append(obj)
    )

    tools.blinking_centered_text(
        "PYVOA Error !", "a notebook message", blinking=True, bg_color="red"
    )

    assert len(displayed) == 1
    html = displayed[0].data
    assert "a notebook message" in html
    assert "animation: blink" in html
    assert "#C0392B" in html  # the red of the colour map


def test_blinking_centered_text_html_has_no_animation_when_not_blinking(monkeypatch):
    displayed = []

    class _Shell:
        pass

    _Shell.__name__ = "ZMQInteractiveShell"

    monkeypatch.setattr(tools, "get_ipython", lambda: _Shell(), raising=False)

    import IPython.display

    monkeypatch.setattr(
        IPython.display, "display", lambda obj: displayed.append(obj)
    )

    tools.blinking_centered_text("PYVOA Info !", "calm message", blinking=False)

    assert "animation: blink" not in displayed[0].data


def test_convertmercator_keeps_a_location_with_an_empty_geometry():
    """An empty geometry is falsy: it must not make the location vanish."""
    given = gpd.GeoDataFrame(
        {"where": ["a", "b"]},
        geometry=[sg.box(0, 0, 1, 1), sg.Polygon()], crs="epsg:4326",
    )
    converted = tools.convertmercator(given)
    assert list(converted["where"]) == ["a", "b"]
    assert converted.geometry.iloc[1].is_empty


def test_shorten_locations_cuts_a_long_name_only():
    given = pd.Series(["France", "Northern Mariana Islands"])
    assert list(tools.shorten_locations(given, 20)) == [
        "France", "Northern Mariana Isl..."]


def test_shorten_locations_keeps_whole_two_names_it_would_merge():
    """A chart groups its series by label: two places must not share one."""
    given = pd.Series(["Neustadt A.D. Aisch", "Neustadt A.D. Waldnaab", "Berlin"])
    assert list(tools.shorten_locations(given, 10)) == [
        "Neustadt A.D. Aisch", "Neustadt A.D. Waldnaab", "Berlin"]


def test_shorten_locations_keeps_the_order_of_a_categorical():
    given = pd.Series(pd.Categorical(
        ["Northern Mariana Islands", "France"],
        categories=["Northern Mariana Islands", "France"], ordered=True))
    cut = tools.shorten_locations(given, 10)
    assert list(cut.cat.categories) == ["Northern M...", "France"]
    assert cut.cat.ordered


def test_rank_locations_breaks_ties_by_name_whatever_the_dtype():
    frame = pd.DataFrame({
        "where": pd.Categorical(["Oicha", "Bambu", "Rwampara", "Adja", "Nia Nia"],
                                categories=["Rwampara", "Oicha", "Nia Nia", "Bambu", "Adja"]),
        "v": [2.0, 2.0, 13.0, float("nan"), 1.0],
    })
    ranked = tools.rank_locations(frame, "v")
    # equal values by name, not by the order of the categories; missing last
    assert list(ranked["where"].astype(str)) == ["Rwampara", "Bambu", "Oicha", "Nia Nia", "Adja"]
    assert list(ranked.index) == [0, 1, 2, 3, 4]


def test_gather_others_keeps_the_first_and_sums_the_rest_in_white():
    frame = pd.DataFrame({"where": ["A", "B", "C", "D"], "code": ["A", "B", "C", "D"],
                          "v": [1.0, 9.0, 3.0, 5.0], "colors": ["#a", "#b", "#c", "#d"]})
    out = tools.gather_others(frame, "v", 2)
    # B and D kept, A and C summed, ranked among them by value
    assert list(out["where"]) == ["B", "D", "SumOthers"]
    assert list(out["v"]) == [9.0, 5.0, 4.0]
    assert list(out["colors"]) == ["#b", "#d", "#FFFFFF"]
    assert out["code"].iloc[-1] == "SumOthers"
    # nothing left over, no empty slice
    assert list(tools.gather_others(frame, "v", 4)["where"]) == ["B", "D", "C", "A"]


def test_gather_others_gathers_the_slices_under_minshare_whatever_their_rank():
    frame = pd.DataFrame({"where": ["A", "B", "C", "D", "E"], "code": ["A", "B", "C", "D", "E"],
                          "v": [60.0, 37.0, 1.5, 1.0, 0.5], "colors": ["#a", "#b", "#c", "#d", "#e"]})
    out = tools.gather_others(frame, "v", 12, tools.PIE_MINSHARE)
    # C, D and E are each under 2 % of 100: one white slice of 3, ranked last
    assert list(out["where"]) == ["A", "B", "SumOthers"]
    assert list(out["v"]) == [60.0, 37.0, 3.0]
    assert out["colors"].iloc[-1] == "#FFFFFF"
    # the cap still applies on top of the share
    assert list(tools.gather_others(frame, "v", 1, tools.PIE_MINSHARE)["where"]) == ["A", "SumOthers"]
    # no share without it: every location kept, as a histogram by value keeps them
    assert len(tools.gather_others(frame, "v", 12)) == 5


def test_gather_others_leaves_no_empty_slice_on_a_pie():
    frame = pd.DataFrame({"where": ["A", "B", "C", "D"], "v": [8.0, 3.0, 0.0, 0.0]})
    # C and D, at zero, are not drawn: no 0.0 % slice on the pie
    assert list(tools.gather_others(frame, "v", 12, tools.PIE_MINSHARE)["where"]) == ["A", "B"]
    # a histogram by value counts them still
    assert list(tools.gather_others(frame, "v", 2)["where"]) == ["A", "B", "SumOthers"]


def test_gather_others_ignores_minshare_without_a_positive_total():
    frame = pd.DataFrame({"where": ["A", "B"], "v": [1.0, -3.0]})
    assert list(tools.gather_others(frame, "v", 12, 0.02)["where"]) == ["A", "B"]


@pytest.mark.parametrize("given, shown", [
    ("ΑΙΤΩΛΟΑΚΑΡΝΑΝΙΑΣ", "Αιτωλοακαρνανιας"),
    ("Bouches-du-Rhône", "Bouches-du-Rhône"),
    ("Meißen", "Meißen"),
    (None, None),
])
def test_a_name_is_shown_as_the_geography_writes_it_unless_in_capitals(given, shown):
    assert tools.shown_name(given) == shown


def test_the_default_cut_leaves_every_french_department_whole():
    # 20 cut "Alpes-de-Haute-Provence" and "Territoire de Belfort" in the
    # paper's Fig. 4 (reviewer 2, point 11)
    from pyvoa.kwargs_options import InputOption

    default = InputOption().d_graphicsinput_args["maxlettersdisplayed"]
    assert default == 25
    names = pd.Series(["Alpes-de-Haute-Provence", "Territoire de Belfort",
                       "Collectivités d'outre-mer"])
    assert list(tools.shorten_locations(names, default)) == list(names)


def test_shorten_locations_never_cuts_below_five_letters():
    assert list(tools.shorten_locations(pd.Series(["Luxembourg"]), 2)) == ["Luxem..."]


@pytest.mark.parametrize(
    "value, expected",
    [
        (54_900_000, "5.49×10⁷"),
        (570, "570"),
        (1449.6, "1.45×10³"),
        (0.0123, "0.0123"),
        (-38_000, "-3.80×10⁴"),
        (4.5, "4.5"),
        (-12.34, "-12.3"),
        # the plain range, 0.001 to 999, judged on the rounded value
        (0.001, "0.001"),
        (0.000999, "9.99×10⁻⁴"),
        (999.4, "999"),
        (999.6, "1.00×10³"),
        (1000, "1.00×10³"),
        (0, "0"),
        (float("nan"), ""),
        (None, ""),
    ],
)
def test_scientific_label(value, expected):
    assert tools.scientific_label(value) == expected


@pytest.mark.parametrize(
    "variables, expected",
    [
        (["tot_cases", "tot_deaths"], "tot_deaths"),
        (["b", "tot_dc", "total_deaths"], "total_deaths"),
        # spf's hospital deaths come before its other cumulative variables
        (["cur_hosp", "tot_P", "tot_T", "tot_dchosp"], "tot_dchosp"),
        # no death count: the first cumulative variable, not the first one
        (["cur_excess_mortality", "cur_hosp", "total_cases"], "total_cases"),
        (["cur_icu", "cur_hosp"], "cur_icu"),
    ],
)
def test_prioritize_keyword_puts_the_default_which_first(variables, expected):
    given = list(variables)
    ordered = tools.prioritize_keyword(given)
    assert ordered[0] == expected
    assert sorted(ordered) == sorted(variables)
    assert given == variables


# --- equal-area maps -------------------------------------------------------

def test_wrap_antimeridian_cuts_a_polygon_drawn_past_180():
    """Russia's far east, shifted past 180 degrees, comes back as two pieces."""
    pushed = sg.box(170, 60, 190, 70)
    wrapped = tools.wrap_antimeridian(pushed)
    minx, _, maxx, _ = wrapped.bounds
    assert (minx, maxx) == (-180, 180)
    assert wrapped.area == pytest.approx(pushed.area)


def test_wrap_antimeridian_is_relative_to_the_central_meridian():
    """Centred on -122, a polygon from -187 to -66 is within reach: left whole."""
    alaska_to_maine = sg.box(-187, 20, -66, 70)
    assert tools.wrap_antimeridian(alaska_to_maine, lon_0=-122).equals(alaska_to_maine)


def test_wrap_antimeridian_leaves_empty_and_missing_geometries_alone():
    assert tools.wrap_antimeridian(None) is None
    assert tools.wrap_antimeridian(sg.Polygon()).is_empty


def test_web_mercator_to_degrees_does_not_wrap():
    """PROJ would bring 190 degrees back to -170; the shift must survive."""
    x190 = 20037508.342789244 * 190 / 180
    lon, lat = tools._web_mercator_to_degrees(np.array([[x190, 0.0]]))[0]
    assert lon == pytest.approx(190)
    assert lat == pytest.approx(0, abs=1e-9)


def test_equal_area_projection_centres_a_national_map_on_its_data():
    usa = gpd.GeoSeries([sg.box(-125, 25, -67, 49), sg.box(-187, 52, -130, 71)], crs="EPSG:4326")
    projected = tools.equal_area_projection(usa, in_degrees=True)
    assert projected.crs.to_dict()["proj"] == "eck4"
    assert projected.crs.to_dict()["lon_0"] == pytest.approx(-127)   # (-187 - 67) / 2


def test_equal_area_projection_centres_a_world_map_on_zero():
    world = gpd.GeoSeries([sg.box(-170, -50, -60, 60), sg.box(20, -30, 170, 70)], crs="EPSG:4326")
    projected = tools.equal_area_projection(world, in_degrees=True)
    assert projected.crs.to_dict().get("lon_0", 0) == 0


def test_projection_half_extent_of_eckert_iv():
    half_width, half_height = tools.projection_half_extent(
        "+proj=eck4 +lon_0=0 +datum=WGS84 +units=m +no_defs")
    assert half_width == pytest.approx(16.92e6, rel=1e-3)
    assert half_height == pytest.approx(8.46e6, rel=1e-3)


def test_verbose_mode_leaves_alone_the_option_pandas_4_removes(monkeypatch):
    """Set 'mode.chained_assignment' under pandas 2 only.

    pandas 3 deprecated the option, with a Pandas4Warning at each use, and
    pandas 4 removes it: setting it would fail, and the import of pyvoa
    with it. A stand-in for pandas without options shows it is not touched.
    """
    from types import SimpleNamespace

    monkeypatch.setattr(tools, "pd", SimpleNamespace(__version__="4.0.0"))
    tools.set_verbose_mode(0)
    tools.set_verbose_mode(1)

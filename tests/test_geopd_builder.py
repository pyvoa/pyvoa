"""Offline tests of the population normalisation, GPDBuilder.normbypop()."""

import pandas as pd
import pytest

import pyvoa.geo as coge
from pyvoa import geopd_builder
from pyvoa.geopd_builder import GPDBuilder
from pyvoa.tools import PyvoaError


class _Country(coge.GeoCountry):
    """A national geography of three zones, the INRB way: mixed-case codes."""

    def __init__(self, with_population=True):
        self._data = pd.DataFrame({
            'name_subregion': ['Bunia', 'Nizi', 'Kitona'],
            'code_subregion': ['GPI6I83O7L6', 'Nz4kQ', 'ADqfcJ05GHD'],
        })
        if with_population:
            self._data['population_subregion'] = [500000.0, 200000.0, None]

    def get_country(self):
        return 'COD'

    def get_list_properties(self):
        return list(self._data.columns)

    def get_data(self, region_version=False):
        return self._data


def _builder(country):
    builder = GPDBuilder.__new__(GPDBuilder)
    builder.db = 'ebolardc'
    builder.db_world = False
    builder.granularity = 'subregion'
    builder.geo = country
    builder._gi = country
    return builder


def _frame(where, codes):
    """Return two dates of a count, with the codes upper-cased as the parser does."""
    return pd.DataFrame({
        'date': pd.to_datetime(['2026-10-01', '2026-10-02']).repeat(len(where)),
        'where': where * 2,
        'code': [c.upper() for c in codes] * 2,
        'cases': [10.0, 20.0, 30.0][:len(where)] * 2,
    })


def test_normbypop_matches_mixed_case_codes(monkeypatch):
    # the parser upper-cases 'ADqfcJ05GHD': a plain join found one zone of 519
    monkeypatch.setattr(geopd_builder, 'PyvoaWarning', lambda message: None)
    frame = _frame(['Bunia', 'Nizi'], ['GPI6I83O7L6', 'Nz4kQ'])
    out = _builder(_Country()).normbypop(frame, 'cases', 'normalize:pop100k')
    last = out[out['date'] == out['date'].max()].set_index('where')
    assert last.loc['Bunia', 'cases normalize:pop100k'] == pytest.approx(10 / 500000 * 1e5)
    assert last.loc['Nizi', 'cases normalize:pop100k'] == pytest.approx(20 / 200000 * 1e5)


def test_normbypop_names_the_locations_asked_for_without_population(monkeypatch):
    warnings = []
    monkeypatch.setattr(geopd_builder, 'PyvoaWarning', warnings.append)
    builder = _builder(_Country())
    builder.normbypop(_frame(['Bunia', 'Nizi'], ['GPI6I83O7L6', 'Nz4kQ']), 'cases', 'normalize:pop')
    # Kitona has no population, but was not asked for: nothing to say
    assert warnings == []
    out = builder.normbypop(_frame(['Bunia', 'Kitona'], ['GPI6I83O7L6', 'ADqfcJ05GHD']),
                            'cases', 'normalize:pop')
    assert len(warnings) == 1 and 'Kitona' in warnings[0] and 'Bunia' not in warnings[0]
    assert out.loc[out['where'] == 'Kitona', 'cases normalize:pop'].isna().all()


def test_normbypop_says_when_a_geography_has_no_population():
    builder = _builder(_Country(with_population=False))
    with pytest.raises(PyvoaError, match='No population is known for the subregions of Congo, The Democratic Republic of the'):
        builder.normbypop(_frame(['Bunia'], ['GPI6I83O7L6']), 'cases', 'normalize:pop')


class _Parsed(Exception):
    """Raised by the stand-in parser below: the builder went to parse."""


def _unparsed_builder(monkeypatch, db="spf"):
    # a builder made for reload=False: no parser, and nothing to draw with
    builder = GPDBuilder.__new__(GPDBuilder)
    builder.db = db

    def parse():
        raise _Parsed

    monkeypatch.setattr(builder, "get_parserdb", parse)
    monkeypatch.setattr(builder, "setvisu", lambda db, geo: None)
    monkeypatch.setattr(builder, "getvisu", lambda: None)
    return builder


@pytest.mark.parametrize("live, name", [(False, "dataspf.pkl"), (True, "dataspf_live.pkl")])
def test_the_pickles_of_a_live_parse_are_kept_apart(cache_dir, monkeypatch, live, name):
    # shared, a live parse left its data where reload=False read them back in
    # archive mode, without a word
    from pyvoa import tools

    builder = _unparsed_builder(monkeypatch)
    tools.set_live_mode(live)
    with pytest.raises(_Parsed):
        builder.factory(reload=False)
    assert builder.namepkldata == name


def test_reload_false_parses_a_database_never_saved_on_this_machine(cache_dir, monkeypatch):
    # a first session, or a fresh cache, has no pickle to read: reload=False
    # failed there with "Pickle file not found", the notebook for beginners
    # on a fresh installation included
    said = []
    monkeypatch.setattr(geopd_builder, "info", lambda *args: said.append(" ".join(args)))
    builder = _unparsed_builder(monkeypatch)
    with pytest.raises(_Parsed):
        builder.factory(reload=False)
    assert said == ["spf has not been parsed on this machine yet: parsing it now."]


def test_reload_false_reads_the_pickles_back_without_parsing(cache_dir, monkeypatch):
    from pyvoa import tools

    lists = {"listwhich": ["tot_cases"], "listwhere": {True: ["Ain"], False: ["Ain"]}}
    tools.dumppkl("dataspf.pkl", {"data": "the data", **lists})
    tools.dumppkl("geospf.pkl", {"geo": "the geometry"})
    builder = _unparsed_builder(monkeypatch)
    data, geo, _ = builder.factory(reload=False)
    assert (data, geo) == ("the data", "the geometry")
    assert builder.reload is False
    assert builder.getsavedlists() == lists


def test_a_pickle_missing_its_twin_is_not_read(cache_dir, monkeypatch):
    # the data without their geometry (a save cut short): parsed again
    from pyvoa import tools

    tools.dumppkl("dataspf.pkl", {"data": "the data", "listwhich": [], "listwhere": []})
    builder = _unparsed_builder(monkeypatch)
    with pytest.raises(_Parsed):
        builder.factory(reload=False)

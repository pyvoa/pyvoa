"""Tests that genuinely reach upstream servers.

Every test here is marked ``network`` and is therefore deselected by the
default ``addopts`` in pyproject.toml. Run them explicitly with::

    pytest -m network

They are meant for the scheduled CI job: they are the only place where the
geographic normalisation and the database parsers are exercised end to end
against the real payloads, so a change of upstream format shows up here
rather than in a user's notebook.

Beware when running these locally: pyvoa caches every download under
``~/.cache/pyvoa.data_<user>``, so a passing run may only prove the cache
is warm. Clear that directory to test a cold start.
"""

import datetime

import pandas as pd
import pytest

from pyvoa import geo
from pyvoa.jsondb_parser import DataParser
from pyvoa.tools import exists_from_url, get_local_from_url

pytestmark = pytest.mark.network


# --------------------------------------------------------------------------
# downloads
# --------------------------------------------------------------------------

def test_exists_from_url_finds_a_live_url():
    assert exists_from_url("https://zenodo.org/") is True


def test_get_local_from_url_returns_a_readable_file(tmp_path, monkeypatch):
    from pyvoa import tools

    monkeypatch.setattr(tools, "tmpdir", str(tmp_path))
    path = get_local_from_url(
        "https://raw.githubusercontent.com/owid/covid-19-data/master/README.md"
    )
    with open(path, "rb") as handle:
        assert len(handle.read()) > 0


# --------------------------------------------------------------------------
# GeoManager / GeoRegion
# --------------------------------------------------------------------------

def test_to_standard_converts_country_names_to_iso3():
    manager = geo.GeoManager("iso3")
    assert manager.to_standard(["France", "Italy"]) == ["FRA", "ITA"]


def test_to_standard_accepts_a_single_string():
    assert geo.GeoManager("iso3").to_standard("France") == ["FRA"]


def test_to_standard_is_insensitive_to_case_and_accents():
    manager = geo.GeoManager("iso3")
    assert manager.to_standard(["cote d'ivoire"]) == ["CIV"]


def test_to_standard_can_return_a_dict():
    result = geo.GeoManager("iso3").to_standard(["France"], output="dict")
    assert result == {"France": "FRA"}


def test_to_standard_can_return_a_pandas():
    result = geo.GeoManager("iso3").to_standard(["France"], output="pandas")
    assert isinstance(result, pd.DataFrame)


def test_to_standard_expands_a_region():
    countries = geo.GeoManager("iso3").to_standard(
        ["European Union"], interpret_region=True
    )
    assert "FRA" in countries
    assert len(countries) > 20


def test_georegion_lists_its_regions():
    regions = geo.GeoRegion().get_region_list()
    assert len(regions) > 0


def test_georegion_recognises_a_region():
    region = geo.GeoRegion()
    assert region.is_region("Europe")


def test_georegion_returns_the_countries_of_a_region():
    countries = geo.GeoRegion().get_countries_from_region("europe")
    assert "fra" in [c.lower() for c in countries]


# --------------------------------------------------------------------------
# GeoCountry
# --------------------------------------------------------------------------

def test_geocountry_france_is_initialised():
    country = geo.GeoCountry("FRA")
    assert country.is_init() is True
    assert country.get_country() == "FRA"


def test_geocountry_france_has_regions_and_subregions():
    country = geo.GeoCountry("FRA")
    assert len(country.get_region_list()) > 0
    assert len(country.get_subregion_list()) > 0


def test_geocountry_france_knows_its_departments():
    country = geo.GeoCountry("FRA")
    assert country.is_subregion("Ain") or country.is_subregion("01")


def test_geocountry_usa_knows_the_population_of_the_district_of_columbia():
    """DC is not a state, hence missing from the table the states come from."""
    data = geo.GeoCountry("USA").get_data().set_index("code_subregion")
    assert data.loc["DC", "population_subregion"] == 689545
    # the five territories are still without one
    assert data["population_subregion"].isna().sum() == 5


def test_geocountry_drc_maps_its_health_zones():
    """COD is the geography the DRC Ebola sitreps are indexed by."""
    country = geo.GeoCountry("COD")
    data = country.get_data()
    # 519 health zones grouped in the 26 provinces of the country
    assert len(data) == 519
    assert len(country.get_region_list()) == 26
    assert country.is_subregion("bunia") == "Bunia"
    # every province is resolved to its ISO 3166-2:CD code
    assert data["code_region"].str.startswith("CD-").all()
    # WorldPop count, of the order of the population of the country
    assert 80e6 < data["population_subregion"].sum() < 140e6


# --------------------------------------------------------------------------
# GeoInfo
# --------------------------------------------------------------------------

def test_geoinfo_adds_a_population_column():
    info = geo.GeoInfo()
    frame = pd.DataFrame({"where": ["France", "Italy"]})
    enriched = info.add_field(input=frame, field="population", geofield="where")
    assert "population" in enriched.columns
    assert enriched["population"].notna().all()


# --------------------------------------------------------------------------
# every geographic reference comes from the archive
# --------------------------------------------------------------------------

# Files the geography may read outside the Zenodo archive, as {url: reason}.
# Keep it empty: a file read upstream breaks on a fresh install the day it
# moves, as the ONS lookup of the English regions did (063df0d), while a warm
# cache hides it. The cure is to deposit the file in a new version of the
# Bulk record and to bump its id in tools.get_local_from_url().
NOT_ARCHIVED = {}


def _build_every_geography():
    """Build every geographic object pyvoa offers, as the databases do."""
    geo.GeoManager()
    info = geo.GeoInfo()
    for field in info.get_list_field():
        info.add_field(
            input=pd.DataFrame({"where": ["France", "Italy"]}),
            field=field, geofield="where",
        )
    region = geo.GeoRegion()
    for name in region.get_region_list():
        region.get_countries_from_region(name)
    for code in geo.GeoCountry("FRA").get_list_countries():
        country = geo.GeoCountry(code)
        country.get_data()
        country.get_data(True)


@pytest.mark.parametrize("live", [False, True], ids=["archive", "live"])
def test_every_geographic_reference_comes_from_the_archive(cache_dir, monkeypatch, live):
    """Read no geographic file outside Zenodo, in either data source mode.

    The cache starts empty, so that every file is actually downloaded: on a
    warm cache, a file gone upstream still looks available.
    """
    from pyvoa import tools

    fetched = []
    real_get = tools.requests.get

    def recording_get(url, *args, **kwargs):
        response = real_get(url, *args, **kwargs)
        fetched.append((url, response.status_code))
        return response

    monkeypatch.setattr(tools.requests, "get", recording_get)
    tools.set_live_mode(live)
    _build_every_geography()

    assert fetched, "nothing was downloaded: the cache was not empty"
    outside = sorted(
        {url for url, _ in fetched if not url.startswith("https://zenodo.org/")}
        - set(NOT_ARCHIVED)
    )
    # a file missing from the archive answers 404 and is then fetched from
    # its provider; any other error is Zenodo failing, which a rerun settles
    zenodo_errors = [
        (url, status) for url, status in fetched
        if url.startswith("https://zenodo.org/") and status != 200
    ]
    assert not outside, (
        "read outside the Zenodo archive, so not reproducible and bound to "
        f"break when the provider moves it: {outside}; Zenodo answered "
        f"{zenodo_errors}"
    )


# --------------------------------------------------------------------------
# database parsers, end to end
# --------------------------------------------------------------------------

@pytest.mark.parametrize("database", ["spfnational", "owid", "ebolardc", "measles-usa"])
def test_dataparser_builds_a_usable_frame(database):
    parser = DataParser(database)
    frame = parser.get_maingeopandas()
    assert not frame.empty
    assert {"date", "where", "code", "geometry"} <= set(frame.columns)
    assert isinstance(frame["date"].iloc[0], datetime.date)
    assert parser.get_locations()
    assert parser.get_available_keywords()


def test_ebolardc_matches_the_upstream_sitreps():
    """The health-zone series must carry the values of the source csv."""
    from pyvoa.tools import set_live_mode

    set_live_mode(True)
    try:
        frame = DataParser("ebolardc").get_maingeopandas()
    finally:
        set_live_mode(False)

    assert {"tot_confirmed", "tot_deaths"} <= set(frame.columns)
    # the outbreak started in Ituri, and Bunia is its main health zone
    bunia = frame.loc[frame["where"] == "Bunia", "tot_confirmed"].dropna()
    assert not bunia.empty
    assert bunia.is_monotonic_increasing  # a cumulative count never decreases
    assert bunia.iloc[-1] > 1000


def test_measles_usa_cumulates_the_reported_increments():
    """Upstream gives county increments; pyvoa must expose state totals."""
    import pandas as pd

    from pyvoa.tools import get_local_from_url, set_live_mode

    set_live_mode(True)
    try:
        frame = DataParser("measles-usa").get_maingeopandas()
        source = pd.read_csv(get_local_from_url(
            "https://raw.githubusercontent.com/CSSEGISandData/measles_data/"
            "main/measles_county_all_updates.csv", live=True))
    finally:
        set_live_mode(False)

    last = frame.loc[frame["date"] == frame["date"].max()]
    from_db = last["from_db"]
    assert from_db.dtype == bool
    # no state the source reports may be left out of the last date
    assert last.loc[from_db, "tot_cases"].notna().all()
    # the places pyvoa adds without data are exactly those the source never names
    named = set(source["location_name"].str.split(",").str[-1].str.strip())
    assert not set(last.loc[~from_db, "where"]) & named
    # every case reported upstream, and no more, ends up in the total
    assert last["tot_cases"].sum() == source["value"].sum()

    texas = frame.loc[frame["where"] == "Texas"].sort_values("date")["tot_cases"]
    assert texas.is_monotonic_increasing


# --------------------------------------------------------------------------
# front.setwhom(reload=False)
# --------------------------------------------------------------------------

def test_setwhom_without_reload_reads_the_pickles_and_does_not_parse(monkeypatch):
    """reload=False is the fast path: it must not parse the database again.

    It did, for a while, through the GPDBuilder setwhom() built before testing
    reload. The answers must be those of a fresh parse all the same.
    """
    import pyvoa.front as pf
    from pyvoa import jsondb_parser

    pf.setwhom("dpc")
    fresh = pf.get(which="tot_cases", where=["Lombardia"], output="pandas")
    lists = (pf.listwhere(), pf.listwhere(False), pf.listwhich())

    parses = []
    original = jsondb_parser.DataParser.get_parsing

    def counting(self):
        parses.append(self.db)
        return original(self)

    monkeypatch.setattr(jsondb_parser.DataParser, "get_parsing", counting)
    pf.setwhom("dpc", reload=False)
    assert parses == []
    reread = pf.get(which="tot_cases", where=["Lombardia"], output="pandas")
    assert parses == []
    pd.testing.assert_frame_equal(
        fresh.reset_index(drop=True), reread.reset_index(drop=True))
    assert (pf.listwhere(), pf.listwhere(False), pf.listwhich()) == lists


# --------------------------------------------------------------------------
# front.get: what= and option= on a real database
# --------------------------------------------------------------------------

def _by_where(frame, column):
    return dict(zip(frame["where"], frame[column]))


def test_get_daily_on_a_single_date_matches_the_same_day_of_a_range():
    """A single 'when' is cut once 'daily' is computed, not before.

    Cut first, the day had no day before it, and every daily value came
    out NaN (October 2026). The overseas collectivities (980) are the one
    exception: SPF reports their tests, never their hospital stays, so they
    have no cur_hosp at all, and no value is not 0 (7884d57).
    """
    import pyvoa.front as pf

    pf.setwhom("spf")
    single = pf.get(which="cur_hosp", what="daily", when="31/12/2021",
                    output="pandas")
    span = pf.get(which="cur_hosp", what="daily",
                  when="25/12/2021:31/12/2021", output="pandas")
    last = span[span["date"] == pd.Timestamp("2021-12-31")]
    assert set(single.loc[single["cur_hosp daily"].isna(), "code"]) == {"980"}
    assert (_by_where(single.dropna(subset=["cur_hosp daily"]), "cur_hosp daily")
            == _by_where(last.dropna(subset=["cur_hosp daily"]), "cur_hosp daily"))


def test_get_names_the_closest_variable_to_an_unknown_one():
    """A variable the database lacks gives a PyvoaError, not pandas' KeyError."""
    import pyvoa.front as pf

    pf.setwhom("spf")
    with pytest.raises(pf.PyvoaError, match="did you mean 'cur_hosp'"):
        pf.get(which="cur_hops", when="31/12/2021")


def test_world_and_grouping_names_resolve_without_a_guess(monkeypatch):
    """The names pycountry used to guess now resolve by the common aliases.

    Thirteen names went through its fuzzy search: four of jhu's, seven of the
    list of the world's countries, two of the groupings' pages. The fuzzy
    search is forbidden here, so a new name that needs it fails.
    """
    import pycountry

    def forbidden(query):
        raise AssertionError(f"{query!r} left to pycountry's fuzzy search")

    monkeypatch.setattr(pycountry.countries, "search_fuzzy", forbidden)
    expected = {
        "Brunei": "BRN", "Cote d'Ivoire": "CIV", "Falkland Islands": "FLK",
        "Holy See": "VAT", "Micronesia": "FSM", "Russia": "RUS",
        "Saint Barthelemy": "BLM", "Saint Helena": "SHN", "Saint Martin": "MAF",
        "São Tomé and Príncipe": "STP", "State of Palestine": "PSE",
        "The Gambia": "GMB", "Turks and Caicos": "TCA",
    }
    iso3 = geo.GeoManager("iso3")
    assert iso3.to_standard(list(expected), output="dict") == expected
    names = geo.GeoManager("name")
    for region in names.get_GeoRegion().get_region_list():
        names.to_standard(region, output="list", interpret_region=True)
    for db in ("owid", "europa", "mpoxgh"):
        world = names.get_GeoRegion().get_countries_from_region("World")
        names.to_standard(world, output="dict", db=db)


def test_common_country_names_typed_in_where_resolve_by_a_rule(monkeypatch):
    """Common English names resolve by the aliases; Kosovo is refused.

    pycountry refused 'Turkey', 'Ivory Coast' or 'Burma', guessed 'Holland'
    or 'Vatican', and guessed Kosovo as Serbia (audit of November 2026).
    """
    import pycountry

    def forbidden(query):
        raise AssertionError(f"{query!r} left to pycountry's fuzzy search")

    monkeypatch.setattr(pycountry.countries, "search_fuzzy", forbidden)
    expected = {
        "Burma": "MMR", "Cape Verde": "CPV", "Congo": "COG", "DR Congo": "COD",
        "Democratic Republic of the Congo": "COD", "East Timor": "TLS",
        "Holland": "NLD", "Ivory Coast": "CIV", "Korea, South": "KOR",
        "Macedonia": "MKD", "Palestine": "PSE", "Swaziland": "SWZ",
        "The Bahamas": "BHS", "Turkey": "TUR", "UK": "GBR", "Vatican": "VAT",
    }
    iso3 = geo.GeoManager("iso3")
    assert iso3.to_standard(list(expected), output="dict") == expected
    with pytest.raises(geo.PyvoaError, match="Kosovo has no ISO 3166 code"):
        iso3.to_standard("Kosovo")


def test_groupings_are_their_membership_on_1_january_2021():
    """Every grouping stands for its members on 1 January 2021.

    Nine were read from web pages and gave their state when archived (ECOWAS
    without Mali and Niger, the EAC with the DR Congo and Somalia), ECOWAS's
    page misread into duplicates and a Burkina Faso taken from the table of
    the Commission's presidents (audit of November 2026).
    """
    iso3 = geo.GeoManager("iso3")

    def members(grouping):
        return iso3.to_standard(grouping, output="list", interpret_region=True)

    for grouping in iso3.get_GeoRegion().get_region_list():
        found = members(grouping)
        assert len(found) == len(set(found)), f"{grouping} lists a country twice"
    cedeao = members("Cedeao")
    assert len(cedeao) == 15 and {"BFA", "MLI", "NER"} <= set(cedeao)
    assert sorted(members("Eac")) == ["BDI", "KEN", "RWA", "SSD", "TZA", "UGA"]
    assert len(members("Censad")) == 29
    assert len(members("Oecd")) == 37 and "CRI" not in members("Oecd")
    assert len(members("European Union")) == 27 and "GBR" not in members("European Union")
    assert sorted(members("Brics")) == ["BRA", "CHN", "IND", "RUS", "ZAF"]


def test_micronesia_is_the_country_or_the_m49_subregion_as_asked():
    """An ambiguous name: the country, or the subregion when groupings are read.

    The common aliases map 'Micronesia' to the Federated States; for
    ``where``, which interprets groupings, it stays the UN M49 subregion.
    """
    iso3 = geo.GeoManager("iso3")
    assert iso3.to_standard("Micronesia") == ["FSM"]
    region = iso3.to_standard("Micronesia", output="list", interpret_region=True)
    assert {"FSM", "GUM", "KIR", "MHL", "NRU", "PLW"} <= set(region)


def test_a_sum_normalised_by_population_leaves_out_places_without_one():
    """A sum normalised by population divides the count of the places that have one by it.

    jhu-usa's territories have no population in the US geography: their cases
    went into the sum alone, raising the national rate by 0.56% (reviewer 4
    asked for "the sum of counts divided by the sum of eligible populations").
    """
    import pyvoa.front as pf

    pf.setwhom("jhu-usa")
    whole = pf.get(which="tot_cases", option=["sumall", "normalize:pop1M"],
                   when="31/12/2021", output="pandas")
    raw = pf.get(which="tot_cases", when="31/12/2021", output="pandas")
    population = (geo.GeoCountry("USA").get_data()
                  .assign(key=lambda d: d["name_subregion"].str.upper())
                  .set_index("key")["population_subregion"].dropna())
    counts = raw.assign(key=raw["where"].astype(str).str.upper()).set_index("key")["tot_cases"]
    known = counts.index.intersection(population.index)
    assert len(known) < len(counts)          # Puerto Rico, Guam... have none
    rate = whole[next(c for c in whole.columns if "normalize" in c)].iloc[0]
    assert rate == pytest.approx(counts[known].sum() / population[known].sum() * 1e6)


def test_overlapping_groupings_and_mixed_levels_count_each_place_once():
    """A country in two groupings, a department in its region: counted once."""
    import pyvoa.front as pf

    pf.setwhom("owid")
    both = pf.get(which="total_cases", where=["European Union", "G7"], option="sumall",
                  when="01/06/2022", output="pandas")
    each = pf.get(which="total_cases", where=["European Union", "G7"],
                  when="01/06/2022", output="pandas")
    assert each["where"].is_unique and len(each) == 31
    assert both["total_cases sumall"].iloc[0] == each["total_cases"].sum()
    pf.setwhom("spf")
    mixed = pf.get(which="cur_hosp", where=["Ile-de-France", "Paris"], option="sumall",
                   when="31/12/2021", output="pandas")
    region = pf.get(which="cur_hosp", where="Ile-de-France", option="sumall",
                    when="31/12/2021", output="pandas")
    assert mixed["cur_hosp sumall"].iloc[0] == region["cur_hosp sumall"].iloc[0]


@pytest.mark.parametrize("db, typed, shown", [
    ("spf", "TERRITOIRE DE BELFORT", "Territoire de Belfort"),
    ("rki", "Meissen", "Meißen"),
    ("owid", "bosnia AND herzegovina", "Bosnia and Herzegovina"),
    ("imed", "αιτωλοακαρνανιας", "Αιτωλοακαρνανιας"),
])
def test_places_are_named_as_their_geography_writes_them(db, typed, shown):
    """A name is shown as the geography gives it, and found whatever its case.

    str.title() made "Territoire De Belfort", "Meissen" (losing the ß) and
    "Bosnia And Herzegovina"; Greece's prefectures, which the geography gives
    in capitals, stay title-cased (reviewer 2, point 11).
    """
    import pyvoa.front as pf

    pf.setwhom(db)
    z = pf.get(where=typed, output="pandas")
    assert set(z["where"].astype(str)) == {shown}


@pytest.mark.parametrize("db, typed, shown", [
    ("spf", "91", {"Essonne"}),
    ("spf", "2a", {"Corse-du-Sud"}),
    ("spf", "11", {"Aude"}),
    ("rki", "14627", {"Meißen"}),
    ("dgs", "pt.li", {"Lisboa"}),
    ("dgs", "lisboa", {"Lisboa"}),
])
def test_a_place_is_found_by_its_code_or_its_name_in_any_case(db, typed, shown):
    """A code selects its unit: a subregion's in a database of subregions.

    '91' came back empty, the code passing as a subregion but the selection
    comparing names; '11' is the Aude there, not Ile-de-France. 'lisboa', in
    lower case, brought an empty "Portugal continental" along.
    """
    import pyvoa.front as pf

    pf.setwhom(db)
    z = pf.get(where=typed, output="pandas")
    assert set(z["where"].astype(str)) == shown


def test_listwhere_writes_the_names_as_get_does():
    """Greece's prefectures: listwhere() gave them in capitals, get() title-cased."""
    import pyvoa.front as pf

    pf.setwhom("imed")
    got = set(pf.get(output="pandas")["where"].astype(str))
    listed = set(pf.listwhere())
    assert got <= listed
    assert "Αιτωλοακαρνανιας" in listed and "ΑΙΤΩΛΟΑΚΑΡΝΑΝΙΑΣ" not in listed


def test_spf_vaccination_counts_the_all_ages_class_once():
    """The vaccination file of spf gives each age class and, as class 0, all ages.

    Summed together, every vaccination count came out twice: 3 557 218 people
    with a first dose in Paris on 1 June 2022 (audit of November 2026).
    """
    import pyvoa.front as pf

    pf.setwhom("spf")
    z = pf.get(which="tot_vacc1", where="Paris", when="01/06/2022", output="pandas")
    assert z["tot_vacc1"].tolist() == [1778609.0]


def test_get_normalize_hands_out_the_normalised_values():
    """'normalize:pop1M' divides by the population, it does not just rename.

    The raw count was handed out under the normalised name (September 2026).
    """
    import pyvoa.front as pf

    pf.setwhom("spf")
    raw = pf.get(which="cur_hosp", when="31/12/2021", output="pandas")
    normed = pf.get(which="cur_hosp", when="31/12/2021",
                    option="normalize:pop1M", output="pandas")
    population = (geo.GeoCountry("FRA").get_data()
                  .set_index("name_subregion")["population_subregion"])
    count = _by_where(raw, "cur_hosp")
    rate = _by_where(normed, "cur_hosp normalize:pop1M")
    # Paris is a department whose name pyvoa keeps unchanged
    assert rate["Paris"] == pytest.approx(count["Paris"] / population["Paris"] * 1e6)


def test_sumall_with_normalize_hands_out_the_normalised_sum():
    """The sum divided by the summed population, not the raw sum renamed."""
    import pyvoa.front as pf

    # parsed: on a fresh runner there is no local copy to read back
    pf.setwhom("owid")
    options = ["sumall", "normalize:pop1M"]
    normed = pf.get(which="total_cases", where="European Union", option=options,
                    when="01/06/2022", output="pandas")
    raw = pf.get(which="total_cases", where="European Union", option="sumall",
                 when="01/06/2022", output="pandas")
    value = normed["total_cases normalize:pop1M sumall"].iloc[0]
    total = raw["total_cases sumall"].iloc[0]
    # it came out as the raw sum, 142 M cases "per million"
    assert value < 1e6
    # some 450 million inhabitants in the European Union
    assert 4e8 < total / value * 1e6 < 5e8

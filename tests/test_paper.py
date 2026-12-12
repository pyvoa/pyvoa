"""Consistency between the software paper and the code it describes.

The manuscript in ``paper/`` states facts that are derived from this repository:
the version number, how many databases ship, which Python it needs, which
dependencies it declares, which front-end calls and which databases the
listings use. Every one of those drifts silently the moment the code moves,
and a reviewer checks them in minutes.

These tests read files only — no import of the heavy stack, no network — so
they run in the default offline job alongside the rest of the suite. They skip
themselves entirely when ``paper/main.tex`` is absent, so a checkout without
the manuscript is not a failing checkout.

The SoftwareX limits enforced at the end come from the guide for authors:
https://www.elsevier.com/journals/softwarex/23527110/guide-for-authors
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper" / "main.tex"
BIBLIOGRAPHY = ROOT / "paper" / "references.bib"

pytestmark = pytest.mark.skipif(
    not PAPER.exists(), reason="no manuscript in paper/, nothing to check"
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def tex() -> str:
    return PAPER.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def body(tex: str) -> str:
    r"""Return the manuscript with the draft annotations removed.

    Annotations are French editorial notes wrapped in ``\\attn`` / ``\\attnpar``
    and, while the paper is revised, ``\\revnote``; text a revision removes is
    wrapped in ``\\revdel`` / ``\\revdelblock``, text cut to reach the word
    limit in ``\\revcut`` / ``\\revcutblock`` / ``\\revcutfloat``, and a figure it replaces in
    ``\\revold``. None of it is part of the
    submitted text: it must not be searched for claims, nor counted in the
    word budget. ``\\rev``, added text, stays.
    """
    out = tex
    for macro in (r"\\attnpar", r"\\attn", r"\\revnote", r"\\revcutblock",
                  r"\\revcutfloat", r"\\revcut", r"\\revdelblock",
                  r"\\revdel", r"\\revold"):
        out = _strip_macro(out, macro)
    return out


def _strip_macro(text: str, macro: str) -> str:
    """Remove ``macro{...}`` occurrences, honouring nested braces."""
    out = []
    i = 0
    pattern = re.compile(macro + r"\{")
    while True:
        m = pattern.search(text, i)
        if m is None:
            out.append(text[i:])
            return "".join(out)
        out.append(text[i : m.start()])
        depth, j = 1, m.end()
        while j < len(text) and depth:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        i = j


@pytest.fixture(scope="module")
def listings(tex: str) -> list[str]:
    found = re.findall(
        r"\\begin\{lstlisting\}\[style=python\](.*?)\\end\{lstlisting\}", tex, re.DOTALL
    )
    assert found, "the manuscript has no Python listing; expected at least four"
    return found


@pytest.fixture(scope="module")
def pyproject() -> dict:
    if sys.version_info >= (3, 11):
        import tomllib
    else:  # pragma: no cover - only on the oldest supported interpreter
        pytest.importorskip("tomli")
        import tomli as tomllib  # type: ignore[no-redef]
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# the numbers the manuscript asserts
# ---------------------------------------------------------------------------


def test_version_matches_the_package(tex: str) -> None:
    """C1 and S1 must name the version this checkout actually is."""
    # Read rather than import: pyvoa/__version__.py is the single source of
    # truth (pyproject reads it dynamically), and parsing it keeps this test
    # free of the geospatial stack.
    source = (ROOT / "pyvoa" / "__version__.py").read_text(encoding="utf-8")
    m = re.search(r"^__version__\s*=\s*['\"]([^'\"]+)", source, re.MULTILINE)
    assert m, "cannot read __version__ from pyvoa/__version__.py"
    version = m.group(1)

    for field in ("C1", "S1"):
        row = _metadata_row(tex, field)
        assert version in row, (
            f"metadata {field} does not mention version {version}: {row!r}"
        )


def test_database_count_matches_the_catalogue(body: str) -> None:
    """The count claimed in the abstract and the text is len(pyvoa/data/*.json)."""
    shipped = len(list((ROOT / "pyvoa" / "data").glob("*.json")))

    claims = re.findall(
        r"(\d+)\s+(?:open\s+)?(?:epidemiological\s+)?(?:databases|data\s+resources)", body
    )
    # the pyvoa row of the comparison table: tool, language, resources
    claims += re.findall(r"\\texttt\{pyvoa\}\s*\(this work\)\s*&[^&]*&\s*(\d+)", body)
    numeric = {int(c) for c in claims if c.isdigit()}
    assert numeric, "no numeric database count found in the manuscript"
    assert numeric == {shipped}, (
        f"manuscript claims {sorted(numeric)} databases, pyvoa/data/ ships {shipped}"
    )

    # The word form used in the running text must agree with the digits.
    words = {
        "twelve": 12, "thirteen": 13, "twenty": 20, "twenty-one": 21,
        "twenty-two": 22, "twenty-three": 23, "twenty-four": 24,
        "twenty-five": 25, "thirty": 30,
    }
    for word, value in words.items():
        if re.search(rf"\b{word}\s+databases\b", body, re.IGNORECASE):
            assert value == shipped, (
                f"manuscript spells out '{word} databases', "
                f"pyvoa/data/ ships {shipped}"
            )


def test_the_catalogue_of_s2_is_the_output_of_listwhom(monkeypatch: pytest.MonkeyPatch) -> None:
    """The catalogue of S2 is pf.listwhom(detailed=True), with the README's periods.

    Reviewers 2 and 4 of the SoftwareX revision ask for the provider, the
    licence and the availability of every data resource (R2.2, R4.10): the
    catalogue of Supplementary Material S2 shows what the API returns, with
    the period the README of the release gives each, written by ``make -C
    paper catalogue``, so that it cannot drift from the descriptors. The paper
    job of the CI installs pytest alone: the test is skipped there, and runs
    in the others.
    """
    pytest.importorskip("pandas")
    import pyvoa.front as pf

    monkeypatch.syspath_prepend(str(ROOT / "paper"))
    import catalogue

    assert catalogue.read() == catalogue.rows(pf.listwhom(detailed=True)), (
        "S2-catalogue.csv differs from pf.listwhom(detailed=True) or the README: "
        "run make -C paper catalogue"
    )
    assert set(catalogue.RESOLUTION) <= {r["resource"] for r in catalogue.read()}, (
        "catalogue.RESOLUTION names a resource pyvoa does not ship"
    )


def test_the_archive_manifest_lists_every_file_read() -> None:
    """Supplementary Material S2 names the archived file of every dataset.

    Reviewers 2 and 4 of the SoftwareX revision ask which files a release
    reads (R2.5, R4.2). ``make -C paper manifest`` writes S2 from the Zenodo
    API, which needs the network; this test, offline, fails when a
    descriptor reads a file S2 does not list, when a listed file has no
    checksum, or when the Bulk record of the geographic layer changes in
    ``pyvoa/tools.py`` without S2 following.
    """
    import csv

    sys.path.insert(0, str(ROOT / "paper"))
    try:
        import manifest
    finally:
        sys.path.remove(str(ROOT / "paper"))

    path = ROOT / "paper" / "supplementary" / "S2-archive-manifest.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    listed = {(r["resource"], r["part"], r["record"], r["file"])
              for r in rows if r["kind"] == "data"}
    read = {(r["resource"], r["part"], r["record"], r["file"]) for r in manifest.data_files()}
    assert listed == read, (
        f"S2 lists {sorted(listed - read)} that no descriptor reads, and misses "
        f"{sorted(read - listed)}: run make -C paper manifest"
    )
    assert all(r["md5"] for r in rows if r["record"]), "a listed file has no checksum"
    tools = (ROOT / "pyvoa" / "tools.py").read_text(encoding="utf-8")
    bulk = re.search(r"zenodo\.org/api/records/(\d+)/files", tools).group(1)
    geographic = {r["record"] for r in rows
                  if r["kind"] == "geography" and "zenodo.org" not in r["source"]}
    assert geographic == {bulk}, (
        f"the geographic layer reads record {bulk}, S2 lists {sorted(geographic)}: "
        "run make -C paper manifest"
    )


def test_s1_is_the_descriptor_section_of_the_contributing_guide() -> None:
    """Supplementary Material S1 is the guide to the JSON descriptor.

    Reviewer 4 of the SoftwareX revision asks for a complete descriptor, its
    keys, its validation and its limits (R4.5). They are in section 6 of
    ``CONTRIBUTING.md``, where contributors read them; ``make -C paper
    descriptor`` writes S1 from it, with the descriptor of ``measles-usa`` as
    it is shipped. The test fails when the guide or that descriptor changes
    without S1 following.
    """
    sys.path.insert(0, str(ROOT / "paper"))
    try:
        import descriptor
    finally:
        sys.path.remove(str(ROOT / "paper"))

    assert descriptor.SORTIE.read_text(encoding="utf-8") == descriptor.text(), (
        "S1 differs from CONTRIBUTING.md or pyvoa/data/measles-usa.json: "
        "run make -C paper descriptor"
    )


def test_s2_is_written_from_its_table() -> None:
    """The Markdown of S2 is its CSV, each DOI a link to its record."""
    import csv

    sys.path.insert(0, str(ROOT / "paper"))
    try:
        import manifest
    finally:
        sys.path.remove(str(ROOT / "paper"))
    with (manifest.SORTIE / "S2-archive-manifest.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    md = (manifest.SORTIE / "S2-archive-manifest.md").read_text(encoding="utf-8")
    assert md == manifest.markdown(rows), (
        "S2-archive-manifest.md differs from its CSV: run python -I paper/manifest.py --md"
    )

def test_the_checksums_pyvoa_ships_are_those_of_the_manifest() -> None:
    """``pyvoa/archive.json`` lists the files of S2, with the same checksums.

    pyvoa checks every file it downloads from the archive against
    ``archive.json``; ``make -C paper manifest`` writes it with S2, so that
    the release checks the very files the paper lists.
    """
    import csv
    import json

    path = ROOT / "paper" / "supplementary" / "S2-archive-manifest.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        listed = {f"{r['record']}/{r['file']}": (r["md5"], int(r["size"]))
                  for r in csv.DictReader(handle) if r["md5"]}
    shipped = json.loads((ROOT / "pyvoa" / "archive.json").read_text(encoding="utf-8"))
    assert {k: (v["md5"], v["size"]) for k, v in shipped["files"].items()} == listed, (
        "pyvoa/archive.json and S2 differ: run make -C paper manifest"
    )


def _performance():
    """Import ``paper/performance.py``, the writer of Supplementary Material S4."""
    sys.path.insert(0, str(ROOT / "paper"))
    try:
        import performance
    finally:
        sys.path.remove(str(ROOT / "paper"))
    return performance


def test_s4_is_written_from_its_report() -> None:
    """Supplementary Material S4 is the JSON ``paper/performance.py`` writes.

    Reviewers ask for the time and the memory pyvoa takes (R1.2, R6.2, R6.8,
    E.1). ``make -C paper performance`` measures them and writes the JSON and
    the Markdown of S4; the test fails when the Markdown was edited by hand,
    or no longer follows the JSON. It skips until S4 has been measured.
    """
    import json

    performance = _performance()
    if not performance.REPORT.exists():
        pytest.skip("S4 not measured yet: make -C paper performance")
    report = json.loads(performance.REPORT.read_text(encoding="utf-8"))
    assert performance.SORTIE.read_text(encoding="utf-8") == performance.text(report), (
        "S4 differs from its JSON: run python paper/performance.py --md"
    )


def _tests_report():
    """Import ``paper/tests_report.py``, the writer of Supplementary Material S5."""
    sys.path.insert(0, str(ROOT / "paper"))
    try:
        import tests_report
    finally:
        sys.path.remove(str(ROOT / "paper"))
    return tests_report


def test_s5_is_written_from_its_report() -> None:
    """Supplementary Material S5 is the JSON ``paper/tests_report.py`` keeps.

    Reviewers ask for the results of the tests of the release, in a report
    that outlives the CI (R1.5, R2.1, R3.5, R4.6, R6.8). ``make -C paper
    tests RUN=<id>`` reads the run of the CI on the commit of the release
    and keeps what its logs say; the test fails when the Markdown was edited
    by hand, or no longer follows the JSON, or when the run is not that of
    the release the paper describes.
    """
    import json

    tests_report = _tests_report()
    report = json.loads(tests_report.REPORT.read_text(encoding="utf-8"))
    assert tests_report.SORTIE.read_text(encoding="utf-8") == tests_report.text(report), (
        "S5 differs from its JSON: run python paper/tests_report.py --md"
    )
    source = (ROOT / "pyvoa" / "__version__.py").read_text(encoding="utf-8")
    version = re.search(r"__version__\s*=\s*['\"]([^'\"]+)", source).group(1)
    assert report["run"]["tag"] == f"v{version}", (
        f"S5 reports the CI of {report['run']['tag']}, not of v{version}: run make -C paper tests"
    )
    assert report["run"]["conclusion"] == "success"


def test_the_tests_the_paper_states_are_those_of_s5(body: str) -> None:
    """The figures section 3 gives for the tests of the release are those of S5."""
    import json

    tests_report = _tests_report()
    t = tests_report.totals(json.loads(tests_report.REPORT.read_text(encoding="utf-8")))
    assert t["coverage_min"] == t["coverage_max"], "the coverage differs between Python versions"
    text = " ".join(body.split())
    for claim in (
        f"all {t['offline_passed']} offline tests passed across {t['configurations']} configurations",
        f"The offline tests covered {t['coverage_min']}\\% of pyvoa's executable lines",
        f"All {t['network_passed']} network tests also passed",
    ):
        assert claim in text, f"the manuscript does not say {claim!r}, as S5 does"


def _agreement():
    """Import ``paper/agreement.py``, the writer of Supplementary Material S3."""
    sys.path.insert(0, str(ROOT / "paper"))
    try:
        import agreement
    finally:
        sys.path.remove(str(ROOT / "paper"))
    return agreement


def test_s3_is_written_from_its_report() -> None:
    """Supplementary Material S3 is the report of ``tests/test_sources.py``.

    Reviewers ask how the data were checked against their sources (R1.1,
    R2.3, R3.1, R4.6, E.1). ``make -C paper agreement REPORT=<file>`` keeps
    the report the test wrote and writes S3 from it, Markdown and CSV; the
    test fails when either was edited by hand, or when the test's list of
    locations set aside changes without S3 following.
    """
    import json

    agreement = _agreement()
    report = json.loads(agreement.REPORT.read_text(encoding="utf-8"))
    assert agreement.SORTIE.read_text(encoding="utf-8") == agreement.text(report), (
        "S3 differs from its report: run make -C paper agreement"
    )
    assert agreement.TABLE.read_text(encoding="utf-8") == agreement.csv_text(report), (
        "the table of S3 differs from its report: run make -C paper agreement"
    )
    geo = agreement.geography()
    assert agreement.MATCHING.read_text(encoding="utf-8") == agreement.matching_csv(geo), (
        "S3-geography.csv differs from S3-geography.json: run make -C paper agreement"
    )
    assert agreement.EMPTY.read_text(encoding="utf-8") == agreement.empty_csv(geo), (
        "S3-empty-units.csv differs from S3-geography.json: run make -C paper agreement"
    )


def _places_claims(agreement):
    """Return what the paper says of the comparison place by place, from S3."""
    p = agreement.places_totals()
    if p is None:
        return ()
    assert p["identical"] == p["pairs"], "a pair differs place by place: the paper says none"
    return ((f"All {p['values'] / 1e6:.1f} million dated values agree across the "
             f"{p['pairs']:,} location--indicator pairs"),)


def test_the_agreement_the_paper_states_is_that_of_s3(body: str) -> None:
    """The figures section 3 gives for the agreement with the sources are those of S3.

    They are copied from the report into the manuscript by hand; a new report,
    for a release, must bring the text along.
    """
    import json

    agreement = _agreement()
    t = agreement.totals(json.loads(agreement.REPORT.read_text(encoding="utf-8")))
    text = " ".join(body.split())
    mantissa, exponent = f"{t['gap']:.0e}".split("e")
    # get() is said to return the last value of each of the pairs compared
    # place by place: the two counts must be the same
    places = agreement.places_totals()
    if places is not None and "returns the correct final value for each pair" in text:
        assert t["last_values"] == places["pairs"], (
            f"get() was checked on {t['last_values']} pairs, the places on {places['pairs']}"
        )
    for claim in (
        f"Across the {t['resources']} resources and {t['indicators']} indicators",
        f"the totals agree on all {t['date_totals']:,} dates compared",
        f"${mantissa}\\times10^{{{int(exponent)}}}$",
    ) + _places_claims(agreement):
        claim = claim.replace(",", "\\,")
        assert claim in text, f"the manuscript does not say {claim!r}, as S3 does"


def test_s3_dates_every_geographic_file_of_s2() -> None:
    """The vintages of S3 cover the geographic layer of S2, file for file.

    Reviewers ask how old the boundaries, populations and groupings are (R1.4,
    R2.6, R4.4, R6.6). ``S3-vintages.csv`` is kept by hand, one row per
    reference with its evidence: a file added to the geographic layer, or one
    dropped from it, needs its row there.
    """
    import csv

    agreement = _agreement()
    with agreement.MANIFEST.open(encoding="utf-8", newline="") as handle:
        layer = {r["file"] for r in csv.DictReader(handle) if r["kind"] == "geography"}
    with agreement.VINTAGES.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    dated = {r["file"] for r in rows if r["file"] and r["file"] != "pyvoa/geo.py"}
    assert dated == layer, (
        f"S3 dates {sorted(dated - layer)} beyond S2 and misses {sorted(layer - dated)}"
    )
    for r in rows:
        assert r["certainty"] in ("stated", "inferred", "unknown"), r
        assert r["vintage"] and r["evidence"], r


def test_s3_groupings_are_those_where_takes() -> None:
    """S3 gives, for each grouping ``where`` takes, the revision its membership comes from.

    The members are those ``paper/geography.py`` read from pyvoa; the revision
    is the one in force on 1 January 2021, the reference date of every
    grouping (``GeoRegion.get_countries_from_region``).
    """
    import csv

    agreement = _agreement()
    with agreement.GROUPINGS.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    members = agreement.geography()["groupings"]
    assert [r["grouping"] for r in rows] == list(members), (
        "S3-groupings.csv and the groupings of S3-geography.json differ"
    )
    for r in rows:
        assert "2020-01-01" <= r["revision_date"] < "2021-01-01", r
        assert members[r["grouping"]], r["grouping"]


def test_the_matching_the_paper_states_is_that_of_s3(body: str) -> None:
    """The figures section 2 gives for the matching of the locations are those of S3."""
    agreement = _agreement()
    geo = agreement.geography()
    t, res = agreement.matching_totals(geo), geo["resources"]
    text = " ".join(body.split())
    claims = [
        (f"applying the descriptor rules reduces {t['identifiers_in_files']:,} source "
         f"location identifiers to {t['identifiers']:,}"),
        f"{t['matched']:,} match a geographic unit",
    ]
    # the others are said to be left out on purpose: so none may be unmatched
    if "are explicitly excluded" in text:
        assert t["unmatched"] == 0, "the manuscript says the others are excluded, S3 has unmatched ones"
        claims.append(f"The remaining {t['identifiers'] - t['matched']} are explicitly excluded")
    # examples the cut to 4000 words may leave out (A0.5): checked when given
    if "mpox was reported in" in text:
        claims.append(f"mpox was reported in {res['mpoxgh']['units_covered']} countries")
    if "Ebola outbreak reached" in text:
        claims.append(f"reached {res['ebolardc']['units_covered']} of the "
                      f"{res['ebolardc']['units']} health zones")
    for claim in claims:
        claim = claim.replace(",", "\\,")
        assert claim in text, f"the manuscript does not say {claim!r}, as S3 does"
    if "none is left unmatched" in text:
        assert t["unmatched"] == 0, "the manuscript says none is left unmatched, S3 does not"
    if "never lists Czechia" in text:
        assert {"resource": "europa", "code": "CZE", "unit": "Czechia",
                "cause": agreement.ABSENT} in geo["empty_units"]


def test_python_floor_matches_pyproject(tex: str, pyproject: dict) -> None:
    """C6 is the compilation-requirements row of the SoftwareX code metadata.

    It was C7 until the table was aligned with the current template, which has
    no "Permanent link to Reproducible Capsule" row and so is one shorter.
    """
    declared = pyproject["project"]["requires-python"]          # e.g. '>=3.10'
    floor = declared.lstrip(">=~^ ")
    row = _metadata_row(tex, "C6")
    assert floor in row, (
        f"metadata C6 does not state Python {floor} (pyproject says {declared!r})"
    )


def test_declared_dependencies_are_all_listed(tex: str, pyproject: dict) -> None:
    """SoftwareX asks for the dependency requirements; C6 must not omit one."""
    row = _metadata_row(tex, "C6").lower()
    missing = []
    for spec in pyproject["project"]["dependencies"]:
        name = re.split(r"[<>=!~\[; ]", spec, maxsplit=1)[0].strip().lower()
        # a dependency may be written with either separator in prose
        if name not in row and name.replace("_", "-") not in row:
            missing.append(name)
    assert not missing, f"metadata C6 omits declared dependencies: {missing}"


# ---------------------------------------------------------------------------
# the listings
# ---------------------------------------------------------------------------


def test_listings_use_existing_databases(listings: list[str]) -> None:
    catalogue = {p.stem for p in (ROOT / "pyvoa" / "data").glob("*.json")}
    used = set()
    for listing in listings:
        used |= set(re.findall(r"setwhom\(\s*'([^']+)'", listing))
    assert used, "no setwhom() call found in the listings"
    unknown = used - catalogue
    assert not unknown, (
        f"listings select databases absent from pyvoa/data/: {sorted(unknown)}"
    )


def test_listings_use_existing_front_functions(listings: list[str]) -> None:
    """Guards against an API renamed under the manuscript's feet."""
    front = (ROOT / "pyvoa" / "front.py").read_text(encoding="utf-8")
    defined = set(re.findall(r"^\s*def\s+(\w+)", front, re.MULTILINE))
    defined |= set(re.findall(r"^(\w+)\s*=", front, re.MULTILINE))     # module-level aliases

    called = set()
    for listing in listings:
        called |= set(re.findall(r"\bpf\.(\w+)\s*\(", listing))
    assert called, "no pf.<call> found in the listings"
    unknown = called - defined
    assert not unknown, (
        f"listings call front functions that do not exist: {sorted(unknown)}"
    )


def test_each_listing_selects_its_own_database(listings: list[str]) -> None:
    """Check that every listing selects its own database.

    A listing that inherits setwhom() from an earlier one is not runnable on
    its own, and breaks the moment a reader executes it in a notebook.
    """
    offenders = []
    for n, listing in enumerate(listings, 1):
        queries = re.findall(r"\bpf\.(plot|map|hist|get)\s*\(", listing)
        if queries and "setwhom(" not in listing:
            offenders.append(n)
    assert not offenders, (
        f"listing(s) {offenders} query a database without selecting one; "
        "add the setwhom() call so the snippet stands alone"
    )


# ---------------------------------------------------------------------------
# what the repository requires the paper to say
# ---------------------------------------------------------------------------


def test_funding_acknowledgement_is_present(body: str) -> None:
    """Check the funding acknowledgement is present, word for word.

    AUTHORS makes this sentence a condition of the funding, to be reused
    verbatim in any publication. It is the one string that must not drift.
    """
    authors = (ROOT / "AUTHORS").read_text(encoding="utf-8")
    # a line break inside a fragment is a space once typeset
    text = " ".join(body.split())
    for fragment in (
        "IdEx",
        "Université Paris Cité 2022",
        "ANR-18-IDEX-0001",
        "Investissements d'avenir",
        "Institut Covid-19 Ad Memoriam",
    ):
        assert fragment in authors, f"AUTHORS no longer contains {fragment!r}"
        assert fragment in text, (
            f"the manuscript omits {fragment!r}, required by AUTHORS "
            "as a condition of the funding"
        )


def test_authors_match_the_citation_file(body: str) -> None:
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    families = set(re.findall(r"family-names:\s*[\"']?([^\"'\n]+)", cff))
    missing = [f for f in families if f.strip() and f.strip() not in body]
    assert not missing, f"CITATION.cff lists authors absent from the paper: {missing}"


def _credit_roles(text: str) -> set[str]:
    """Return the CRediT roles of a comma-separated list, spelt one way."""
    text = text.replace("--", "–").replace(r"\&", "&")
    return {r.strip() for r in re.sub(r"\s+", " ", text).rstrip(". ").split(",")}


def test_credit_roles_match_the_authors_file(body: str) -> None:
    """Check that each author has the same CRediT roles in AUTHORS and the paper."""
    authors = (ROOT / "AUTHORS").read_text(encoding="utf-8")
    in_file = {
        m.group(1).split()[-1]: _credit_roles(m.group(2))
        for m in re.finditer(
            r"^(\S.*?) <[^>]+>\n(?:    .*\n)*?    CRediT: (.*(?:\n {12}.*)*)",
            authors, re.MULTILINE)
    }
    statement = body.split(r"\section*{CRediT authorship contribution statement}")[1]
    statement = statement.split(r"\section*")[0]
    in_paper = {
        m.group(1).split()[-1]: _credit_roles(m.group(2))
        for m in re.finditer(r"\\textbf\{([^:}]+):\}\s*([^\n]+)", statement)
    }
    assert in_file and in_file == in_paper


def test_title_agrees_with_the_preferred_citation(body: str) -> None:
    """Check the manuscript title against the preferred citation.

    CITATION.cff carries a commented preferred-citation block for SoftwareX.
    Its title is what every downstream citation will use, so it and the
    manuscript title have to be the same string.
    """
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    block = re.search(
        r"preferred-citation:(.*?)(?:\n[a-z-]+:|\Z)", cff, re.DOTALL | re.IGNORECASE
    )
    if block is None:
        pytest.skip("CITATION.cff has no preferred-citation block")

    titles = re.findall(r"title:\s*\"([^\"]+)\"", block.group(1))
    if not titles:
        pytest.skip("preferred-citation carries no title yet")

    paper_title = re.search(r"\\title\{(.*?)\n?\}", body, re.DOTALL)
    assert paper_title, "no \\title{} in the manuscript"
    normalised = " ".join(paper_title.group(1).split())

    assert any(" ".join(t.split()) == normalised for t in titles), (
        "the manuscript title and CITATION.cff's preferred-citation title "
        f"differ.\n  paper: {normalised}\n  cff:   {titles[0]}"
    )


def test_release_dois_are_the_project_ones(tex: str) -> None:
    """A Zenodo DOI presented as a release of pyvoa must be one of ours.

    Checked in the metadata block and in every bibliography entry that names
    the project. A third-party deposit cited under its own entry — a mirrored
    dataset, for instance — is somebody else's identifier and has no reason to
    appear in our repository metadata.
    """
    zenodo = (ROOT / ".zenodo.json").read_text(encoding="utf-8")
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")

    head = tex.partition(r"\bibliography{")[0]
    ours = [
        entry for entry in _bib_entries().values()
        if re.search(r"pyvoa", entry, re.IGNORECASE)
    ]

    for doi in re.findall(r"10\.5281/zenodo\.(\d+)", head + "".join(ours)):
        assert doi in zenodo or doi in citation, (
            f"the paper presents Zenodo {doi} as a release of pyvoa, "
            "which no repository metadata mentions"
        )


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------

# \linewidth of elsarticle's preprint layout, at 12 points on A4 paper, in
# TeX points; a PDF counts in PostScript points, 72 to the inch, not 72.27
PREPRINT = r"\documentclass[preprint,12pt,a4paper]{elsarticle}"
TEXTWIDTH = 390.0
TEX_POINTS = 72.27 / 72


def test_the_caption_of_fig5_states_what_sumothers_gathers(body: str) -> None:
    """The caption of Fig. 5 gives what its slice 'SumOthers' gathers, on its date.

    The slice was the second of the pie chart and read as one health zone
    (Tristan, final reading): the caption says how many zones with confirmed
    cases it gathers, and Section 3.4 the rule that gathers them. ``ebolardc`` is read
    from its provider, so the figure holds on its date only:
    ``examples/pyfiles/paper_examples.py`` writes ``fig5_ebola_drc.json``
    beside the PDF, from the same call, and this test ties the caption, the
    listing and, where ``pdftotext`` is installed, the labels of the PDF to it.
    """
    import json
    import shutil
    import subprocess

    figures = ROOT / "paper" / "figures"
    composition = json.loads((figures / "fig5_ebola_drc.json").read_text(encoding="utf-8"))
    others = composition["others"]
    caption = re.search(r"\\caption\{(.*?)\}\s*\\label\{fig:beyond\}", body, re.DOTALL)
    assert caption, "no caption for fig:beyond"
    text = " ".join(caption.group(1).split())
    expected = f"(\\texttt{{SumOthers}}) combines {others['locations']} health zones"
    assert expected in text, (
        f"the caption of Fig. 5 should say: {expected!r}; "
        "run examples/pyfiles/paper_examples.py --example 4 and update it"
    )
    # the largest share it gathers, when the caption gives it
    if "none above" in text:
        largest = f"none above {others['largest']['share']}\\% of the total"
        assert largest in text, f"the caption of Fig. 5 should say: {largest!r}"
    assert f"when='{composition['when']}'" in body, (
        f"the listing of Section 3.4 is not the call of fig5_ebola_drc.json ({composition['when']})"
    )
    day, month, year = composition["when"].split("/")
    months = ["January", "February", "March", "April", "May", "June", "July", "August",
              "September", "October", "November", "December"]
    assert f"{int(day)}~{months[int(month) - 1]} {year}" in caption.group(1), (
        "the caption of Fig. 5 does not give the date of fig5_ebola_drc.json"
    )
    # the rule Section 3.4 states is the one pyvoa applies: read from its
    # source, since the paper job of the CI installs pytest alone
    tools = (ROOT / "pyvoa" / "tools.py").read_text(encoding="utf-8")
    options = (ROOT / "pyvoa" / "kwargs_options.py").read_text(encoding="utf-8")
    minshare = float(re.search(r"^PIE_MINSHARE\s*=\s*([\d.]+)", tools, re.MULTILINE).group(1))
    keep = int(re.search(r"'maxcountrydisplayed'\s*:\s*(\d+)", options).group(1))
    numbers = {12: "twelve"}
    rule = (f"Zones outside the top {numbers.get(keep, keep)} by case count or with "
            f"less than {minshare * 100:g}\\% of the total are grouped into a single slice")
    assert rule in " ".join(body.split()), (
        f"Section 3.4 should state the rule pyvoa applies: {rule!r}"
    )
    if shutil.which("pdftotext") is None:
        pytest.skip("pdftotext not installed: the labels of the PDF are not compared")
    labels = subprocess.run(["pdftotext", str(figures / "fig5_ebola_drc.pdf"), "-"],
                            capture_output=True, text=True, check=True).stdout
    for piece in composition["slices"]:
        label = f"{piece['where']} ({piece['share']}%)"
        assert label in labels, (
            f"fig5_ebola_drc.pdf has no label {label!r}: figure and JSON were not "
            "written by the same run"
        )


def test_figures_are_printed_at_the_size_they_are_drawn(tex: str) -> None:
    r"""Figures 1 to 6 are included at their own size, and fit in the text.

    ``paper_examples.py`` draws Figs. 2 to 6 at the size the manuscript
    prints them, and ``fig1_architecture.tex`` Fig. 1, so that their type
    and lines are printed as set: scaled down by ``\includegraphics``, they
    were printed at 47 to 71 %, their 10-point type at 5 points (reviewers 1
    and 2, R1.7 and R2.10).
    """
    assert PREPRINT in tex, "another layout: measure its text width again"
    figures = re.findall(
        r"\\includegraphics(\[[^\]]*\])?\{(figures/fig[1-6]_[^}]+)\}", tex)
    assert len(figures) == 6
    for options, name in figures:
        assert not options, f"{name} is scaled by {options}"
        box = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+[\d.]+\s*\]",
                        (ROOT / "paper" / name).read_bytes())
        assert box, f"{name}: no page size found"
        width = float(box.group(1)) * TEX_POINTS
        assert width <= TEXTWIDTH, f"{name} is {width:.1f} points wide"


# ---------------------------------------------------------------------------
# SoftwareX limits
# ---------------------------------------------------------------------------


def test_within_softwarex_limits(body: str) -> None:
    """Check the manuscript against the limits of the guide for authors.

    The numbers come from the SoftwareX guide for authors,
    https://www.elsevier.com/journals/softwarex/23527110/guide-for-authors,
    read on 2026-08-26: "A short descriptive paper of 4000-word limit" and
    "You are required to provide 1 to 7 keywords for indexing purposes".

    Both were previously asserted at values that are not in the guide -- 3000
    words and 6 keywords -- and the word figure alone failed every pytest job
    on a manuscript that was inside the real limit the whole time. Change a
    number here only against the guide, and record which edition says so:
    every digit in the PDF renders as U+FFFD, so a text extraction of it is
    not a usable source and the pages have to be read.

    The figure limit is not in the guide, but the template is now in the
    repository and states it: "Limit figures to a maximum of six (6) and
    sparingly include any further display media." So all three numbers here
    are sourced.
    """
    figures = len(re.findall(r"\\begin\{figure\}", body))
    assert figures <= 6, f"SoftwareX allows 6 figures, the manuscript has {figures}"

    keywords = re.search(r"\\begin\{keyword\}(.*?)\\end\{keyword\}", body, re.DOTALL)
    assert keywords, "no \\begin{keyword} block"
    n_kw = len([k for k in keywords.group(1).split(r"\sep") if k.strip()])
    assert n_kw <= 7, f"SoftwareX allows 7 keywords, the manuscript has {n_kw}"


def test_within_softwarex_word_limit(body: str) -> None:
    """Check the word count against the 4000 words of the guide for authors.

    See :func:`test_within_softwarex_limits` for the source of the number.
    """
    assert _word_count(body) <= 4000, (
        f"SoftwareX allows 4000 words for the abstract and sections 1-5; "
        f"the manuscript has about {_word_count(body)}"
    )


def test_every_citation_resolves(body: str, tex: str) -> None:
    cited = set()
    for m in re.finditer(r"\\cite\{([^}]*)\}", body):
        cited |= {k.strip() for k in m.group(1).split(",")}
    defined = set(_bib_entries())

    assert not (cited - defined), f"cited but not in the bibliography: {sorted(cited - defined)}"
    # A reference cited only in text the revision removes stays in
    # references.bib for the draft, where that text is shown; bibtex leaves it
    # out of the final bibliography by itself.
    removed = set()
    for m in re.finditer(r"\\cite\{([^}]*)\}", tex):
        removed |= {k.strip() for k in m.group(1).split(",")}
    uncited = defined - cited - removed
    assert not uncited, (
        f"in the bibliography but never cited (SoftwareX does not accept "
        f"uncited references): {sorted(uncited)}"
    )


def test_references_are_numbered_in_order_of_citation(tex: str) -> None:
    """Check the bibliography is typeset by elsarticle-num.

    The guide for authors: "Number the references in the reference list in
    the order in which they appear in the text." elsarticle-num.bst, the style
    the SoftwareX template names, numbers the entries that way, whatever their
    order in references.bib.
    """
    assert r"\bibliographystyle{elsarticle-num}" in tex, (
        "the bibliography must be typeset by elsarticle-num, which numbers the "
        "references in order of citation"
    )
    assert r"\bibliography{references}" in tex, "main.tex no longer reads references.bib"


# ---------------------------------------------------------------------------
# internals
# ---------------------------------------------------------------------------


def _bib_entries() -> dict[str, str]:
    """Return the entries of references.bib, keyed by citation key."""
    text = BIBLIOGRAPHY.read_text(encoding="utf-8")
    entries = {}
    for m in re.finditer(r"@\w+\{([^,\s]+),(.*?)(?=^@|\Z)", text, re.DOTALL | re.MULTILINE):
        entries[m.group(1)] = m.group(2)
    return entries


def _metadata_row(tex: str, field: str) -> str:
    r"""Return the text of one row of the code/software metadata tables.

    LaTeX escapes are undone: ``pycountry\\_convert`` in the source is the
    package ``pycountry_convert``, and comparing the two must not depend on
    typesetting.
    """
    m = re.search(rf"^\s*{field}\s*&(.*?)\\\\", tex, re.DOTALL | re.MULTILINE)
    assert m, f"no metadata row {field} in the manuscript"
    return re.sub(r"\\([_&%#$])", r"\1", m.group(1))


def _word_count(body: str) -> int:
    """Count the words the way SoftwareX does.

    Abstract plus sections 1-5: running text, captions and footnotes; not the
    title block, the metadata tables, the listings or the references.
    """
    abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", body, re.DOTALL)
    sections = body.split(r"\section{Motivation and significance}")
    text = (abstract.group(1) if abstract else "") + sections[-1].split(
        r"\section*{CRediT"
    )[0]

    for pattern in (
        r"\\begin\{lstlisting\}.*?\\end\{lstlisting\}",
        r"\\begin\{tabular\}.*?\\end\{tabular\}",
        r"\\begin\{equation\}.*?\\end\{equation\}",
    ):
        text = re.sub(pattern, "", text, flags=re.DOTALL)
    text = re.sub(r"%.*", "", text)
    text = re.sub(r"\\[a-zA-Z]+\*?", " ", text)
    return len(re.findall(r"[A-Za-zÀ-ÿ0-9'’-]+", text))

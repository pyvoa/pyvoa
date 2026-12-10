# CLAUDE.local.md

Guidance for Claude Code (claude.ai/code) when working in this repository, plus
the machine-local notes for this checkout. Not checked in — see `.gitignore`.

## Project

PyVOA (Python Virus Open Analysis) is a Python library for accessing, standardizing, and visualizing COVID-19 and other viral epidemiological datasets from 23 databases — `pyvoa/data/*.json` is the count, and `README.md` announces it — (JHU, OWID, PHE, RKI, DPC, etc.). It targets non-specialist audiences (students, journalists, researchers).

## Development Commands

On this machine, run python, pytest and ruff from the venv of the `use_python`
alias (`. $HOME/soft/python/std/bin/activate`, i.e. `~/soft/python/std/bin/`),
which has pyvoa installed in editable mode with its full stack, bokeh
included. Not the system python (no pandas), nor another venv lying around
(`~/cernbox/Git/bidule` lacks bokeh and fails every bokeh test).

```bash
# Install in editable mode, with the test dependencies
pip install -e ".[dev]"

# Run the test suite (offline tests only — network tests are deselected)
pytest

# Run the tests that genuinely hit upstream servers
pytest -m network

# Lint (must be clean: this is what the CI lint job runs)
ruff check .
```

The `tests/` directory holds a pytest suite. Everything in the default selection runs offline: `tests/conftest.py` has an autouse fixture that makes any socket creation fail unless the test carries `@pytest.mark.network`, so a test can never quietly start depending on an upstream server. Tests that do need the network are marked and deselected by the `addopts` in `pyproject.toml`.

Two gotchas when adding tests:

- `geo.py` and `jsondb_parser.py` do `from pyvoa.tools import get_local_from_url`, so the name is bound in *their* module namespace. Monkeypatch `pyvoa.geo.get_local_from_url` / `pyvoa.jsondb_parser.get_local_from_url`, never `pyvoa.tools.get_local_from_url`.
- `GeoRegion.__init__` fetches about ten upstream pages, and `GeoManager()` builds one, so anything going through them belongs in `tests/test_network.py`. On a machine with a warm `~/.cache/pyvoa.data_<user>` they *look* offline; they are not on a fresh checkout.

`HANDOFF.local.md` at the repo root (untracked, gitignored since 2026-10-23) tracks the publication-readiness plan and its current task status. The target journal is SoftwareX (it was JOSS until 2026-08-13).

## Lint

`ruff check .` must be clean — it is enforced by CI, and the tree is currently at zero findings. The configuration lives in `[tool.ruff]` in `pyproject.toml`: ruff's own default rule set plus `E4`/`E7`/`E9` and `D` (pydocstyle), with `*.ipynb` excluded (the example notebooks are documentation, not library code).

Docstrings follow the **NumPy convention**, set by `convention = "numpy"` under `[tool.ruff.lint.pydocstyle]`. That line matters: it also switches off the `D` rules that contradict the convention, so the `D` selection is coherent rather than self-conflicting. In practice a docstring needs a one-line summary in the imperative mood ("Return the ...", not "Returns the ...") ending with a period, a blank line, then the prose and the underlined sections — `Parameters`, `Returns`, `Raises`, `Notes`. The whole package is at zero `D` findings, so a docstring that drifts fails CI rather than landing.

`tests/test_docstrings.py` checks what ruff cannot: that a documented parameter exists in the signature (`**kwargs` functions, which document the keys they read, and the four decorated entry points are exempt), that no dead string follows a docstring, and that every module opens on its docstring and closes it with the common `Project / Authors / Copyright / License` block, one blank line before the first import.

**Re-read the docstrings at every change of behaviour**, not only those of the functions edited. ruff and `test_docstrings.py` check the form, never whether the prose still tells the truth: grep for what the change touches (a keyword, a value, an example like `5.49×10⁷`) across `pyvoa/`, and above all in the public docstrings of `front.py`, which are what the published documentation shows. `front.map()` kept describing `show_values` as always scientific after `scientific_label()` stopped being so. The `CHANGELOG.md` entry, when there is one, gets the same check.

Two per-file exemptions: `examples/*` is exempt from `D` entirely, being documentation rather than library code like the notebooks; `tests/*` is exempt from `D100`–`D104` only, since a test documents itself through its name and its assertions, but a test docstring that *does* exist is held to the convention like everything else. The ruff version is **pinned** in the `dev` extra and in the workflow, because ruff widens its default selection between releases and an unpinned gate would start failing on its own.

Four exceptions are deliberate, and the reasoning is recorded next to them in `pyproject.toml` — do not "fix" the underlying code to satisfy these rules:

- **BLE001** — `except Exception:` followed by `raise PyvoaError(...)` is the intended pattern, since `PyvoaError` is the library's single documented exception type.
- **DTZ001 / DTZ007 / DTZ011** — epidemiological series are indexed by calendar dates, which have no timezone. Making them tz-aware would shift dates near midnight.
- **E402, `pyvoa/front.py` only** — the module sets a `FutureWarning` filter before importing pandas/geopandas so those imports stay quiet for notebook users, and it exposes the singleton's methods at module level after instantiating it.

`# noqa: F401` on the optional-backend probes in `visualizer.py` and on `import google.colab` in `tools.py` is also intentional: importing *is* the availability test there.

The bokeh callbacks in `pyvoa/js/` open on a `/* */` comment shaped like a module docstring (summary, `Parameters`, the common block). `test_docstrings.py` requires that comment to list exactly the `args=` keys of the `CustomJS` that loads the file, plus `cb_obj` / `value`, so **an argument added to or dropped from such a `CustomJS` needs its line in the `.js` header**. `tests/test_js.py` runs the callbacks in node (from the PATH, else from `nodejs-wheel-binaries` in the `dev` extra; skipped without node except on CI) against stand-in models, and checks `slider_callback.js` column by column against `rank_locations` / `gather_others` / `addcolumnshisto` / `addcolumnspie`: a change to one of those Python functions needs its twin in the JS, or the parity test fails.

Dead assignments are commented out rather than deleted, so the original intent stays readable.

## Continuous integration

`.github/workflows/ci.yml` runs six jobs on push to `main` and on every pull request, plus two (`conda`, `network`) on the Monday cron and manual dispatch only:

- `lint` — pinned ruff, installed alone so the job does not build geopandas.
- `test` — python 3.10/3.11/3.12/3.13/3.14 (matching the classifiers), the offline suite, coverage written to the GitHub Actions job summary and uploaded as a `coverage.xml` artefact. There is no third-party coverage service, hence a CI badge in `README.md` but no coverage badge.
- `os` — the offline suite on `macos-latest` and `windows-latest`, python 3.10 and 3.14, no coverage. Windows keeps its cp1252 default encoding on purpose: that is what broke `import pyvoa.front` there (fixed in `8550e10`), and `tests/test_packaging.py` refuses any text-mode `open()` without `encoding=` in `pyvoa/`. To rehearse that job here, build a user-level cp1252 locale and run the suite under it: `localedef -f CP1252 -i fr_FR <dir>/fr_FR.CP1252`, then `LOCPATH=<dir> LC_ALL=fr_FR.CP1252 PYTHONUTF8=0 pytest` (checked on 2026-10-23: it reproduced the four Windows-only test failures of `ad88fad` exactly).
- `minimum` — the same offline suite on python 3.10 with every direct dependency pinned to the lower bound declared in `pyproject.toml` (`uv pip install --resolution lowest-direct`). `test` always resolves to the newest release, so without this job the floors would be unverified claims. If you raise a floor, this is what proves it was necessary; if you lower one, this is what proves it works.
- `paper` — `tests/test_paper.py` alone, with `--noconftest` and pytest as its only install, so the manuscript is checked against the code it describes without building the scientific stack.
- `conda` — the offline suite on `windows-latest` in a conda environment, python 3.13, twice: the scientific stack from Anaconda's `defaults` channel (no contextily there: pip brings it) and from `conda-forge`, then `pip install -e ".[dev]"` on top, which replaces a conda package only below a floor of pyvoa — the setup of a Windows user, and how contextily 1.6 reached one (`aab95a0`). `setup-miniconda@v4`, `bash -el {0}`, `CONDA_PLUGINS_AUTO_ACCEPT_TOS=yes` for `defaults`. Green at its first run (2026-10-26). Cron and dispatch only: conda is slow to set up.
- `network` — the `@pytest.mark.network` tests, restricted to the weekly cron and manual dispatch, so an upstream outage can never block a pull request. It runs twice: with the newest dependencies on python 3.12, and at the declared floors on python 3.10 (the `minimum` resolution), since the offline suite parses small fixtures only and a floor too low for a real file would show nowhere else. `tests/test_sources.py` is the longest of them (a few minutes, every database parsed): it compares each database with an independent raw read of its files, `read_raw()`, which mirrors the JSON rules (`drop`, `selections`, `replace`, melt, `splitwhere`, `cumulative`) — a new rule in the parser needs its twin there. The locations a parse leaves out on purpose are listed in its `LEFT_OUT`; a new gap means a location stopped resolving. `test_network.py::test_every_geographic_reference_comes_from_the_archive` builds the whole geography on an empty cache, in both modes, and fails on any download outside `https://zenodo.org/` not listed in its `NOT_ARCHIVED` (empty): a 404 from Zenodo in its message means the file is missing from the Bulk — deposit it in a new version and bump the id; any other Zenodo status is a hiccup, rerun.

`.github/workflows/push-email.yml` mails every push, branch or tag deletion and published release to `contact@pyvoa.org` (a deletion does not trigger `push`, hence its own `delete` event), since GitHub retired its own push emails on 2026-10-15. It runs the runner's python with the standard library alone — no checkout, no third-party action — and logs in to OVH's `ssl0.ovh.net:465` with the secrets `SMTP_USERNAME` / `SMTP_PASSWORD`; without them it warns and sends nothing. The SMTP login is the mailbox address `tristan@pyvoa.org`, not the `0351-…/tristan` web login (which OVH's SMTP refuses). Machine-local, `~/.ovh_smtp` (mode 600) holds three lines: sender address, SMTP login, password — never echo the last.

`.github/workflows/docs.yml` is a second workflow, kept apart because publishing needs `pages: write` and `id-token: write`, which the test workflow has no business holding. Its `build` job installs the package and `docs/requirements.txt` and runs `make -C docs html`; the Makefile passes `-W`, so a docstring that stops rendering fails the build rather than degrading the published page. `deploy` runs only on `main` and hands the artefact to GitHub Pages, which serves it at <https://pyvoa.github.io/pyvoa/>. A pull request builds the docs but never publishes them.

The optional backend (`folium`, with `branca`) is in `autodoc_mock_imports` in `docs/conf.py`: it is not a hard dependency, so it is not present in the environment the workflow builds from, and mocking is what lets the docs cover every backend without installing them. matplotlib and bokeh are dependencies and are read for real. autodoc still reads the real `pyvoa` modules — only the third-party names they import are stubbed.

The bokeh callbacks of `pyvoa/js/` are documented on `docs/api/js.rst` by a local extension, `docs/_ext/jscallbacks.py`: its `jscallbacks` directive lists every `.js` of the directory, turns its header comment into reST with napoleon's `NumpyDocstring` and declares it as a `js:function` of Sphinx's own javascript domain, followed by its source. A new callback is therefore documented without a page of its own, but its header must stay numpydoc, or `-W` fails the build.

Every non-python file of `pyvoa/` must be matched by `[tool.setuptools.package-data]`, or the wheel leaves it out without any error: 0.5.0 went to PyPI without `pyvoa/js/`, which broke every bokeh chart of an installed copy. `tests/test_packaging.py` compares the globs with `git ls-files`.

Two ways to break the docs build without touching a docstring. **A module added to or renamed in `pyvoa/` needs its own `.rst` under `docs/api/`** — `kwarg_options.py` becoming `kwargs_options.py` turned the build red, which under `-W` is how a silently missing page surfaces; `sphinx-apidoc` would generate the stubs, at the cost of the hand-written grouping in `backends.rst` and `front.rst`. And **`docs/_static` is kept in git by a `.gitkeep`**: `conf.py` names it in `html_static_path`, Sphinx warns fatally under `-W` when it is missing, and git does not track empty directories, so without that file the build passes locally and fails on CI alone. Rehearse a docs change from `git archive`, never from a copied working tree.

`get`, `plot`, `hist` and `map` are defined with the signature of the innermost function of their decorator chain, so autodoc would advertise a `fig` parameter no caller can pass. An `autodoc-process-signature` hook at the foot of `docs/conf.py` rewrites those four to `(**kwargs)`. That correction lives in the docs config on purpose: putting a signature line in the docstring instead would fail the `D` rules.

## Architecture

### Database configuration

Each supported database is described by a JSON file in `pyvoa/data/`. These files specify: data URLs, column definitions with aliases, granularity (country/region/subregion), and parsing rules. Two dataset keys are easy to confuse: `names` declares the columns of a CSV shipped **without** a header line (`ebolardc`), while `namedata` marks a *wide* file whose columns are dates and triggers a melt to long form (`jhu`, `jpnmhlw`) — a file that is already long must not carry it. `splitwhere` (`{"separator": ",", "keep": -1}`) cuts a composite location such as `"Gaines, Texas"` down to the part the database is indexed by; the parser then sums the rows that collapse onto the same `(date, where)`, which is how `measles-usa` and `jhu-usa` aggregate counties into states. `dateformat` (a `strftime` pattern, e.g. `"%d/%m/%Y"` for `govcy`) fixes how the `date` column is read; without it the parser uses pandas' `format="mixed"`, which reads an ambiguous `9/3/2020` month-first — so any day-first source needs the key.

`merge` (top level, `{"FRA": ["GLP", "MTQ", "GUF", "REU", "MYT", "PYF"], "GBR": ["JEY", "GGY"]}` in `owid`, `europa`, `mpoxgh` since 2026-10-27) folds locations the source lists apart into their country, by the code the source uses. Unlike a `replace` onto one location, it does not sum blindly: `carry_merged_totals()` carries each part's running totals (`tot_…`, `total_…`) over the dates its country has — France and its territories do not report on the same days, and a naive sum gave France Guadeloupe's total on a day only Guadeloupe reported — then `sum_rows()` sums the counts and averages the columns marked `"intensive": true` (rates per inhabitant: owid's `…_per_million`, `…_per_hundred`, reproduction rate, GDP per capita…) weighted by `GeoInfo` population. Only groups holding a merged row are averaged: owid's East Timor, listed twice, is summed as before. `normbypop()` adds the merged parts' populations to their country. `tests/test_sources.py::merge_raw` is the twin: a change to one needs the other.

Two column keys handle sources that report *increments* rather than totals, as `measles-usa` does. `cumulative: true` runs a `cumsum()` per location at parse time, since pyvoa's `what` has no cumulating step and every `tot_*` series is expected to be cumulative already. That sum stops at the first missing day, so a sparse source must also carry `fillmissing: true`, which turns the days `fill_missing_dates()` inserted into zeros first. Both are opt-in per column: the databases that used `cumulative` before are dense and unaffected. This relies on `fill_missing_dates()` leaving the days it inserts as NaN — it must never forward-fill them (`cf7bb53` did, which repeated the previous day's increment before the `cumsum`); forward-filling the cumulative series is `GPDBuilder.get`'s job. The same function also drops the timezone of a tz-aware source (rki is stamped in UTC) before reindexing on its naive daily range; without that, `cf7bb53` left every rki value NaN. Adding a new database means adding a JSON file and no Python changes in most cases. `CONTRIBUTING.md` §6 has the checklist for new-database PRs (open licence, stable URL, ISO 3166-resolvable geography, documented caveats).

### Caching

Downloaded files are cached under `~/.cache/pyvoa.data_<username>/`. Files smaller than 1000 characters are considered corrupt/empty and re-downloaded. Cache invalidation is CRC32-based (in `tools.py`).

### Data source mode: archive vs live

`get_local_from_url()` in `tools.py` serves **every** download — database payloads *and* the ~20 reference pages `geo.py` scrapes — from a frozen Zenodo record by default: any non-Zenodo url is rewritten to `https://zenodo.org/api/records/23601685/files/<netloc>_<crc32>/content` (record 23601685, 23 October 2026: 23599920 plus the linssen flag list, the INRB WorldPop counts of the DRC health zones and those health zones *reduced to their geometry* — the INRB geojson also carries INSP, ACLED and Flowminder data, not ours to redistribute, so a refreshed copy must be reduced again (keep `nom`, `zscode`, `province`, geometry). 23599920 itself was record 23212632 of 7 October — the version of 18784098 that added the Japanese geography in 23198224, less the sentiweb page of the withdrawn `sentinellesIRA` — plus `hub.arcgis.com_2789866989`, the ONS lookup of English districts to regions whose old geoportal1-ons address died; a Zenodo version gets a new id, so depositing a file means bumping this id, and the new version must carry every file of the previous one), and the caller's `expiration_time` is forced to 0 so an archived file is fetched once and never again. That is what makes a given release reproducible.

The global `_live_mode` (`get_live_mode()` / `set_live_mode()` in `tools.py`, same shape as `_verbose_mode`) turns that off **for the data files of the databases only**. `get_local_from_url()` never reads it: its `live` argument defaults to False, so every download that does not pass `live=True` — all of `geo.py`, the ~20 reference pages and geometries — comes from the archive in both modes (since 2026-10-23: on an empty cache, live mode had broken `GeoRegion`, the UN M49 table of Wikipedia no longer parsing, and the CHL/IND/MYS geographies, dead upstream). `jsondb_parser.get_parsing()` alone reads the global mode, picks the file (`urlparent` in live mode, else `urldata`) and passes `live='zenodo.org' not in url` — the flag follows the file actually read, never the mode alone. Do not make a geo download follow the mode again. When the mode is on:

- the Zenodo rewrite is skipped, so the original url is fetched;
- the caller's `expiration_time` is honoured again (`jsondb_parser` passes 10000 s);
- `jsondb_parser.get_parsing()` reads `datasets['urlparent']` — the upstream source declared in the JSON description — instead of `datasets['urldata']`, which is the Zenodo mirror.

The cache filename is `netloc + crc32(url)`, so the archived and the live copy of the same dataset land in different files and switching mode cannot corrupt either.

The user-facing switch is `front.setlive(live=True)` / `front.getlive()`, exported at module level like everything else on the singleton (`pv.setlive(True)`). Changing the mode resets `self.db = ''`. That reset was needed while `setwhom()` early-returned when the requested database was already the current one; since late September 2026 `setwhom()` is no longer skipped for the current database and redoes what `reload` asks (parse, or read the pickles back), so the reset is only a safeguard now. The pickles are written and read by `GPDBuilder.factory(reload)` alone; `setwhom()` only calls it. `reload=False` does not parse: `setwhom()` builds the `GPDBuilder` with `parse=False`, and the builder's `get_parserdb()` only creates the `DataParser` when something asks for it (`getwhichinfo()`, `getwhom(detailed=True)`). Anything new in the builder that reads `self.currentdata` directly would bring the parse back — go through `get_parserdb()`; `tests/test_network.py::test_setwhom_without_reload_reads_the_pickles_and_does_not_parse` guards it.

**URL fields in the JSON descriptions.** Three keys, with one meaning each:

- `urldata` — what is actually downloaded by default: the Zenodo mirror. Mandatory (`checkmetadatastructure`).
- `urlparent` — the live data *file* upstream, used in live mode. Every shipped dataset carries one, and `tests/test_jsondb_parser.py::test_every_shipped_dataset_declares_a_live_source` keeps it that way.
- `urlmaster` — the human-readable page of the provider (a GitHub repo, a data.gouv.fr dataset page). Optional, purely informative, never fetched.

A database added after the last archive run has no Zenodo copy at all (`ebolardc` is the first). `get_local_from_url()` handles that by itself: if the mirror answers with an error or with less than 1000 characters, it falls back to the original URL, so a new database works in both modes without a Zenodo deposit.

A dataset whose `urldata` is not a Zenodo URL has no mirror *by design* and is read live whatever the mode: `jsondb_parser` passes `live=True` to `get_local_from_url()`, which skips the archive lookup and honours the expiration. `ebolardc` is in that case since October 2026 (INSP asks to be consulted before any republication, so its Zenodo record 23165598 is no longer read); `tests/test_readme.py` requires such a database to be marked *live only* in the README.

A dataset with no `urlparent` falls back to `urldata` with a `PyvoaWarning`, but none is in that case today.

**Four databases are dead upstream** and therefore only work from the archive, whatever `urlparent` says: `phe` (all five datasets — `api.coronavirus.data.gov.uk` no longer resolves; UKHSA moved to `api.ukhsa-dashboard.data.gov.uk`, whose API is not a drop-in replacement), `minciencia` (404), and `moh` datasets #1 and #3 (the upstream repo renamed the files to `epidemic/deaths_state.csv` and `vaccination/vax_state.csv`, whose columns still need checking against the JSON). Their `urlparent` values are the historical ones and have deliberately not been touched. Since 2026-10-27 each of those datasets carries `"archiveonly": "<reason>"`: in live mode the parser reads its `urldata` (the archive) instead and emits one `PyvoaWarning` per database naming the reasons; `tests/test_readme.py` requires a database with such a dataset to be *archive only* in the README, and `test_sources.read_raw` skips the `urlparent` of such a dataset too. `moh` datasets #0 and #2 are alive: their archive was refreshed on 2026-10-27 (record 23698918, to 2025-05-31), #1 and #3 kept as they were.

### Geographic normalization

All location names are normalized through `tostdstring()` (a module-level function in `tools.py`, not a `GeoManager` method), which strips accents via `unidecode`, collapses whitespace and hyphens, and upper-cases. Country names, ISO3 codes, regions, and subregions are all supported. Mappings use `pycountry` and `pycountry_convert`.

### Country geographies (`GeoCountry`)

`_country_info_dict` maps an ISO3 code to one geometry file, `_source_dict` adds the auxiliary sources, and one `elif self._country == 'XXX':` branch in `__init__` normalises whatever that file ships into `name_subregion` / `code_subregion` / `name_region` / `code_region` / `geometry` (plus optional `population_subregion`, `flag_subregion`, …). Everything downstream — `get_subregion_list()`, the region dissolve in `get_data(True)`, `jsondb_parser` — only ever sees those normalised names.

`COD` (Democratic Republic of the Congo) is the geography of the Ebola database: 519 health zones (*zones de santé*) from the INRB/UMIE build, grouped in the 26 provinces. The provinces carry no code upstream, so they are resolved to their ISO 3166-2:CD code through `pycountry` keyed on `tostdstring(name)` — all 26 match. Population comes from the WorldPop count shipped by the same repository. The geojson also embeds the whole epidemiological payload as nested properties; the branch keeps the geographic columns only.

### Error handling

`PyvoaError` (in `tools.py`) is the single exception type of the library — there is no hierarchy, and the older `PyvoaTypeError` / `PyvoaKeyError` / `PyvoaDbError` / `PyvoaWhereError` / `PyvoaLookupError` / `PyvoaConnectionError` / `PyvoaNotManagedError` names no longer exist. It is a real `Exception` subclass and must always be **raised**, never called as a bare statement (a bare call constructs the object, prints the banner and then does nothing). It renders its coloured banner at construction time, so the message still reaches the end user when the traceback is hidden, as in a notebook.

`PyvoaWarning` and `PyvoaInfo` are *not* exceptions: they are display functions gated on the verbosity (`> 0` and `> 1` respectively).

### Verbosity

Global `_verbose_mode`: 0 = silent, 1 = info, 2 = debug. Use `verb()` / `info()` from `tools.py` for conditional output — do not use bare `print()` in library code.

### Visualization backends

matplotlib and bokeh are dependencies of `pyvoa` since 2026-10-19 (`pyvoa-full`, which only added those two, is retired: do not bring it back); folium is an optional import that fails gracefully. The seaborn backend was removed by Olivier Dadoun on 2026-10-27 (`visu_seaborn.py` gone, `vis` is `matplotlib` or `bokeh`). `AllVisu` discovers available plot methods via `dir()` + `callable()`. Matplotlib backend uses a decorator (`decomatplotlib`) to inject logos and titles.

**Checking a bokeh chart means rendering it in a browser.** Inspecting the Python object proves nothing about what BokehJS draws, and `jupyter nbconvert --execute` does not run JavaScript either. Two regressions got through that way in October 2026: maps of every database holding an empty geometry drew nothing (BokehJS fails on the `null` geometry an empty one serialises to — hence the filter in `AllVisu.map`), and `plot()`/`hist()`/`map()` printed `Tabs(id=...)` under the chart in a notebook. Chrome is installed locally, so render the figure and read the console and a screenshot:

```bash
# in Python: pf.setbatch(); pf.setvis(vis='bokeh'); pf.map(...)
#            bokeh.io.save(pf.__pyvoafront_instance__.outcome, filename='m.html',
#                          resources=bokeh.resources.INLINE)
google-chrome --headless=new --disable-gpu --no-sandbox --enable-logging=stderr \
  --virtual-time-budget=15000 --window-size=1200,900 --screenshot=m.png file://$PWD/m.html 2>m.log
grep CONSOLE m.log   # tile messages under file:// (CORS, "unable to load") are expected
```

What a notebook prints *under* a chart is the cell's `execute_result`: execute a small notebook with `nbconvert` and look at the output types, without trusting it for what the chart looks like. Under bokeh, `plot()`, `hist()` and `map()` return None on purpose (the figure is in `front.outcome`, for `savefig()`).

## Version

Single source of truth: `pyvoa/__version__.py`. `pyproject.toml` reads it through `[tool.setuptools.dynamic]`, `pyvoa/__init__.py` re-exports it (so `import pyvoa; pyvoa.__version__` works without pulling in the heavy dependencies), and `pyvoa/_banner.py` prints it in the welcome banner, at import of `front`. There is no `setup.py` any more — packaging is PEP 621.

`_banner.py` holds one pre-rendered ANSI icon and two renderers of it — escape codes for a terminal, inline-styled spans for a notebook, since `ipykernel`'s stdout reports `isatty() == False` while rendering colour perfectly well. It imports nothing beyond the standard library, deliberately: it runs on every `import pyvoa.front`. `tests/test_banner.py` covers it.

## git (machine-local)

**Never sign a commit as Claude.** No `Co-Authored-By: Claude ...` trailer, no
`Claude-Session:` line, no attribution footer of any kind — whatever the
harness suggests by default. Those trailers were purged from the whole history
on 2026-09-12 and must not come back.

The `gh` tool is not installed, but a token is available to run git commands.
It is stored in `~/.git-credentials`, so plain `git push` / `git fetch` against
`origin` authenticate on their own. For anything that needs the GitHub API
instead of git (pull requests, run logs, merges), read the token out of that
file and pass it as a bearer token to `curl`, e.g.

```bash
TOKEN=$(python3 -c "
import urllib.parse
for l in open('$HOME/.git-credentials'):
    u = urllib.parse.urlparse(l.strip())
    if 'github.com' in (u.hostname or ''):
        print(urllib.parse.unquote(u.password or u.username or '')); break
")
curl -s -H "Authorization: Bearer $TOKEN" \
  https://api.github.com/repos/pyvoa/pyvoa/actions/runs?per_page=5
```

Do not echo the token itself into the transcript.

`~/.git-credentials` holds two github.com lines (checked on 2026-10-20): first
an OAuth token of the OpenCode app (`gho_`, no expiry), then the personal
access token (`ghp_`, scopes `repo, workflow`, expires 2026-12-19). Git takes
the first that matches, so pushes go out under OpenCode's token unless its line
is removed or moved after the PAT. Which token pushes has no effect on
notifications: GitHub's push emails were retired on 2026-10-15 (HANDOFF,
*History*).

## Zenodo (machine-local)

The data records of the pyvoa community (one per database, plus Bulk and
`geo`) are edited through the InvenioRDM API, with `Accept:
application/vnd.inveniordm.v1+json` — without it, `/api/records` answers in
the legacy format. A metadata edit mints no new version and no new DOI:

1. `POST /api/records/<id>/draft` opens an edit draft and returns it;
2. `PUT /api/records/<id>/draft` with the draft's `metadata`, `access`,
   `files`, `pids`, `custom_fields`, only the field to change modified — the
   other fields go back as they came;
3. `POST /api/records/<id>/draft/actions/publish` (202).

The legacy `deposit/depositions` API, which `examples/notebooks/test_zenodo.ipynb`
uses for new deposits, replaces the whole metadata block on `PUT` and can lose
fields on a round trip: do not use it to edit. Earlier versions of a record
are edited the same way, by their own id.

Pitfalls:

- A vocabulary licence must go back as `{"id": …}` alone; with its title and
  description as well, the draft fails validation. A free-text licence
  (`rki`'s DL-DE/by-2.0) has no id and goes back as it is.
- A `PUT` that fails validation still saves the draft. Re-read the draft
  before retrying — a script that *swaps* two values will swap them back.
- Zenodo is slow (up to half a minute per call) and answers 500 or 504 under
  load, more so with parallel requests. A failed publish usually leaves the
  draft saved: check `GET …/draft` (404 means published) and publish again.
  A publish retried after a 5xx can answer 404 because the first attempt went
  through: verify on the record, not on the status code.
  Three parallel workers are tolerated; more get connections dropped.
- `GET /api/user/records?allversions=true` lists every record of the account,
  drafts included (`status: new_version_draft` — never publish one by
  accident).

The token is in `~/.zenodo_token_43047` (mode 600; it needs the scopes
`deposit:write` and `deposit:actions`). It reaches the 62 records of its
account — every data record pyvoa reads, `sumeau` and `measles-usa` included —
though they were once thought to sit on two accounts. Read it from the file, never echo it. Zenodo creators
and contributors follow `AUTHORS` (name, ORCID, affiliation); our side as
DataCurator on the data records is the organisation `pyvoa.org`.
A data record is titled `<key> — <description> (mirror for pyvoa)`, the
description naming the disease and the geography; its publication date is the
deposit date, and the first and last dates in its data form its single
*Collected* date (DataCite usage).

## data.gouv.fr (machine-local)

The reuses of the `pyvoa-python-virus-open-analysis` organisation (ex-`python-covid-analysis`, id `5ffc533f00bfcd36835bd37b`; reuse ids in HANDOFF,
*History*) are edited through the data.gouv.fr API, `/api/1/reuses/<id>/`,
the key in the `X-API-KEY` header, read from `~/.datagouv_token` (mode 600) —
never echo it. A `PUT` with only the fields to change leaves the others as
they are (checked on 2026-10-19: a description-only `PUT` kept the six linked
datasets). Save the reuse with a `GET` first, to put it back if needed.

## PyPI (machine-local)

The PyPI tokens are in `~/pypi_token.txt`: two of them, labelled `jeton1` and
`jeton2`, each on its own line after its label. Read them from the file, never
echo them. Both upload to `pyvoa` and to `pyvoa-full` (checked on 2026-10-19).
With twine, the user name is `__token__` and the password is the token.

Publishing to PyPI cannot be taken back — a version, once uploaded, can never
be uploaded again, even after deletion — so do it only when asked, for that
release. To check that a token still works without publishing anything, send
a file PyPI already has, byte for byte (`pip download --no-deps pyvoa==<v>`
then post it to `https://upload.pypi.org/legacy/`): an identical file is
accepted (200) and nothing changes, a bad or out-of-scope token answers 403.
They published pyvoa 1.0.0 and `pyvoa-full` 0.2.0, the last one, on 2026-11-05 (jeton1).

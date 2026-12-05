# pyvoa

[![CI](https://github.com/pyvoa/pyvoa/actions/workflows/ci.yml/badge.svg?event=push)](https://github.com/pyvoa/pyvoa/actions/workflows/ci.yml)
[![Docs](https://github.com/pyvoa/pyvoa/actions/workflows/docs.yml/badge.svg)](https://pyvoa.github.io/pyvoa/)
[![PyPI](https://img.shields.io/pypi/v/pyvoa)](https://pypi.org/project/pyvoa/)
[![Python](https://img.shields.io/pypi/pyversions/pyvoa)](https://pypi.org/project/pyvoa/)
[![Downloads](https://static.pepy.tech/badge/pyvoa)](https://pepy.tech/projects/pyvoa)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)](https://github.com/pyvoa/pyvoa/actions/workflows/ci.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21829901.svg)](https://doi.org/10.5281/zenodo.21829901)
[![SWH](https://archive.softwareheritage.org/badge/origin/https://github.com/pyvoa/pyvoa/)](https://archive.softwareheritage.org/browse/origin/?origin_url=https://github.com/pyvoa/pyvoa)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[pyvoa](https://pyvoa.org) (Python Virus Open Analysis) is a Python™ package that provides:

- easy access to COVID-19 and other viral disease datasets;
- tools for analysing and visualising these data through time series, charts and maps.

It is designed to be accessible to non-specialists, including high-school students learning Python, university students, science journalists and researchers unfamiliar with data extraction. Users can perform simple analyses with a few commands or build more advanced workflows in Python.

pyvoa retrieves data from multiple providers and returns them in a standardised format. Its geolocation layer reconciles country and region names, supports joins between datasets using different geographical labels, and provides geographical information for mapping. This layer can also be used independently for applications beyond viral data analysis.

## Installation

pyvoa requires Python ≥ 3.10 and is published on PyPI:

```bash
pip install pyvoa
```

A single package provides both data as pandas or GeoPandas objects and visualisations as charts and maps,
with Matplotlib and Bokeh backends installed as dependencies.

To work from a clone instead, see [CONTRIBUTING.md §3](CONTRIBUTING.md#3-development-setup).

## A first example

```python
import pyvoa.front as pf

pf.setwhom('owid')          # select a database — Our World in Data, worldwide, country-level data
pf.listwhich()              # list the available variables

# retrieve the data as a pandas DataFrame: one row per date and place
df = pf.get(where=['France', 'Italy', 'Spain'],
            which='total_deaths',
            what='daily',
            output='pandas')

# plot the same selection
pf.setvis('matplotlib')     # or 'bokeh'
pf.plot(where=['France', 'Italy', 'Spain'], which='total_deaths', what='daily')

# map total deaths across all places covered by the database
pf.map(which='total_deaths')
```

- `where` accepts a place name or a list of place names. Names are matched
  through the geolocation layer, regardless of case or accents
  (`'france'` matches `France`).

- `pf.listwhere()` lists the places covered by the selected database:
  countries for `owid`, French *départements* for `spf`, and so on.
  Requesting a place that is not covered raises a `PyvoaError` identifying
  that place.

- `what` specifies how the series is processed: `current` returns the
  original cumulative or instantaneous values, while `daily` and `weekly`
  return daily and weekly changes, respectively.

- `output` selects the return type: `pandas`, `geopandas`, `list`, `dict`
  or `array`.

Downloads are cached in `~/.cache/pyvoa.data_<username>/`, making subsequent
runs faster: `setwhom()` downloads only what the cache lacks. Calling
`pf.setwhom('owid', reload=False)` also skips the parsing, reading back the
result saved by a previous call; the first time, with nothing saved yet, it
parses the database as `reload=True` does.

### Archived data, live data

By default, pyvoa uses archive mode, retrieving data from the project’s Zenodo mirrors wherever available. These archived snapshots preserve reproducibility even when the original providers change or their files become unavailable. Databases available only from live online sources are an exception: archive mode automatically falls back to the provider.

To retrieve data from live online sources instead of the Zenodo mirrors:

```python
pf.setlive(True)            # use live online sources
pf.setwhom('owid')          # load the database in live mode
pf.getlive()                # True
pf.setlive(False)           # return to archive mode
```

The live online URL for each dataset is stored in the `urlparent` field of its JSON descriptor, alongside the `urldata` field used in archive mode. Switching modes clears the selected database, so call `setwhom()` again afterwards to load data from the newly selected source. Live and archived copies are cached separately and never overwrite each other. In live mode, cached files are downloaded again once they are more than a few hours old; archived files are downloaded once and retained.

Each archived file a release reads is named, with its Zenodo record and its MD5 checksum, in `pyvoa/archive.json`, shipped with the package. pyvoa checks every file it downloads from the archive against it, and refuses with an error a file whose checksum differs: a release reads the files it names, or none. It also checks the copy already in the cache, the first time it reads it in a session, since an older release may have stored another file under the same name; a copy that differs is downloaded again, with a warning. What `reload=False` reads back is not checked, being the result of a previous parse rather than a file of the archive: after upgrading pyvoa, or after such a warning, call `setwhom()` with `reload=True` once, so that the database is parsed again from the files this release names. The same list, with the DOI and the original source of each file, is Supplementary Material S2 of the SoftwareX paper ([`paper/supplementary/S2-archive-manifest.md`](paper/supplementary/S2-archive-manifest.md)). Files read from live online sources have no checksum to be checked against.

Live online sources provide the latest available data, but their availability and format are less predictable: a provider’s file may have moved, changed format or disappeared since your pyvoa release, and results may vary from day to day.

Some databases, such as `ebolardc`, are available only from live online sources. Others are available only through the Zenodo archive because their original URLs are no longer accessible.

### Exploring the API

The following introspection functions provide a quick way to explore the API. Each returns a standard Python list.

```python
pf.listwhom()      # available databases
pf.listwhich()     # variables available in the selected database
pf.listwhat()      # ['current', 'daily', 'weekly']
pf.listwhere()     # places covered by the selected database
pf.listoption()    # processing options, e.g. 'sumall', 'nonneg', 'smooth7', 'normalize:pop100'
pf.listvis()       # ['bokeh', 'matplotlib']
pf.listoutput()    # ['geopandas', 'pandas', 'list', 'dict', 'array']
```

## Supported databases

pyvoa includes 23 databases. `pf.listwhom()` returns the keys listed below, and `pf.setwhom(key)` selects a database. Each is described by a JSON file in [`pyvoa/data/`](pyvoa/data/). Adding a source usually requires only a new JSON descriptor, with no Python code to write (see [CONTRIBUTING.md §6](CONTRIBUTING.md#6-adding-a-new-database)).

By default, data are retrieved from Zenodo mirrors where available, preserving reproducibility even after the original files become unavailable. The *Availability* column indicates where each database can be accessed:

- **archive and live**: available from a Zenodo mirror and a live online source. Nineteen databases fall into this category, although an accessible source is not necessarily still updated.
- **archive and live (live recommended)**: `measles-usa`, included among those nineteen, tracks an ongoing epidemic. Its mirror preserves a snapshot, while the live online source provides more recent data.
- **archive only**: the original sources are no longer accessible for three databases. `phe` lost its API host, while files used by `minciencia` and `moh` were renamed or withdrawn.
- **live only**: `ebolardc` has no Zenodo mirror, so archive mode automatically falls back to the live online source. The database transcribes situation reports from the Institut National de Santé Publique, whose permission is required before republication.

Only the archived data provide reproducible results across retrieval dates; see [Archived data, live data](#archived-data-live-data).

The *Licence* column refers to the data licence specified by the provider and retained with the Zenodo mirror, where one exists. These terms govern reuse of the data and are separate from pyvoa’s MIT licence. For example, the licence for `imed` prohibits commercial use.

| Key | Disease | Coverage | Period (archived data) | Granularity | Provider | Licence | Availability |
|---|---|---|---|---|---|---|---|
| `covid19india` | COVID-19 | India | 2020-01-30 – 2021-06-01 | region | covid19india.org | CC BY 4.0 | archive and live |
| `covidtracking` | COVID-19 | United States | 2020-01-14 – 2021-03-07 | subregion (states) | The COVID Tracking Project | CC BY 4.0 | archive and live |
| `dgs` | COVID-19 | Portugal | 2020-11-11 – 2022-03-03 | region | Direção-Geral da Saúde, via DSSG Portugal | GPL-3.0 (DSSG compilation; DGS data without a published licence) | archive and live |
| `dpc` | COVID-19 | Italy | 2020-02-24 – 2025-01-08 | region | Dipartimento della Protezione Civile | CC BY 4.0 | archive and live |
| `ebolardc` | Ebola disease (Bundibugyo virus) | Democratic Republic of the Congo | from 2026-05-14 (live) | subregion (health zones) | Institut National de Santé Publique, via INRB/UMIE | INSP terms: attribution and permission required before republication | live only |
| `escovid19data` | COVID-19 | Spain | 2020-02-09 – 2023-07-02 | subregion (provinces) | escovid19data | CC BY 4.0 | archive and live |
| `europa` | COVID-19 | worldwide, except Czechia (missing upstream) | 2020-01-03 – 2023-05-03 | country | European Commission, Joint Research Centre | CC BY 4.0 | archive and live |
| `govcy` | COVID-19 | Cyprus | 2020-03-09 – 2022-04-14 | country | Government of Cyprus | CC BY 4.0 | archive and live |
| `imed` | COVID-19 | Greece | 2020-02-26 – 2022-12-20 | subregion | iMEdD Lab | CC BY-NC 4.0 | archive and live |
| `jhu` | COVID-19 | worldwide | 2020-01-22 – 2023-03-09 | country | Johns Hopkins University CSSE | CC BY 4.0 | archive and live |
| `jhu-usa` | COVID-19 | United States | 2020-01-22 – 2023-03-09 | subregion (states) | Johns Hopkins University CSSE | CC BY 4.0 | archive and live |
| `jpnmhlw` | COVID-19 | Japan | 2020-05-09 – 2023-05-09 | subregion (prefectures) | Ministry of Health, Labour and Welfare | CC BY 4.0 (via Public Data License 1.0) | archive and live |
| `measles-usa` | measles | United States | 2025-01-16 – 2026-10-02 | subregion (states) | Johns Hopkins University Measles Tracking Team | CC BY 4.0 | archive and live (live recommended) |
| `minciencia` | COVID-19 | Chile | 2020-03-30 – 2021-01-08 | subregion | Ministerio de Ciencia, Tecnología, Conocimiento e Innovación | CC0 1.0 | archive only |
| `moh` | COVID-19 | Malaysia | 2020-01-25 – 2025-05-31 | subregion (states) | Ministry of Health | Open Data 1.0 Government of Malaysia | archive only |
| `mpoxgh` | mpox | worldwide | 2022-05-01 – 2026-04-30 | country | Global.health, via Our World in Data | CC BY 4.0 | archive and live |
| `owid` | COVID-19 | worldwide | 2020-01-01 – 2024-08-14 | country | Our World in Data | CC BY 4.0 | archive and live |
| `phe` | COVID-19 | United Kingdom | 2020-01-30 – 2023-11-22 | subregion | Public Health England / UKHSA | OGL v3.0 | archive only |
| `rki` | COVID-19 | Germany | 2020-03-02 – 2023-01-26 | subregion (*Kreise*) | Robert Koch Institute, via covid-19-germany-gae (J.-P. Gehrcke) | dl-de/by-2-0 | archive and live |
| `sciensano` | COVID-19 | Belgium | 2020-03-01 – 2025-04-30 | region | Sciensano | CC0 1.0 | archive and live |
| `spf` | COVID-19 | France | 2020-03-18 – 2023-07-10 | subregion (*départements*) | Santé publique France | Licence Ouverte / Etalab 2.0 | archive and live |
| `spfnational` | COVID-19 | France | 2020-03-18 – 2023-06-30 | country | Santé publique France | Licence Ouverte / Etalab 2.0 | archive and live |
| `sumeau` | COVID-19 (SARS-CoV-2 in wastewater) | France | 2022-08-01 – 2026-10-12 | country | Santé publique France (SUM'Eau) | Licence Ouverte / Etalab 2.0 | archive and live |

The *Period* column gives the first and last dates of the archived data, as `tests/test_sources.py` compares them with their source. Several providers have stopped updating their COVID-19 datasets; in live mode, a database its provider still updates extends past this period, and `pf.setwhom()` displays the latest date when a database is selected. The disease, the provider, the licence and the availability of each database also come from its JSON descriptor: `pf.listwhom(detailed=True)` returns them, with no network needed, and `pf.setwhom()` recalls them when it selects a database, unless the verbosity is 0.

The records are daily, except those of `dgs`, `mpoxgh` and `sumeau`, the test counts of `spf` (`tot_P`, `tot_T`), and the cases, deaths and excess mortality of `owid`, which are weekly: `owid` gives its cases and deaths every day, with their rates per million, but changes them on Sundays only. `measles-usa` and the reproduction number of `spf` (`cur_idx_R`) are updated at irregular intervals, about once a week (median 7 days), and `minciencia` twice a week, on Mondays and Thursdays. pyvoa gives every location every day; see the notes of `get()` for how the days a source leaves empty are filled.

## Documentation and examples

- [`examples/notebooks/`](examples/notebooks/) — Jupyter notebooks:
  `PyvoaForBeginners.ipynb` introduces the main features;
  `GeoByExamples.ipynb` explores the geolocation layer independently;
  `PyvoaFront-withINSEE.ipynb` shows how to use pyvoa’s visualisation
  tools with an external dataset;
  and `PaperExamples.ipynb` runs the examples of the software paper.
- [`examples/pyfiles/`](examples/pyfiles/) — Python scripts:
  `pyvoa_for_beginners.py` and `geo_by_examples.py`, the script
  equivalents of the first two notebooks, write their charts to files;
  `insee_deaths.py`, the script equivalent of `PyvoaFront-withINSEE.ipynb`,
  passes pyvoa a DataFrame built from INSEE death records;
  `paper_examples.py`, the script equivalent of `PaperExamples.ipynb`,
  reproduces the examples of a forthcoming software paper and writes its
  figures.
- [pyvoa.org](https://pyvoa.org) — the project website.
- `pf.whattodo()` — a quick reference within a Python session. It returns
  a DataFrame listing all keywords accepted by `get`, `plot`, `hist`
  and `map`, along with their allowed values.

pyvoa works in Jupyter notebooks, whether run locally or on hosted services
such as Google Colab or Binder. It can also be used directly from a Python
script or an interactive console.

## API reference

The API reference is generated from the docstrings and is available at
[pyvoa.github.io/pyvoa](https://pyvoa.github.io/pyvoa/).

To build it locally, run:

```bash
pip install -r docs/requirements.txt
make -C docs html
```

Then open `docs/_build/html/index.html` in your browser.

## Community and support

- **Questions about using pyvoa** — ask in [GitHub Discussions](https://github.com/pyvoa/pyvoa/discussions). Beginner questions are welcome: pyvoa is designed to be accessible to people new to data analysis.
- **Bug reports and requests for new data sources** — [open an issue](https://github.com/pyvoa/pyvoa/issues/new/choose). Before reporting a problem, see [SUPPORT.md](SUPPORT.md) for support channels and the [checks worth running first](SUPPORT.md#before-you-report-a-bug). Many problems arise from changes to the original data sources.
- **Contributing** — see [CONTRIBUTING.md](CONTRIBUTING.md), including the checklist for [adding a new database](CONTRIBUTING.md#6-adding-a-new-database).
- **Community guidelines** — all participants are expected to follow our [Code of Conduct](CODE_OF_CONDUCT.md).
- **Security or privacy concerns** — contact [contact@pyvoa.org](mailto:contact@pyvoa.org) privately rather than opening a public issue.

## Citation

If you use pyvoa in your work, please cite it. Citation metadata is provided in
[CITATION.cff](CITATION.cff). On GitHub, select *Cite this repository* to
generate a formatted citation.

See [AUTHORS](AUTHORS) for authorship details and
[CONTRIBUTORS.md](CONTRIBUTORS.md) for acknowledgements of other contributions.

## Funding

This work was supported by the IdEx « Université Paris Cité 2022 », funded by
the French State under the « Investissements d'avenir » programme [grant number
ANR-18-IDEX-0001]; and by the
« [Institut Covid-19 Ad Memoriam](https://institut-ad-memoriam.u-pariscite.fr/) »
of Université Paris Cité.

The pyvoa team is required to acknowledge both funding sources in its publications, presentations and other project materials; see the *Funding* section of [AUTHORS](AUTHORS). Users of pyvoa are not required to acknowledge these funding sources in their own work.

## Licence

pyvoa’s code is released under the [MIT licence](LICENSE). The data remain
subject to their providers’ respective licences, listed in the
[supported databases](#supported-databases) table.

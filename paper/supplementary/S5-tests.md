# Supplementary Material S5: the tests of the release

## In short

For R1.5, R2.1, R3.5, R4.6, R6.8 and E.1: the continuous integration of pyvoa 1.1.0 (tag `v1.1.0`), run [48074837010](https://github.com/pyvoa/pyvoa/actions/runs/48074837010) on its commit, 2026-12-08; 18 of its 18 jobs succeeded. GitHub deletes the logs of a run after 90 days: this page keeps what they say.

- **Offline suite**: 637 tests pass on each of 12 configurations (Linux, macOS, Windows, conda, Python 3.10 to 3.14, the lowest declared dependencies), with a line coverage of 68 % where it is measured (85 % with the network tests, measured once on a local machine). Network access is refused to these tests.
- **Network tests**: 163 tests pass in each of 2 jobs, with the newest and the lowest declared dependencies: they build the geography and check every resource against its source files (Supplementary Material S3).
- **Live sources**: the same comparison on the providers' current files. **Checks**: lint, consistency of the paper with the code, known vulnerabilities of the dependencies.

In the offline suite, one test does not pass by design in each of these ways:

- skipped: the check of Supplementary Material S4, which was measured after the tag, on the published wheel.
- xfailed: a check of the length of this manuscript, expected to fail until its final version.

## The jobs

The jobs run with the newest releases of the dependencies, except the *oldest* ones, at the lowest versions pyvoa declares: pandas 2.1.1, geopandas 1.0.0, numpy 1.26.0.

| Job | System | Python | Passed | Failed | Skipped | Xfailed | Coverage | Outcome |
|---|---|---|---:|---:|---:|---:|---:|---|
| pytest (macos-latest, python 3.10) | macOS 26.7.2 | 3.10.11 | 637 | 0 | 1 | 1 | – | success |
| pytest (macos-latest, python 3.14) | macOS 26.7.2 | 3.14.10 | 637 | 0 | 1 | 1 | – | success |
| pytest (oldest allowed dependencies) | Ubuntu 26.04.1 | 3.10.22 | 637 | 0 | 1 | 1 | – | success |
| pytest (python 3.10) | Ubuntu 26.04.1 | 3.10.22 | 637 | 0 | 1 | 1 | 68 % | success |
| pytest (python 3.11) | Ubuntu 26.04.1 | 3.11.18 | 637 | 0 | 1 | 1 | 68 % | success |
| pytest (python 3.12) | Ubuntu 26.04.1 | 3.12.16 | 637 | 0 | 1 | 1 | 68 % | success |
| pytest (python 3.13) | Ubuntu 26.04.1 | 3.13.18 | 637 | 0 | 1 | 1 | 68 % | success |
| pytest (python 3.14) | Ubuntu 26.04.1 | 3.14.10 | 637 | 0 | 1 | 1 | 68 % | success |
| pytest (windows, conda conda-forge) | Microsoft Windows Server 2025 10.0.26100 | 3.13.18 | 637 | 0 | 1 | 1 | – | success |
| pytest (windows, conda defaults) | Microsoft Windows Server 2025 10.0.26100 | 3.13.18 | 637 | 0 | 1 | 1 | – | success |
| pytest (windows-latest, python 3.10) | Microsoft Windows Server 2025 10.0.26100 | 3.10.11 | 637 | 0 | 1 | 1 | – | success |
| pytest (windows-latest, python 3.14) | Microsoft Windows Server 2025 10.0.26100 | 3.14.10 | 637 | 0 | 1 | 1 | – | success |
| pytest -m network (newest dependencies) | Ubuntu 26.04.1 | 3.12.16 | 163 | 0 | 0 | 0 | – | success |
| pytest -m network (oldest dependencies) | Ubuntu 26.04.1 | 3.10.22 | 163 | 0 | 0 | 0 | – | success |
| pytest tests/test_sources.py, live sources | Ubuntu 26.04.1 | 3.12.16 | 115 | 0 | 0 | 0 | – | success |
| paper/code consistency | Ubuntu 26.04.1 | 3.12.16 | 25 | 0 | 2 | 1 | – | success |
| pip-audit (known vulnerabilities of the dependencies) | Ubuntu 26.04.1 | 3.12.16 | – | – | – | – | – | success |
| ruff | Ubuntu 26.04.1 | 3.12.16 | – | – | – | – | – | success |

## The tests, module by module

*Offline*, the default selection; *network*, `pytest -m network`.

| Module | Offline | Network | What it tests |
|---|---:|---:|---|
| `tests/test_banner.py` | 36 | 0 | Unit tests for pyvoa._banner. |
| `tests/test_charts.py` | 52 | 0 | Draw every chart for real, offline, and write it to a file. |
| `tests/test_docstrings.py` | 64 | 0 | Consistency of the docstrings with the code they document. |
| `tests/test_front.py` | 64 | 0 | the user interface on small in-house tables with known values: the transformations of Section 2.2 (missing days, `daily`, `weekly`, `smooth7`, `nonneg`, `sumall`), the dates without a value, `where` and `which`, the catalogue |
| `tests/test_geo.py` | 78 | 0 | Offline unit tests for pyvoa.geo. |
| `tests/test_geopd_builder.py` | 8 | 0 | Offline tests of the population normalisation, GPDBuilder.normbypop(). |
| `tests/test_js.py` | 23 | 0 | The bokeh callbacks of pyvoa/js/, run in node. |
| `tests/test_jsondb_parser.py` | 66 | 0 | Unit tests for pyvoa.jsondb_parser. |
| `tests/test_network.py` | 0 | 48 | Tests that genuinely reach upstream servers. |
| `tests/test_packaging.py` | 2 | 0 | The files the package reads at run time are in the wheel. |
| `tests/test_paper.py` | 28 | 0 | Consistency between the software paper and the code it describes. |
| `tests/test_readme.py` | 9 | 0 | Consistency between README.md and the catalogue it advertises. |
| `tests/test_sources.py` | 0 | 115 | Every shipped database, against a direct read of the files it is parsed from. |
| `tests/test_tools.py` | 186 | 0 | Unit tests for pyvoa.tools. |
| `tests/test_visualizer.py` | 23 | 0 | Offline tests of the chart dispatcher, AllVisu. |
| **total** | **639** | **163** | |

## Coverage, module by module

Lines of `pyvoa/` the offline suite runs, from the coverage report of each Linux job, the same on every version of Python. The geographic layer and the parsing of whole resources run mostly in the network tests, whose coverage the continuous integration does not measure.

| Module | Statements | Lines run (%), Python 3.10 to 3.14 | With the network tests (%) |
|---|---:|---:|---:|
| `__init__.py` | 2 | 100 | – |
| `__version__.py` | 4 | 100 | 100 |
| `_banner.py` | 125 | 98 | 98 |
| `data/__init__.py` | 0 | – | – |
| `front.py` | 655 | 68 | 72 |
| `geo.py` | 935 | 23 | 80 |
| `geopd_builder.py` | 556 | 45 | 83 |
| `help.py` | 56 | 23 | 23 |
| `jsondb_parser.py` | 477 | 82 | 96 |
| `kwargs_options.py` | 31 | 84 | 84 |
| `tools.py` | 638 | 96 | 96 |
| `visu_bokeh.py` | 745 | 95 | 95 |
| `visu_folium.py` | 37 | 0 | 0 |
| `visu_matplotlib.py` | 310 | 88 | 88 |
| `visualizer.py` | 250 | 86 | 88 |

The last column was measured once on a local machine, not by the continuous integration, on tag `v1.1.0` (2026-12-09; Python 3.12.3, pandas 3.0.2, geopandas 1.1.3, numpy 2.4.4): the offline suite and the network tests together, 637 and 163 tests passing, run 85 % of the lines of `pyvoa/`.

## Data file

- `S5-tests.json`: the run, and for each job its runner, the versions of Python, pandas, geopandas and numpy, the line pytest ended it on, its duration and its coverage, module by module.
- `S5-coverage-network.json`: the local measure with the network tests, module by module, with its versions.

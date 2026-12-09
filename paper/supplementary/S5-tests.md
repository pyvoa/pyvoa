# Supplementary Material S5: the tests of the release

The continuous integration of pyvoa 1.1.0 (tag `v1.1.0`): run [48074837010](https://github.com/pyvoa/pyvoa/actions/runs/48074837010) of the workflow *CI*, on commit `7767d19815c0dff3fb27fea40856b29ae9b8de88` of branch `main`, started on 2026-12-08 at 13:52 UTC (workflow_dispatch); 18 of its 18 jobs succeeded. GitHub keeps the logs of a run for 90 days: this page keeps what they say.

## Summary

- **Offline suite**: 637 tests pass on each of 12 configurations, with a line coverage of 68 % where it is measured (Linux, every version of Python). Network access is refused to these tests: a test that needs it is marked `network` and left out of this suite.
- **Network tests** (`pytest -m network`): 163 tests pass in each of 2 jobs, with the newest and the lowest declared dependencies; they read the data resources and the geography from the Zenodo archive and check every resource against its source files (Supplementary Material S3).
- **Live sources**: the comparison with the source files, on the providers' current files instead of the archive.
- **Checks**: lint (ruff), consistency of the paper with the code, known vulnerabilities of the dependencies (pip-audit).

A *skipped* test is one that does not apply where it runs; an *expected failure* (xfailed) one that is known to fail and recorded as such; *deselected*, the tests of the other selection (offline or network).

In the offline suite of the release, run with `pytest -rsx` in a checkout of the tag:

- skipped: `tests/test_paper.py`, S4 not measured yet: make -C paper performance
- xfailed: `tests/test_paper.py::test_within_softwarex_word_limit`, over 4000 words until the final cut of the revision (A0.5)

## The jobs

| Job | Runner | System | Python | pandas | geopandas | numpy | Passed | Failed | Skipped | Xfailed | Deselected | Coverage | Minutes | Outcome |
|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| pytest (macos-latest, python 3.10) | macos-latest | macOS 26.7.2 | 3.10.11 | 2.3.3 | 1.1.4 | 2.2.6 | 637 | 0 | 1 | 1 | 163 | – | 2.1 | success |
| pytest (macos-latest, python 3.14) | macos-latest | macOS 26.7.2 | 3.14.10 | 3.1.2 | 1.2.1 | 2.5.5 | 637 | 0 | 1 | 1 | 163 | – | 1.0 | success |
| pytest (oldest allowed dependencies) | ubuntu-latest | Ubuntu 26.04.1 | 3.10.22 | 2.1.1 | 1.0.0 | 1.26.0 | 637 | 0 | 1 | 1 | 163 | – | 0.8 | success |
| pytest (python 3.10) | ubuntu-latest | Ubuntu 26.04.1 | 3.10.22 | 2.3.3 | 1.1.4 | 2.2.6 | 637 | 0 | 1 | 1 | 163 | 68 % | 1.3 | success |
| pytest (python 3.11) | ubuntu-latest | Ubuntu 26.04.1 | 3.11.18 | 3.1.2 | 1.2.1 | 2.4.6 | 637 | 0 | 1 | 1 | 163 | 68 % | 1.3 | success |
| pytest (python 3.12) | ubuntu-latest | Ubuntu 26.04.1 | 3.12.16 | 3.1.2 | 1.2.1 | 2.5.5 | 637 | 0 | 1 | 1 | 163 | 68 % | 1.1 | success |
| pytest (python 3.13) | ubuntu-latest | Ubuntu 26.04.1 | 3.13.18 | 3.1.2 | 1.2.1 | 2.5.5 | 637 | 0 | 1 | 1 | 163 | 68 % | 1.1 | success |
| pytest (python 3.14) | ubuntu-latest | Ubuntu 26.04.1 | 3.14.10 | 3.1.2 | 1.2.1 | 2.5.5 | 637 | 0 | 1 | 1 | 163 | 68 % | 1.4 | success |
| pytest (windows, conda conda-forge) | windows-latest | Microsoft Windows Server 2025 10.0.26100 | 3.13.18 | 3.1.2 | 1.2.1 | 2.5.5 | 637 | 0 | 1 | 1 | 163 | – | 5.2 | success |
| pytest (windows, conda defaults) | windows-latest | Microsoft Windows Server 2025 10.0.26100 | 3.13.18 | 3.1.0 | 1.2.0 | 2.5.4 | 637 | 0 | 1 | 1 | 163 | – | 4.9 | success |
| pytest (windows-latest, python 3.10) | windows-latest | Microsoft Windows Server 2025 10.0.26100 | 3.10.11 | 2.3.3 | 1.1.4 | 2.2.6 | 637 | 0 | 1 | 1 | 163 | – | 2.4 | success |
| pytest (windows-latest, python 3.14) | windows-latest | Microsoft Windows Server 2025 10.0.26100 | 3.14.10 | 3.1.2 | 1.2.1 | 2.5.5 | 637 | 0 | 1 | 1 | 163 | – | 2.0 | success |
| pytest -m network (newest dependencies) | ubuntu-latest | Ubuntu 26.04.1 | 3.12.16 | 3.1.2 | 1.2.1 | 2.5.5 | 163 | 0 | 0 | 0 | 639 | – | 15.3 | success |
| pytest -m network (oldest dependencies) | ubuntu-latest | Ubuntu 26.04.1 | 3.10.22 | 2.1.1 | 1.0.0 | 1.26.0 | 163 | 0 | 0 | 0 | 639 | – | 17.4 | success |
| pytest tests/test_sources.py, live sources | ubuntu-latest | Ubuntu 26.04.1 | 3.12.16 | 3.1.2 | 1.2.1 | 2.5.5 | 115 | 0 | 0 | 0 | 0 | – | 8.7 | success |
| paper/code consistency | ubuntu-latest | Ubuntu 26.04.1 | 3.12.16 | – | – | – | 25 | 0 | 2 | 1 | 0 | – | 0.1 | success |
| pip-audit (known vulnerabilities of the dependencies) | ubuntu-latest | Ubuntu 26.04.1 | 3.12.16 | – | – | – | – | – | – | – | – | – | 0.5 | success |
| ruff | ubuntu-latest | Ubuntu 26.04.1 | 3.12.16 | – | – | – | – | – | – | – | – | – | 0.2 | success |

The line pytest ended each job on:

- pytest (macos-latest, python 3.10): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 46.91s`
- pytest (macos-latest, python 3.14): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 26.09s`
- pytest (oldest allowed dependencies): `637 passed, 1 skipped, 163 deselected, 1 xfailed, 13 warnings in 21.73s`
- pytest (python 3.10): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 36.38s`
- pytest (python 3.11): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 35.64s`
- pytest (python 3.12): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 23.91s`
- pytest (python 3.13): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 24.01s`
- pytest (python 3.14): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 24.04s`
- pytest (windows, conda conda-forge): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 31.16s`
- pytest (windows, conda defaults): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 28.03s`
- pytest (windows-latest, python 3.10): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 23.85s`
- pytest (windows-latest, python 3.14): `637 passed, 1 skipped, 163 deselected, 1 xfailed in 29.19s`
- pytest -m network (newest dependencies): `163 passed, 639 deselected in 880.77s`
- pytest -m network (oldest dependencies): `163 passed, 639 deselected, 13 warnings in 1020.35s`
- pytest tests/test_sources.py, live sources: `115 passed in 487.71s`
- paper/code consistency: `25 passed, 2 skipped, 1 xfailed in 0.13s`

## The tests, module by module

As `pytest --collect-only` lists them in a checkout of the release: *offline*, the default selection; *network*, `pytest -m network`.

| Module | Offline | Network | What it tests |
|---|---:|---:|---|
| `tests/test_banner.py` | 36 | 0 | Unit tests for pyvoa._banner. |
| `tests/test_charts.py` | 52 | 0 | Draw every chart for real, offline, and write it to a file. |
| `tests/test_docstrings.py` | 64 | 0 | Consistency of the docstrings with the code they document. |
| `tests/test_front.py` | 64 | 0 | – |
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

Lines of `pyvoa/` the offline suite runs, in percent, from the `coverage.xml` each Linux job uploads (statements of the newest Python). Only the offline suite is measured: the code that builds the geography from its reference files and parses whole resources runs mostly in the network tests, whose coverage is not measured.

| Module | Statements | Python 3.10 | Python 3.11 | Python 3.12 | Python 3.13 | Python 3.14 |
|---|---:|---:|---:|---:|---:|---:|
| `__init__.py` | 2 | 100 | 100 | 100 | 100 | 100 |
| `__version__.py` | 4 | 100 | 100 | 100 | 100 | 100 |
| `_banner.py` | 125 | 98 | 98 | 98 | 98 | 98 |
| `data/__init__.py` | 0 | – | – | – | – | – |
| `front.py` | 655 | 68 | 68 | 68 | 68 | 68 |
| `geo.py` | 935 | 23 | 23 | 23 | 23 | 23 |
| `geopd_builder.py` | 556 | 45 | 45 | 45 | 45 | 45 |
| `help.py` | 56 | 23 | 23 | 23 | 23 | 23 |
| `jsondb_parser.py` | 477 | 82 | 82 | 82 | 82 | 82 |
| `kwargs_options.py` | 31 | 84 | 84 | 84 | 84 | 84 |
| `tools.py` | 638 | 96 | 96 | 96 | 96 | 96 |
| `visu_bokeh.py` | 745 | 95 | 95 | 95 | 95 | 95 |
| `visu_folium.py` | 37 | 0 | 0 | 0 | 0 | 0 |
| `visu_matplotlib.py` | 310 | 88 | 88 | 88 | 88 | 88 |
| `visualizer.py` | 250 | 86 | 86 | 86 | 86 | 86 |

## Reproducing it

```bash
GITHUB_TOKEN=<token> make -C paper tests RUN=<run id> CHECKOUT=<checkout of the tag>
```

`python paper/tests_report.py --md` writes this page again from `S5-tests.json`; the tests themselves run with `pytest` (offline) and `pytest -m network` in a checkout of the release.

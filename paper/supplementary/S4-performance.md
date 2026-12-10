# Supplementary Material S4: execution time and memory

## In short

For R1.2, R6.2, R6.8 and E.1: pyvoa 1.1.0, installed from pyvoa-1.1.0-py3-none-any.whl, on a laptop, for 5 resources of different sizes. A first `setwhom()` on an empty cache takes 2.0–13.3 s, of which 1.2–7.6 s download the files from the archive; parsing the stored files again 0.8–8.6 s; reading back the saved tables 0.30–0.43 s; a query, a chart or a map 0.13–1.39 s. Memory peaks at 991 MiB, while parsing.

## The machine

Intel(R) Core(TM) Ultra 7 165U, 14 logical cores, 30.8 GiB of memory, Linux-6.8.0-151-generic-x86_64-with-glibc2.39, on mains power; otherwise idle: in the median process, a task of the system waited for a core 0.2 % of the time. Python 3.12.3, pandas 3.0.2, geopandas 1.1.3, numpy 2.4.4, matplotlib 3.10.8, bokeh 3.9.0; measured on 2026-12-09.

## The method

Each step runs in a fresh process, one after the other, with its own empty or full cache, never the user's. `cold` is repeated 3 times, the other steps 5 times; the tables give medians. Times are in seconds, memory in MiB: the peak resident set size of the process, which counts the geospatial libraries too.

- `cold`: `setwhom(db, reload=True)` on an empty cache: the geography and the data downloaded from the Zenodo archive, parsed, the tables saved;
- `parse`: the same on a full cache: the stored files checked and parsed again;
- `pickles`: `setwhom(db, reload=False)`: the saved tables read back;
- `get`: `get(what='daily', option='smooth7')`;
- `plot`, `hist`, `map`: `plot(where=<five locations>, what='daily', option='smooth7')`, `hist()`, `map(typeofmap='dense')` (without background tiles), under matplotlib and bokeh.

## Summary

A first load is set apart in its downloads, which depend on the network, and the rest. *A call* is the range of the first `get`, `plot`, `hist` and `map`, under both libraries; *peak memory*, the highest over the steps.

| Resource | Rows | Locations | Indicators | Downloaded (MiB) | Downloads (s) | First load without downloads (s) | Parsing again (s) | Reading back (s) | A call (s) | Peak memory (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `europa` | 301,816 | 248 | 4 | 26.4 | 2.72 | 3.54 | 3.52 | 0.30 | 0.35–1.13 | 344 |
| `jhu-usa` | 64,008 | 56 | 2 | 29.5 | 2.77 | 6.36 | 6.40 | 0.32 | 0.14–0.34 | 778 |
| `measles-usa` | 35,000 | 56 | 1 | 1.3 | 1.25 | 0.79 | 0.78 | 0.32 | 0.13–0.32 | 254 |
| `owid` | 418,624 | 248 | 20 | 95.1 | 4.87 | 8.42 | 8.60 | 0.34 | 0.37–1.39 | 848 |
| `spf` | 123,420 | 102 | 24 | 141.6 | 7.58 | 4.27 | 4.30 | 0.43 | 0.25–0.66 | 991 |

## Against another tool

Of the tools the paper compares, covid19.analytics alone reads files a pyvoa resource reads: the JHU CSSE global series of `jhu`. Measured on 2026-12-10 on the same machine, otherwise idle (covid19.analytics 2.1.3.3, R 4.3.3; 5 runs each, medians, each in a fresh process). covid19.analytics returns the files as they are, with no cache on disk; pyvoa sums the provinces, matches 248 locations with their codes and geometries, fills the missing days into a long table of 283,464 rows and saves it.

| Step | Time (s) | Of which downloads (s) |
|---|---:|---:|
| covid19.analytics: the two files from GitHub, as they are | 0.27 | |
| pandas alone: the same two files, read from GitHub | 0.24 | |
| pyvoa: `setwhom('jhu')` on an empty cache, from the archive | 5.46 | 1.62 |
| pyvoa: the same, from GitHub (`setlive(True)`) | 4.88 | 1.12 |
| pyvoa: parsing the stored files again | 3.84 | |
| pyvoa: reading back the saved tables | 0.32 | |
| pyvoa: `get()` of the deaths of France | 0.30 | |

## Data files

- `S4-performance.json`: every run of every step (time, memory, downloads, a second call in the same process, the writing of the figure, CPU time), with its minimum and maximum, the period of each resource, and the state of the machine during each process (load, CPU pressure, power).
- `S4-comparison.json`: every run of the comparison with covid19.analytics, with the state of the machine.

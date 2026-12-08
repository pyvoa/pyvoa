# Supplementary Material S4: execution time and memory

pyvoa 1.1.0 (`v1.1.0-2-g566840d-dirty`), measured on 2026-12-08 on Intel(R) Core(TM) Ultra 7 165U, 14 logical cores, 30.8 GiB of memory, Linux-6.8.0-151-generic-x86_64-with-glibc2.39; Python 3.12.3, pandas 3.0.2, geopandas 1.1.3, numpy 2.4.4, shapely 2.1.2, pyogrio 0.12.1, pyproj 3.7.2, matplotlib 3.10.8, bokeh 3.9.0, requests 2.33.1. Load average over 1, 5 and 15 minutes: 0.62, 0.45, 0.30 at the start, 2.67, 1.93, 1.22 at the end.

Each step runs in a fresh process, one after the other, with its own home folder, so that the cache of pyvoa is the one the step needs: empty for `cold`, full for the others. `cold` is repeated 3 times, each on a new empty cache, the other steps 5 times; a cell gives the median and, in brackets, the minimum and the maximum. Times are in seconds, memory in MiB: the peak resident set size of the process (`ru_maxrss`), which counts the allocations of the geospatial libraries too.

- `cold`: `setwhom(db, reload=True)` on an empty cache: the geography and the data downloaded from the Zenodo archive, parsed, the tables saved;
- `parse`: the same on a full cache: the stored files checked and parsed again;
- `pickles`: `setwhom(db, reload=False)`: the saved tables read back;
- `get`: `get(what='daily', option='smooth7')`;
- `plot-<vis>`: `plot(where=<five locations>, what='daily', option='smooth7')`, under matplotlib or bokeh;
- `hist-<vis>`: `hist()`;
- `map-<vis>`: `map(typeofmap='dense')`, without background tiles.

For a call, *second call* is the same call again in the same process, and *writing* the time `savefig` takes: a PNG under matplotlib, which renders the figure, an HTML page under bokeh, which only serialises it.

## The resources

| Resource | Rows | Locations | Indicators | Period | Downloaded (MiB) | Table (MiB) |
|---|---:|---:|---:|---|---:|---:|
| `europa` | 301,816 | 248 | 4 | 2020-01-03 – 2023-05-03 | 26.4 | 53.5 |
| `jhu-usa` | 64,008 | 56 | 2 | 2020-01-22 – 2023-03-09 | 29.5 | 10.1 |
| `measles-usa` | 35,000 | 56 | 1 | 2025-01-16 – 2026-10-02 | 1.3 | 5.3 |
| `owid` | 418,624 | 248 | 20 | 2020-01-01 – 2024-08-14 | 95.1 | 125.3 |
| `spf` | 123,420 | 102 | 24 | 2020-03-18 – 2023-07-10 | 141.6 | 41.0 |

## Time and memory

| Resource | Step | Time (s) | Second call (s) | Writing (s) | Peak memory (MiB) | Import (s) | Peak after import (MiB) |
|---|---|---|---|---|---|---|---|
| `europa` | cold | 6.09 [5.90–6.13] (downloads 2.35 [2.28–2.43]: 26.4 [26.4–26.4] MiB at 11.2 [10.8–11.6] MiB/s) | – | – | 335 [334–335] | 0.87 [0.86–0.88] | 169 [169–169] |
| `europa` | parse | 3.60 [3.53–3.67] | – | – | 328 [327–329] | 0.86 [0.83–0.88] | 169 [169–169] |
| `europa` | pickles | 0.31 [0.31–0.32] | – | – | 232 [232–233] | 0.87 [0.83–0.89] | 169 [168–169] |
| `europa` | get | 0.66 [0.64–0.67] | 0.59 [0.59–0.60] | – | 279 [279–280] | 0.86 [0.84–0.93] | 169 [169–169] |
| `europa` | plot-matplotlib | 0.35 [0.33–0.36] | 0.28 [0.27–0.29] | 0.10 [0.10–0.11] | 255 [255–255] | 0.86 [0.84–0.89] | 169 [169–169] |
| `europa` | plot-bokeh | 0.43 [0.42–0.43] | 0.35 [0.35–0.36] | 0.11 [0.11–0.11] | 255 [255–255] | 0.86 [0.84–0.89] | 169 [168–169] |
| `europa` | hist-matplotlib | 1.09 [1.08–1.15] | 1.00 [0.99–1.00] | 0.07 [0.07–0.07] | 290 [290–290] | 0.86 [0.86–0.87] | 169 [169–169] |
| `europa` | hist-bokeh | 1.14 [1.12–1.15] | 1.05 [1.04–1.08] | 0.04 [0.04–0.04] | 292 [292–293] | 0.85 [0.84–0.86] | 169 [169–169] |
| `europa` | map-matplotlib | 1.11 [1.10–1.13] | 0.87 [0.85–0.87] | 0.37 [0.36–0.37] | 305 [304–305] | 0.89 [0.86–0.92] | 169 [169–169] |
| `europa` | map-bokeh | 0.81 [0.80–0.84] | 0.71 [0.69–0.73] | 0.03 [0.03–0.03] | 278 [278–279] | 0.86 [0.83–0.87] | 169 [169–169] |
| `jhu-usa` | cold | 8.88 [8.83–9.18] (downloads 2.29 [2.22–2.60]: 29.5 [29.5–29.5] MiB at 12.9 [11.4–13.3] MiB/s) | – | – | 777 [775–777] | 0.86 [0.83–0.88] | 169 [169–169] |
| `jhu-usa` | parse | 6.53 [6.40–6.64] | – | – | 775 [775–775] | 0.87 [0.83–0.88] | 169 [169–169] |
| `jhu-usa` | pickles | 0.35 [0.33–0.36] | – | – | 219 [219–220] | 0.87 [0.84–0.88] | 169 [169–169] |
| `jhu-usa` | get | 0.19 [0.18–0.19] | 0.15 [0.15–0.16] | – | 231 [230–231] | 0.93 [0.88–0.94] | 169 [169–169] |
| `jhu-usa` | plot-matplotlib | 0.15 [0.14–0.16] | 0.10 [0.09–0.10] | 0.11 [0.11–0.13] | 226 [225–227] | 0.88 [0.84–0.90] | 169 [168–169] |
| `jhu-usa` | plot-bokeh | 0.23 [0.22–0.24] | 0.17 [0.17–0.18] | 0.11 [0.11–0.11] | 227 [227–227] | 0.88 [0.84–0.93] | 169 [168–169] |
| `jhu-usa` | hist-matplotlib | 0.29 [0.28–0.29] | 0.24 [0.24–0.25] | 0.07 [0.07–0.07] | 231 [230–231] | 0.87 [0.84–0.88] | 169 [169–169] |
| `jhu-usa` | hist-bokeh | 0.35 [0.35–0.36] | 0.30 [0.29–0.31] | 0.04 [0.03–0.04] | 232 [231–232] | 0.87 [0.84–0.89] | 169 [169–169] |
| `jhu-usa` | map-matplotlib | 0.42 [0.41–0.42] | 0.23 [0.22–0.23] | 0.41 [0.40–0.43] | 265 [264–265] | 0.86 [0.84–0.91] | 169 [169–169] |
| `jhu-usa` | map-bokeh | 0.29 [0.29–0.30] | 0.26 [0.26–0.27] | 0.02 [0.02–0.02] | 231 [231–232] | 0.87 [0.85–0.87] | 169 [169–169] |
| `measles-usa` | cold | 1.84 [1.84–1.94] (downloads 1.03 [1.01–1.10]: 1.3 [1.3–1.3] MiB at 1.3 [1.2–1.3] MiB/s) | – | – | 232 [232–233] | 0.84 [0.83–0.86] | 169 [169–169] |
| `measles-usa` | parse | 0.80 [0.77–0.82] | – | – | 231 [231–233] | 0.87 [0.85–0.95] | 169 [169–169] |
| `measles-usa` | pickles | 0.32 [0.32–0.32] | – | – | 219 [219–219] | 0.86 [0.86–0.88] | 169 [169–169] |
| `measles-usa` | get | 0.16 [0.16–0.17] | 0.13 [0.13–0.14] | – | 225 [225–226] | 0.87 [0.84–0.91] | 169 [168–169] |
| `measles-usa` | plot-matplotlib | 0.13 [0.13–0.14] | 0.09 [0.08–0.09] | 0.11 [0.11–0.12] | 222 [222–223] | 0.86 [0.84–0.90] | 169 [169–169] |
| `measles-usa` | plot-bokeh | 0.22 [0.22–0.22] | 0.16 [0.16–0.17] | 0.08 [0.08–0.08] | 224 [224–224] | 0.86 [0.86–0.87] | 169 [169–169] |
| `measles-usa` | hist-matplotlib | 0.23 [0.23–0.24] | 0.18 [0.18–0.19] | 0.07 [0.07–0.07] | 226 [225–226] | 0.87 [0.84–0.87] | 169 [169–169] |
| `measles-usa` | hist-bokeh | 0.30 [0.29–0.31] | 0.24 [0.24–0.25] | 0.04 [0.03–0.04] | 227 [227–228] | 0.89 [0.86–0.92] | 169 [169–169] |
| `measles-usa` | map-matplotlib | 0.41 [0.40–0.41] | 0.23 [0.22–0.23] | 0.42 [0.41–0.45] | 262 [262–263] | 0.86 [0.84–0.94] | 169 [169–169] |
| `measles-usa` | map-bokeh | 0.28 [0.27–0.29] | 0.25 [0.25–0.26] | 0.03 [0.03–0.03] | 226 [226–227] | 0.88 [0.86–0.93] | 169 [168–169] |
| `owid` | cold | 12.08 [11.96–12.36] (downloads 3.24 [3.14–3.77]: 95.1 [95.1–95.1] MiB at 29.4 [25.2–30.3] MiB/s) | – | – | 838 [827–847] | 0.86 [0.85–0.89] | 169 [169–169] |
| `owid` | parse | 8.87 [8.83–8.97] | – | – | 791 [790–791] | 0.86 [0.84–0.92] | 169 [168–169] |
| `owid` | pickles | 0.35 [0.34–0.36] | – | – | 292 [292–293] | 0.87 [0.84–0.96] | 169 [168–169] |
| `owid` | get | 0.82 [0.80–0.85] | 0.73 [0.72–0.74] | – | 358 [357–358] | 0.90 [0.89–0.92] | 169 [168–169] |
| `owid` | plot-matplotlib | 0.39 [0.39–0.43] | 0.32 [0.31–0.32] | 0.10 [0.09–0.10] | 323 [323–323] | 0.87 [0.87–0.90] | 169 [169–169] |
| `owid` | plot-bokeh | 0.47 [0.46–0.48] | 0.39 [0.39–0.41] | 0.13 [0.13–0.16] | 323 [322–323] | 0.87 [0.83–0.90] | 169 [168–169] |
| `owid` | hist-matplotlib | 1.34 [1.31–1.37] | 1.29 [1.27–1.30] | 0.07 [0.07–0.07] | 370 [370–371] | 0.87 [0.84–0.88] | 169 [169–169] |
| `owid` | hist-bokeh | 1.40 [1.38–1.49] | 1.32 [1.28–1.36] | 0.04 [0.04–0.04] | 371 [370–371] | 0.86 [0.83–0.89] | 169 [169–169] |
| `owid` | map-matplotlib | 1.20 [1.20–1.24] | 0.96 [0.93–1.07] | 0.37 [0.36–0.37] | 389 [389–389] | 0.85 [0.84–0.88] | 169 [169–169] |
| `owid` | map-bokeh | 0.90 [0.90–0.93] | 0.79 [0.79–0.80] | 0.03 [0.03–0.03] | 358 [357–358] | 0.85 [0.84–0.88] | 169 [168–169] |
| `spf` | cold | 11.15 [9.85–11.18] (downloads 6.73 [5.52–6.91]: 141.6 [141.6–141.6] MiB at 21.0 [20.5–25.7] MiB/s) | – | – | 1007 [961–1014] | 0.83 [0.82–1.14] | 169 [169–169] |
| `spf` | parse | 4.38 [4.30–4.71] | – | – | 919 [908–920] | 0.85 [0.85–0.86] | 169 [169–169] |
| `spf` | pickles | 0.46 [0.43–0.47] | – | – | 249 [248–251] | 0.86 [0.85–0.88] | 169 [168–169] |
| `spf` | get | 0.43 [0.42–0.44] | 0.33 [0.31–0.44] | – | 269 [269–270] | 0.85 [0.83–0.88] | 169 [169–169] |
| `spf` | plot-matplotlib | 0.26 [0.26–0.27] | 0.14 [0.13–0.14] | 0.11 [0.11–0.12] | 259 [258–259] | 0.85 [0.84–0.89] | 169 [168–169] |
| `spf` | plot-bokeh | 0.34 [0.34–0.34] | 0.28 [0.27–0.29] | 0.11 [0.11–0.11] | 259 [258–259] | 0.91 [0.84–0.92] | 169 [168–169] |
| `spf` | hist-matplotlib | 0.62 [0.61–0.85] | 0.49 [0.48–0.61] | 0.07 [0.07–0.10] | 271 [271–272] | 0.87 [0.82–1.11] | 169 [169–169] |
| `spf` | hist-bokeh | 0.68 [0.67–0.92] | 0.62 [0.61–0.73] | 0.04 [0.04–0.05] | 272 [272–272] | 0.86 [0.86–1.22] | 169 [169–169] |
| `spf` | map-matplotlib | 0.76 [0.74–0.87] | 0.48 [0.47–0.50] | 0.34 [0.34–0.36] | 296 [294–297] | 0.86 [0.83–0.98] | 169 [168–169] |
| `spf` | map-bokeh | 0.58 [0.57–0.62] | 0.59 [0.58–0.63] | 0.02 [0.02–0.05] | 272 [271–272] | 0.85 [0.83–0.97] | 169 [169–169] |

The locations `plot()` draws, for each resource:

- `europa`: Spain, Ireland, Italy, Norway, Belgium.
- `jhu-usa`: California, Texas, Florida, New York, Illinois.
- `measles-usa`: South Carolina, Texas, Pennsylvania, Utah, Arizona.
- `owid`: Ecuador, France, Macao, Bolivia, Plurinational State of, Peru.
- `spf`: Paris, Val-de-Marne, Hauts-de-Seine, Rhône, Nord.

## Reproducing it

```bash
make -C paper performance
```

About twenty minutes and 0.9 GiB downloaded from Zenodo for the five resources; `python paper/performance.py --resources <db> ... --repetitions <n> --cold <n>` measures fewer. The user's own cache is neither read nor written.

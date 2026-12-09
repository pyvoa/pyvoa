# Supplementary Material S4: execution time and memory

pyvoa 1.1.0 (`v1.1.0`), measured on 2026-12-09 on Intel(R) Core(TM) Ultra 7 165U, 14 logical cores, 30.8 GiB of memory, Linux-6.8.0-151-generic-x86_64-with-glibc2.39; Python 3.12.3, pandas 3.0.2, geopandas 1.1.3, numpy 2.4.4, shapely 2.1.2, pyogrio 0.12.1, pyproj 3.7.2, matplotlib 3.10.8, bokeh 3.9.0, requests 2.33.1. Load average over 1, 5 and 15 minutes: 0.55, 0.19, 0.12 at the start, 1.21, 1.19, 0.81 at the end.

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
| `europa` | cold | 6.37 [6.31–6.66] (downloads 2.83 [2.81–3.10]: 26.4 [26.4–26.4] MiB at 9.3 [8.5–9.4] MiB/s) | – | – | 341 [341–346] | 0.82 [0.82–0.83] | 168 [168–169] |
| `europa` | parse | 3.52 [3.44–3.53] | – | – | 330 [328–331] | 0.83 [0.82–0.88] | 168 [168–169] |
| `europa` | pickles | 0.30 [0.30–0.30] | – | – | 233 [232–233] | 0.84 [0.82–0.89] | 169 [168–169] |
| `europa` | get | 0.65 [0.65–0.68] | 0.59 [0.57–0.59] | – | 279 [279–280] | 0.83 [0.83–0.86] | 169 [168–169] |
| `europa` | plot-matplotlib | 0.33 [0.32–0.33] | 0.27 [0.27–0.27] | 0.10 [0.10–0.10] | 256 [256–256] | 0.83 [0.81–0.90] | 169 [169–169] |
| `europa` | plot-bokeh | 0.42 [0.41–0.43] | 0.34 [0.33–0.35] | 0.11 [0.10–0.14] | 256 [256–256] | 0.84 [0.81–0.86] | 169 [169–169] |
| `europa` | hist-matplotlib | 1.05 [1.02–1.06] | 0.97 [0.96–0.98] | 0.07 [0.07–0.08] | 290 [290–291] | 0.82 [0.81–0.91] | 169 [168–169] |
| `europa` | hist-bokeh | 1.12 [1.11–1.13] | 1.03 [1.02–1.08] | 0.04 [0.04–0.04] | 293 [293–293] | 0.83 [0.82–0.83] | 169 [169–169] |
| `europa` | map-matplotlib | 1.01 [0.98–1.03] | 0.85 [0.84–0.89] | 0.36 [0.35–0.36] | 299 [298–299] | 0.83 [0.80–0.90] | 168 [168–169] |
| `europa` | map-bokeh | 0.79 [0.78–0.82] | 0.69 [0.68–0.70] | 0.03 [0.03–0.03] | 279 [278–279] | 0.84 [0.82–0.87] | 169 [168–169] |
| `jhu-usa` | cold | 9.73 [9.06–10.22] (downloads 3.47 [2.79–3.87]: 29.5 [29.5–29.5] MiB at 8.5 [7.6–10.6] MiB/s) | – | – | 778 [776–778] | 0.82 [0.81–0.84] | 169 [168–169] |
| `jhu-usa` | parse | 6.38 [6.36–6.43] | – | – | 776 [776–776] | 0.83 [0.81–0.84] | 169 [168–169] |
| `jhu-usa` | pickles | 0.32 [0.32–0.35] | – | – | 220 [220–220] | 0.83 [0.83–0.86] | 169 [169–169] |
| `jhu-usa` | get | 0.18 [0.17–0.18] | 0.15 [0.14–0.15] | – | 231 [230–232] | 0.83 [0.81–0.89] | 169 [168–169] |
| `jhu-usa` | plot-matplotlib | 0.14 [0.14–0.17] | 0.09 [0.09–0.10] | 0.11 [0.11–0.11] | 226 [226–227] | 0.84 [0.80–0.87] | 168 [168–169] |
| `jhu-usa` | plot-bokeh | 0.22 [0.22–0.23] | 0.17 [0.17–0.17] | 0.11 [0.10–0.11] | 228 [227–228] | 0.83 [0.81–0.85] | 169 [168–169] |
| `jhu-usa` | hist-matplotlib | 0.28 [0.28–0.30] | 0.23 [0.23–0.24] | 0.07 [0.07–0.07] | 231 [230–232] | 0.84 [0.82–0.85] | 169 [168–169] |
| `jhu-usa` | hist-bokeh | 0.35 [0.34–0.35] | 0.29 [0.29–0.29] | 0.04 [0.04–0.04] | 232 [232–232] | 0.83 [0.81–0.86] | 168 [168–168] |
| `jhu-usa` | map-matplotlib | 0.32 [0.32–0.33] | 0.22 [0.22–0.23] | 0.34 [0.34–0.34] | 255 [255–256] | 0.84 [0.81–0.87] | 169 [168–169] |
| `jhu-usa` | map-bokeh | 0.29 [0.28–0.30] | 0.26 [0.25–0.27] | 0.02 [0.02–0.02] | 231 [231–231] | 0.84 [0.82–0.85] | 169 [168–169] |
| `measles-usa` | cold | 1.84 [1.83–2.06] (downloads 1.06 [1.05–1.24]: 1.3 [1.3–1.3] MiB at 1.3 [1.1–1.3] MiB/s) | – | – | 233 [233–233] | 0.83 [0.82–0.85] | 169 [169–169] |
| `measles-usa` | parse | 0.78 [0.77–0.80] | – | – | 232 [232–233] | 0.84 [0.82–0.89] | 169 [168–169] |
| `measles-usa` | pickles | 0.32 [0.31–0.35] | – | – | 220 [219–220] | 0.85 [0.84–0.85] | 168 [168–169] |
| `measles-usa` | get | 0.16 [0.16–0.16] | 0.13 [0.12–0.13] | – | 226 [226–226] | 0.86 [0.84–0.87] | 169 [168–169] |
| `measles-usa` | plot-matplotlib | 0.13 [0.13–0.13] | 0.08 [0.08–0.09] | 0.11 [0.11–0.11] | 223 [222–223] | 0.84 [0.82–0.85] | 169 [168–169] |
| `measles-usa` | plot-bokeh | 0.22 [0.21–0.22] | 0.16 [0.16–0.17] | 0.08 [0.08–0.08] | 225 [224–225] | 0.84 [0.81–0.87] | 169 [168–169] |
| `measles-usa` | hist-matplotlib | 0.23 [0.23–0.24] | 0.18 [0.18–0.18] | 0.07 [0.07–0.07] | 226 [225–226] | 0.84 [0.81–0.86] | 169 [168–169] |
| `measles-usa` | hist-bokeh | 0.29 [0.29–0.29] | 0.24 [0.24–0.24] | 0.04 [0.04–0.04] | 228 [227–228] | 0.84 [0.82–0.84] | 169 [169–169] |
| `measles-usa` | map-matplotlib | 0.32 [0.32–0.32] | 0.22 [0.21–0.22] | 0.34 [0.33–0.37] | 253 [253–254] | 0.84 [0.82–0.86] | 169 [168–169] |
| `measles-usa` | map-bokeh | 0.28 [0.27–0.29] | 0.25 [0.25–0.26] | 0.03 [0.03–0.03] | 227 [226–227] | 0.86 [0.84–0.90] | 169 [168–169] |
| `owid` | cold | 12.52 [12.18–12.56] (downloads 4.04 [3.72–4.16]: 95.1 [95.1–95.1] MiB at 23.5 [22.9–25.5] MiB/s) | – | – | 842 [841–856] | 0.82 [0.81–0.83] | 169 [168–169] |
| `owid` | parse | 8.54 [8.48–8.59] | – | – | 790 [790–791] | 0.81 [0.80–0.83] | 169 [168–169] |
| `owid` | pickles | 0.33 [0.32–0.33] | – | – | 293 [292–293] | 0.82 [0.80–0.84] | 169 [168–169] |
| `owid` | get | 0.76 [0.74–0.77] | 0.70 [0.69–0.73] | – | 358 [357–358] | 0.82 [0.80–0.83] | 169 [168–169] |
| `owid` | plot-matplotlib | 0.37 [0.37–0.40] | 0.31 [0.30–0.31] | 0.09 [0.09–0.09] | 323 [323–323] | 0.83 [0.80–0.85] | 168 [168–169] |
| `owid` | plot-bokeh | 0.46 [0.45–0.51] | 0.38 [0.38–0.39] | 0.13 [0.13–0.13] | 323 [323–326] | 0.83 [0.80–0.86] | 169 [168–169] |
| `owid` | hist-matplotlib | 1.31 [1.29–1.35] | 1.24 [1.24–1.28] | 0.07 [0.07–0.07] | 371 [371–371] | 0.83 [0.80–0.87] | 169 [168–169] |
| `owid` | hist-bokeh | 1.38 [1.36–1.38] | 1.27 [1.26–1.28] | 0.04 [0.04–0.04] | 371 [371–371] | 0.84 [0.82–0.87] | 169 [168–169] |
| `owid` | map-matplotlib | 1.10 [1.06–1.14] | 0.92 [0.92–0.94] | 0.35 [0.35–0.36] | 383 [382–383] | 0.82 [0.82–0.83] | 168 [168–169] |
| `owid` | map-bokeh | 0.87 [0.87–0.90] | 0.78 [0.77–0.80] | 0.03 [0.03–0.03] | 358 [358–359] | 0.82 [0.80–0.85] | 169 [168–169] |
| `spf` | cold | 12.41 [11.19–12.58] (downloads 8.31 [6.94–8.33]: 141.6 [141.6–141.6] MiB at 17.0 [17.0–20.4] MiB/s) | – | – | 1009 [945–1010] | 0.81 [0.80–0.86] | 168 [168–169] |
| `spf` | parse | 4.20 [4.17–4.27] | – | – | 919 [918–919] | 0.83 [0.79–0.85] | 169 [168–169] |
| `spf` | pickles | 0.43 [0.41–0.46] | – | – | 249 [249–250] | 0.84 [0.81–0.88] | 169 [168–169] |
| `spf` | get | 0.42 [0.41–0.43] | 0.32 [0.31–0.32] | – | 270 [270–271] | 0.81 [0.80–0.84] | 169 [169–169] |
| `spf` | plot-matplotlib | 0.25 [0.24–0.25] | 0.13 [0.13–0.13] | 0.11 [0.10–0.14] | 259 [259–260] | 0.81 [0.79–0.81] | 169 [168–169] |
| `spf` | plot-bokeh | 0.33 [0.32–0.33] | 0.27 [0.26–0.31] | 0.11 [0.10–0.11] | 259 [258–260] | 0.81 [0.79–0.82] | 169 [169–169] |
| `spf` | hist-matplotlib | 0.59 [0.59–0.60] | 0.47 [0.47–0.48] | 0.07 [0.07–0.08] | 272 [271–272] | 0.81 [0.80–0.87] | 169 [168–169] |
| `spf` | hist-bokeh | 0.65 [0.63–0.66] | 0.53 [0.53–0.54] | 0.03 [0.03–0.04] | 273 [272–273] | 0.81 [0.79–0.82] | 168 [168–169] |
| `spf` | map-matplotlib | 0.58 [0.56–0.58] | 0.46 [0.46–0.47] | 0.39 [0.38–0.41] | 289 [288–289] | 0.80 [0.79–0.82] | 169 [169–169] |
| `spf` | map-bokeh | 0.55 [0.54–0.57] | 0.57 [0.57–0.60] | 0.02 [0.02–0.03] | 272 [272–272] | 0.85 [0.82–0.90] | 169 [168–169] |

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

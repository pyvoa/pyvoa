# Supplementary Material S4: execution time and memory

pyvoa 1.1.0, installed from pyvoa-1.1.0-py3-none-any.whl, measured on 2026-12-09 by `paper/performance.py` (`v1.1.0-5-gf760ef4`).

## The machine and its state

Intel(R) Core(TM) Ultra 7 165U, 14 logical cores, 30.8 GiB of memory, Linux-6.8.0-151-generic-x86_64-with-glibc2.39; on mains power, CPU frequency governor `powersave`, power profile `balanced`. Python 3.12.3, pandas 3.0.2, geopandas 1.1.3, numpy 2.4.4, shapely 2.1.2, pyogrio 0.12.1, pyproj 3.7.2, matplotlib 3.10.8, bokeh 3.9.0, requests 2.33.1.

Load average over 1, 5 and 15 minutes: 0.91, 0.43, 0.47 at the start, 2.19, 1.62, 1.20 at the end; over 1 minute, before each process: 0.91–3.30 (the processes measured count in it too).
Share of the time some task of the system waited for a core, during each process (`/proc/pressure/cpu`): median 0.2 %, at most 1.7 %.
CPU time of the process over elapsed time, during the step: 0.99–1.00 for the steps on a full cache, 0.42–0.76 for a first load, which waits for the network.

## The method

Each step runs in a fresh process, one after the other, with its own home folder, so that the cache of pyvoa is the one the step needs: empty for `cold`, full for the others. `cold` is repeated 3 times, each on a new empty cache, the other steps 5 times; a cell gives the median and, in brackets, the minimum and the maximum. Times are in seconds, memory in MiB: the peak resident set size of the process (`ru_maxrss`), which counts the allocations of the geospatial libraries too.

- `cold`: `setwhom(db, reload=True)` on an empty cache: the geography and the data downloaded from the Zenodo archive, parsed, the tables saved;
- `parse`: the same on a full cache: the stored files checked and parsed again;
- `pickles`: `setwhom(db, reload=False)`: the saved tables read back;
- `get`: `get(what='daily', option='smooth7')`;
- `plot-<vis>`: `plot(where=<five locations>, what='daily', option='smooth7')`, under matplotlib or bokeh;
- `hist-<vis>`: `hist()`;
- `map-<vis>`: `map(typeofmap='dense')`, without background tiles.

For a call, *second call* is the same call again in the same process, and *writing* the time `savefig` takes: a PNG under matplotlib, which renders the figure, an HTML page under bokeh, which only serialises it. *CPU / time* is the CPU time of the process over the elapsed time of the step: near 1 for a step that computed, below for one that waited.

## Summary

Medians. A first load on an empty cache is set apart in its downloads, which depend on the archive and the network, and the rest, which depends on the machine. *A call* is the range of the medians of the first `get`, `plot`, `hist` and `map`, under both libraries; *peak memory* the highest median over the steps.

| Resource | Rows | Downloaded (MiB) | Downloads (s) | Throughput (MiB/s) | First load without downloads (s) | Parsing again (s) | Reading back (s) | A call (s) | Peak memory (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `europa` | 301,816 | 26.4 | 2.72 | 9.7 | 3.54 | 3.52 | 0.30 | 0.35–1.13 | 344 |
| `jhu-usa` | 64,008 | 29.5 | 2.77 | 10.7 | 6.36 | 6.40 | 0.32 | 0.14–0.34 | 778 |
| `measles-usa` | 35,000 | 1.3 | 1.25 | 1.1 | 0.79 | 0.78 | 0.32 | 0.13–0.32 | 254 |
| `owid` | 418,624 | 95.1 | 4.87 | 19.5 | 8.42 | 8.60 | 0.34 | 0.37–1.39 | 848 |
| `spf` | 123,420 | 141.6 | 7.58 | 18.7 | 4.27 | 4.30 | 0.43 | 0.25–0.66 | 991 |

## The resources

| Resource | Rows | Locations | Indicators | Period | Downloaded (MiB) | Table (MiB) |
|---|---:|---:|---:|---|---:|---:|
| `europa` | 301,816 | 248 | 4 | 2020-01-03 – 2023-05-03 | 26.4 | 53.5 |
| `jhu-usa` | 64,008 | 56 | 2 | 2020-01-22 – 2023-03-09 | 29.5 | 10.1 |
| `measles-usa` | 35,000 | 56 | 1 | 2025-01-16 – 2026-10-02 | 1.3 | 5.3 |
| `owid` | 418,624 | 248 | 20 | 2020-01-01 – 2024-08-14 | 95.1 | 125.3 |
| `spf` | 123,420 | 102 | 24 | 2020-03-18 – 2023-07-10 | 141.6 | 41.0 |

## Time and memory, step by step

In every process, `import pyvoa.front` takes 0.79–1.07 s and leaves a peak of 168–169 MiB, before the step.

| Resource | Step | Time (s) | Downloads (s) | CPU / time | Second call (s) | Writing (s) | Peak memory (MiB) |
|---|---|---|---|---|---|---|---|
| `europa` | cold | 6.25 [6.07–6.35] | 2.72 [2.57–2.81] | 0.62 [0.61–0.64] | – | – | 344 [337–345] |
| `europa` | parse | 3.52 [3.50–3.55] | – | 1.00 [1.00–1.00] | – | – | 330 [329–330] |
| `europa` | pickles | 0.30 [0.29–0.31] | – | 1.00 [1.00–1.00] | – | – | 233 [233–234] |
| `europa` | get | 0.66 [0.65–0.68] | – | 1.00 [1.00–1.00] | 0.59 [0.58–0.60] | – | 280 [280–280] |
| `europa` | plot-matplotlib | 0.35 [0.34–0.37] | – | 1.00 [1.00–1.00] | 0.27 [0.27–0.30] | 0.10 [0.10–0.11] | 256 [256–256] |
| `europa` | plot-bokeh | 0.42 [0.41–0.43] | – | 1.00 [0.99–1.00] | 0.34 [0.34–0.37] | 0.11 [0.10–0.13] | 256 [256–256] |
| `europa` | hist-matplotlib | 1.06 [1.06–1.07] | – | 1.00 [1.00–1.00] | 0.97 [0.97–0.99] | 0.07 [0.07–0.07] | 291 [290–291] |
| `europa` | hist-bokeh | 1.13 [1.10–1.17] | – | 1.00 [1.00–1.00] | 1.04 [1.02–1.04] | 0.04 [0.04–0.04] | 293 [293–294] |
| `europa` | map-matplotlib | 1.02 [0.99–1.03] | – | 1.00 [1.00–1.00] | 0.86 [0.84–0.87] | 0.36 [0.35–0.36] | 299 [299–299] |
| `europa` | map-bokeh | 0.79 [0.78–0.82] | – | 1.00 [1.00–1.00] | 0.69 [0.69–0.70] | 0.03 [0.03–0.03] | 279 [278–279] |
| `jhu-usa` | cold | 9.07 [8.91–10.06] | 2.77 [2.53–3.70] | 0.73 [0.67–0.76] | – | – | 778 [778–779] |
| `jhu-usa` | parse | 6.40 [6.30–6.44] | – | 1.00 [1.00–1.00] | – | – | 776 [776–777] |
| `jhu-usa` | pickles | 0.32 [0.31–0.35] | – | 1.00 [1.00–1.00] | – | – | 220 [219–220] |
| `jhu-usa` | get | 0.18 [0.18–0.18] | – | 1.00 [1.00–1.00] | 0.15 [0.14–0.15] | – | 232 [231–232] |
| `jhu-usa` | plot-matplotlib | 0.14 [0.14–0.15] | – | 1.00 [1.00–1.00] | 0.10 [0.09–0.10] | 0.11 [0.11–0.12] | 226 [226–227] |
| `jhu-usa` | plot-bokeh | 0.23 [0.22–0.23] | – | 1.00 [1.00–1.00] | 0.17 [0.17–0.18] | 0.11 [0.10–0.11] | 228 [228–228] |
| `jhu-usa` | hist-matplotlib | 0.28 [0.27–0.28] | – | 1.00 [1.00–1.00] | 0.23 [0.23–0.24] | 0.07 [0.06–0.07] | 232 [231–232] |
| `jhu-usa` | hist-bokeh | 0.34 [0.34–0.37] | – | 1.00 [1.00–1.00] | 0.29 [0.29–0.30] | 0.04 [0.04–0.04] | 232 [232–233] |
| `jhu-usa` | map-matplotlib | 0.33 [0.32–0.33] | – | 1.00 [1.00–1.00] | 0.23 [0.22–0.23] | 0.34 [0.34–0.35] | 256 [255–256] |
| `jhu-usa` | map-bokeh | 0.29 [0.29–0.29] | – | 1.00 [1.00–1.00] | 0.26 [0.26–0.26] | 0.02 [0.02–0.02] | 232 [232–232] |
| `measles-usa` | cold | 2.04 [1.90–2.15] | 1.25 [1.11–1.36] | 0.45 [0.42–0.47] | – | – | 233 [233–234] |
| `measles-usa` | parse | 0.78 [0.77–0.79] | – | 1.00 [1.00–1.00] | – | – | 232 [232–233] |
| `measles-usa` | pickles | 0.32 [0.31–0.32] | – | 1.00 [0.99–1.00] | – | – | 220 [220–220] |
| `measles-usa` | get | 0.16 [0.16–0.16] | – | 1.00 [1.00–1.00] | 0.13 [0.12–0.13] | – | 226 [226–227] |
| `measles-usa` | plot-matplotlib | 0.13 [0.13–0.14] | – | 1.00 [1.00–1.00] | 0.09 [0.08–0.09] | 0.11 [0.11–0.11] | 223 [223–223] |
| `measles-usa` | plot-bokeh | 0.22 [0.22–0.22] | – | 1.00 [1.00–1.00] | 0.16 [0.16–0.17] | 0.08 [0.08–0.09] | 225 [225–225] |
| `measles-usa` | hist-matplotlib | 0.23 [0.23–0.23] | – | 1.00 [1.00–1.00] | 0.19 [0.18–0.19] | 0.07 [0.07–0.09] | 226 [226–226] |
| `measles-usa` | hist-bokeh | 0.30 [0.29–0.31] | – | 1.00 [1.00–1.00] | 0.24 [0.24–0.25] | 0.04 [0.03–0.04] | 227 [227–228] |
| `measles-usa` | map-matplotlib | 0.32 [0.32–0.32] | – | 1.00 [1.00–1.00] | 0.22 [0.21–0.22] | 0.34 [0.34–0.34] | 254 [253–254] |
| `measles-usa` | map-bokeh | 0.27 [0.27–0.28] | – | 1.00 [1.00–1.00] | 0.25 [0.24–0.25] | 0.03 [0.02–0.03] | 227 [227–227] |
| `owid` | cold | 13.29 [12.32–13.32] | 4.87 [3.84–5.00] | 0.69 [0.66–0.74] | – | – | 848 [847–850] |
| `owid` | parse | 8.60 [8.53–8.63] | – | 1.00 [0.99–1.00] | – | – | 791 [791–791] |
| `owid` | pickles | 0.34 [0.33–0.35] | – | 1.00 [1.00–1.00] | – | – | 293 [293–293] |
| `owid` | get | 0.76 [0.73–0.77] | – | 1.00 [1.00–1.00] | 0.71 [0.69–0.73] | – | 358 [357–358] |
| `owid` | plot-matplotlib | 0.37 [0.37–0.38] | – | 1.00 [1.00–1.00] | 0.31 [0.30–0.32] | 0.09 [0.09–0.11] | 324 [324–324] |
| `owid` | plot-bokeh | 0.46 [0.45–0.48] | – | 1.00 [1.00–1.00] | 0.38 [0.38–0.39] | 0.13 [0.13–0.14] | 324 [324–324] |
| `owid` | hist-matplotlib | 1.31 [1.30–1.32] | – | 1.00 [1.00–1.00] | 1.25 [1.24–1.25] | 0.07 [0.07–0.07] | 371 [371–372] |
| `owid` | hist-bokeh | 1.39 [1.38–1.41] | – | 1.00 [1.00–1.00] | 1.28 [1.27–1.28] | 0.04 [0.04–0.04] | 371 [371–372] |
| `owid` | map-matplotlib | 1.09 [1.07–1.13] | – | 1.00 [1.00–1.00] | 0.92 [0.92–0.97] | 0.36 [0.35–0.38] | 383 [383–384] |
| `owid` | map-bokeh | 0.89 [0.88–0.91] | – | 1.00 [1.00–1.00] | 0.79 [0.78–0.80] | 0.03 [0.03–0.03] | 359 [358–359] |
| `spf` | cold | 11.87 [11.52–12.57] | 7.58 [7.30–8.30] | 0.46 [0.42–0.48] | – | – | 991 [977–997] |
| `spf` | parse | 4.30 [4.27–4.32] | – | 0.99 [0.99–1.00] | – | – | 919 [919–920] |
| `spf` | pickles | 0.43 [0.42–0.44] | – | 1.00 [1.00–1.00] | – | – | 250 [249–250] |
| `spf` | get | 0.42 [0.41–0.43] | – | 1.00 [1.00–1.00] | 0.32 [0.32–0.32] | – | 271 [270–271] |
| `spf` | plot-matplotlib | 0.25 [0.25–0.25] | – | 1.00 [1.00–1.00] | 0.13 [0.13–0.14] | 0.11 [0.11–0.11] | 259 [259–260] |
| `spf` | plot-bokeh | 0.34 [0.33–0.34] | – | 1.00 [1.00–1.00] | 0.27 [0.27–0.28] | 0.11 [0.10–0.11] | 260 [260–260] |
| `spf` | hist-matplotlib | 0.60 [0.59–0.60] | – | 1.00 [1.00–1.00] | 0.48 [0.47–0.48] | 0.07 [0.07–0.07] | 272 [272–273] |
| `spf` | hist-bokeh | 0.66 [0.65–0.67] | – | 1.00 [1.00–1.00] | 0.54 [0.53–0.55] | 0.04 [0.03–0.04] | 273 [273–274] |
| `spf` | map-matplotlib | 0.59 [0.58–0.59] | – | 1.00 [1.00–1.00] | 0.47 [0.46–0.47] | 0.39 [0.39–0.43] | 289 [289–289] |
| `spf` | map-bokeh | 0.56 [0.55–0.57] | – | 1.00 [1.00–1.00] | 0.58 [0.57–0.60] | 0.02 [0.02–0.05] | 273 [272–273] |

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

About fifteen minutes and 0.9 GiB downloaded from Zenodo for the five resources; `python paper/performance.py --resources <db> ... --repetitions <n> --cold <n>` measures fewer, `--md` writes this page again from its JSON. The user's own cache is neither read nor written.

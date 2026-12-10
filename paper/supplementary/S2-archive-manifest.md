# Supplementary Material S2: the archived files pyvoa reads

## In short

For R2.5 and R4.2: the 78 files a release of pyvoa reads, 49 data files, one per dataset of the descriptors, and 29 reference files of the geographic layer. All are read from Zenodo records, except the 9 files of `ebolardc`, read from its provider. Each archived file is named by its record and its MD5 checksum, which pyvoa ships and checks on every file it reads from the archive, to detect a corrupted or substituted copy. A record is a snapshot of the provider's file on the day it was published; a mirror refreshed for a release gets a new record, the earlier one staying available.

## By resource

| Resource | Files | Zenodo record | Published |
|---|---:|---|---|
| `covid19india` | 1 | [18788975](https://doi.org/10.5281/zenodo.18788975) | 2026-02-26 |
| `covidtracking` | 1 | [18788895](https://doi.org/10.5281/zenodo.18788895) | 2026-02-26 |
| `dgs` | 1 | [11222023](https://doi.org/10.5281/zenodo.11222023) | 2024-05-20 |
| `dpc` | 1 | [23698613](https://doi.org/10.5281/zenodo.23698613) | 2026-10-27 |
| `ebolardc` | 9 | none: read from its provider |  |
| `escovid19data` | 1 | [11222021](https://doi.org/10.5281/zenodo.11222021) | 2024-05-23 |
| `europa` | 1 | [11222020](https://doi.org/10.5281/zenodo.11222020) | 2024-05-20 |
| `govcy` | 1 | [23838249](https://doi.org/10.5281/zenodo.23838249) | 2026-10-31 |
| `imed` | 2 | [11222016](https://doi.org/10.5281/zenodo.11222016) | 2024-05-20 |
| `jhu` | 3 | [10082179](https://doi.org/10.5281/zenodo.10082179) | 2023-11-08 |
| `jhu-usa` | 2 | [11267174](https://doi.org/10.5281/zenodo.11267174) | 2024-05-23 |
| `jpnmhlw` | 2 | [11222015](https://doi.org/10.5281/zenodo.11222015) | 2024-05-20 |
| `measles-usa` | 1 | [23165146](https://doi.org/10.5281/zenodo.23165146) | 2026-10-05 |
| `minciencia` | 1 | [18773580](https://doi.org/10.5281/zenodo.18773580) | 2026-02-25 |
| `moh` | 4 | [23698918](https://doi.org/10.5281/zenodo.23698918) | 2026-10-27 |
| `mpoxgh` | 1 | [23698612](https://doi.org/10.5281/zenodo.23698612) | 2026-10-27 |
| `owid` | 1 | [18789975](https://doi.org/10.5281/zenodo.18789975) | 2026-02-26 |
| `phe` | 5 | [18772757](https://doi.org/10.5281/zenodo.18772757) | 2026-02-25 |
| `rki` | 2 | [18682655](https://doi.org/10.5281/zenodo.18682655) | 2026-02-18 |
| `sciensano` | 2 | [18790064](https://doi.org/10.5281/zenodo.18790064) | 2026-02-26 |
| `spf` | 5 | [18790282](https://doi.org/10.5281/zenodo.18790282) | 2026-02-26 |
| `spfnational` | 1 | [18790282](https://doi.org/10.5281/zenodo.18790282) | 2026-02-26 |
| `sumeau` | 1 | [23822170](https://doi.org/10.5281/zenodo.23822170) | 2026-10-30 |
| geographic layer | 28 | [23601685](https://doi.org/10.5281/zenodo.23601685) | 2026-10-23 |
| geographic layer | 1 | [23047588](https://doi.org/10.5281/zenodo.23047588) | 2026-09-30 |

## Data file

- `S2-archive-manifest.csv`: one row per file: its kind and resource, its original address, its record, DOI and publication date, its name in the record, its size and its MD5 checksum, as Zenodo gives them; `pyvoa/archive.json` holds the same checksums.

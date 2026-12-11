# Supplementary Material S2: the data resources and the archived files pyvoa reads

## In short

For R2.2 and R4.10, the catalogue of the 23 data resources of the release; for R2.5 and R4.2, the 78 files a release of pyvoa reads, 49 data files, one per dataset of the descriptors, and 29 reference files of the geographic layer. All are read from Zenodo records, except the 9 files of `ebolardc`, read from its provider. Each archived file is named by its record and its MD5 checksum, which pyvoa ships and checks on every file it reads from the archive, to detect a corrupted or substituted copy. A record is a snapshot of the provider's file on the day it was published; a mirror refreshed for a release gets a new record, the earlier one staying available.

## The data resources

For R2.2 and R4.10: the 23 data resources of the release, as `pf.listwhom(detailed=True)` returns them from the JSON descriptors, without a network connection, with the period each archived copy covers, as the README of the release gives it, and the temporal resolution of the records, measured on the source files. `pf.listwhich()` gives the indicators of the resource selected, `pf.getwhichinfo()` the definition of each.

| Resource | Disease | Provider | Coverage | Licence | Availability | Period | Records |
|---|---|---|---|---|---|---|---|
| `covid19india` | COVID-19 | covid19india.org | IND, region | CC BY 4.0 | archive and live | 2020-01-30 – 2021-06-01 | daily |
| `covidtracking` | COVID-19 | The COVID Tracking Project | USA, subregion | CC BY 4.0 | archive and live | 2020-01-14 – 2021-03-07 | daily |
| `dgs` | COVID-19 | Direção-Geral da Saúde, via DSSG Portugal | PRT, region | GPL-3.0 (DSSG compilation; DGS data without a published licence) | archive and live | 2020-11-11 – 2022-03-03 | weekly |
| `dpc` | COVID-19 | Dipartimento della Protezione Civile | ITA, region | CC BY 4.0 | archive and live | 2020-02-24 – 2025-01-08 | daily |
| `ebolardc` | Ebola disease (Bundibugyo virus) | Institut National de Santé Publique, via INRB/UMIE | COD, subregion | INSP terms: attribution and permission required before republication | live only | from 2026-05-14 (live) | daily |
| `escovid19data` | COVID-19 | escovid19data | ESP, subregion | CC BY 4.0 | archive and live | 2020-02-09 – 2023-07-02 | daily |
| `europa` | COVID-19 | European Commission, Joint Research Centre | WLD, country | CC BY 4.0 | archive and live | 2020-01-03 – 2023-05-03 | daily |
| `govcy` | COVID-19 | Government of Cyprus | CYP, country | CC BY 4.0 | archive and live | 2020-03-09 – 2022-04-14 | daily |
| `imed` | COVID-19 | iMEdD Lab | GRC, subregion | CC BY-NC 4.0 | archive and live | 2020-02-26 – 2022-12-20 | daily |
| `jhu` | COVID-19 | Johns Hopkins University CSSE | WLD, country | CC BY 4.0 | archive and live | 2020-01-22 – 2023-03-09 | daily |
| `jhu-usa` | COVID-19 | Johns Hopkins University CSSE | USA, subregion | CC BY 4.0 | archive and live | 2020-01-22 – 2023-03-09 | daily |
| `jpnmhlw` | COVID-19 | Ministry of Health, Labour and Welfare | JPN, subregion | CC BY 4.0 (via Public Data License 1.0) | archive and live | 2020-05-09 – 2023-05-09 | daily |
| `measles-usa` | measles | Johns Hopkins University Measles Tracking Team | USA, subregion | CC BY 4.0 | archive and live | 2025-01-16 – 2026-10-02 | irregular, about weekly |
| `minciencia` | COVID-19 | Ministerio de Ciencia, Tecnología, Conocimiento e Innovación | CHL, subregion | CC0 1.0 | archive only | 2020-03-30 – 2021-01-08 | irregular, twice a week |
| `moh` | COVID-19 | Ministry of Health | MYS, subregion | Open Data 1.0 Government of Malaysia | archive only | 2020-01-25 – 2025-05-31 | daily |
| `mpoxgh` | mpox | Global.health, via Our World in Data | WLD, country | CC BY 4.0 | archive and live | 2022-05-01 – 2026-04-30 | weekly |
| `owid` | COVID-19 | Our World in Data | WLD, country | CC BY 4.0 | archive and live | 2020-01-01 – 2024-08-14 | daily; cases, deaths and excess mortality weekly (cases and deaths given daily, changing on Sundays only) |
| `phe` | COVID-19 | Public Health England / UKHSA | GBR, subregion | OGL v3.0 | archive only | 2020-01-30 – 2023-11-22 | daily |
| `rki` | COVID-19 | Robert Koch Institute, via covid-19-germany-gae (J.-P. Gehrcke) | DEU, subregion | dl-de/by-2-0 | archive and live | 2020-03-02 – 2023-01-26 | daily |
| `sciensano` | COVID-19 | Sciensano | BEL, region | CC0 1.0 | archive and live | 2020-03-01 – 2025-04-30 | daily |
| `spf` | COVID-19 | Santé publique France | FRA, subregion | Licence Ouverte / Etalab 2.0 | archive and live | 2020-03-18 – 2023-07-10 | daily; tests weekly, reproduction number irregular, about weekly |
| `spfnational` | COVID-19 | Santé publique France | FRA, country | Licence Ouverte / Etalab 2.0 | archive and live | 2020-03-18 – 2023-06-30 | daily |
| `sumeau` | COVID-19 (SARS-CoV-2 in wastewater) | Santé publique France (SUM'Eau) | FRA, country | Licence Ouverte / Etalab 2.0 | archive and live | 2022-08-01 – 2026-10-12 | weekly |

*Coverage*: the ISO 3166-1 alpha-3 code of the territory (WLD: the world) and the finest geographic level of the data. *Availability*: archive only, the provider withdrew all or part of the files; live only, the publisher asks to be consulted before any republication. *Period*: the dates the archived copy covers; in live mode, a resource whose provider still publishes goes further. *Records*: the step between two records of the source files.

DGS: Direção-Geral da Saúde; DSSG: Data Science for Social Good; INRB/UMIE: modelling unit of the Institut National de Recherche Biomédicale; INSP: Institut National de Santé Publique; UKHSA: UK Health Security Agency; SUM'Eau: French wastewater surveillance network.

## The archived files, by resource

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

## Data files

- `S2-catalogue.csv`: the catalogue above, one row per data resource.
- `S2-archive-manifest.csv`: one row per file: its kind and resource, its original address, its record, DOI and publication date, its name in the record, its size and its MD5 checksum, as Zenodo gives them; `pyvoa/archive.json` holds the same checksums.

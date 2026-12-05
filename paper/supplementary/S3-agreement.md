# Supplementary Material S3: agreement of the data with their sources

Every data resource of pyvoa 1.0.0, as parsed, compared with an independent reading of the same files: the archived files, from the Zenodo records of Supplementary Material S2 (`ebolardc`, which has none, from its provider). Run on 2026-12-05 with pandas 3.0.2 and Python 3.12.3, at a relative tolerance of 1e-06. Written by `paper/agreement.py` from `S3-agreement.json`, the report of the network test `tests/test_sources.py`; `S3-agreement.csv` holds the same table.

## What is compared

The second reading, `read_raw()` in the test, opens the files a resource reads with plain pandas and applies the rules of its JSON descriptor itself (rows dropped or selected, records given twice, replacements, wide files made long, composite location names split, territories merged into their country, increments cumulated); it shares no code with the parser. For each resource:

- **Date totals**: for each indicator and each date both give, the sum over all locations of pyvoa's table against the same sum over the raw files. Summing over the locations keeps the check apart from the geographic matching; a location that stops resolving shows as a gap.
- **Last values**: for each pair of a location and an indicator, the last value `get()` returns against the last value of the parsed table.
- **Largest gap**: the largest relative difference found, |a − b| / max(|a|, |b|); a comparison fails beyond the relative tolerance (with an absolute one of 1e-9, for values near zero).
- **Rows**: the rows of the source files, as the selections of the descriptor leave them.
- **Set aside**: rows of locations pyvoa leaves out on purpose, listed below; the raw reading drops them before comparing.
- **Without a place**: rows that give no location, such as cases of no known province; pyvoa leaves them out with a warning giving their share, and the raw reading alike.
- **Gathered**: records a source gives twice for one place and one date, which the descriptor's `keeplast` gathers into one, keeping the last value given, as the raw reading does.

## Results

23 resources, 123 indicators: 112,920 date totals and 11,695 last values compared, the largest relative gap 2.2e-16, floating-point rounding.

| Resource | Indicators | Period | Date totals | Largest gap | Last values | Largest gap | Rows | Set aside | Without a place | Gathered |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `covid19india` | 4 | 2020-01-30 – 2021-06-01 | 1,810 | 0 | 136 | 0 | 16,060 | 529 | 0 | 0 |
| `covidtracking` | 10 | 2020-01-14 – 2021-03-07 | 3,703 | 0 | 398 | 0 | 20,780 | 0 | 0 | 0 |
| `dgs` | 1 | 2020-11-11 – 2022-03-03 | 68 | 0 | 20 | 0 | 20,944 | 0 | 0 | 0 |
| `dpc` | 2 | 2020-02-24 – 2025-01-08 | 3,562 | 0 | 40 | 0 | 37,401 | 0 | 0 | 0 |
| `ebolardc` | 9 | 2026-05-14 – 2026-12-02 | 417 | 0 | 281 | 0 | 18,106 | 0 | 85 | 0 |
| `escovid19data` | 7 | 2020-02-09 – 2023-07-02 | 7,130 | 0 | 250 | 0 | 52,754 | 0 | 0 | 0 |
| `europa` | 4 | 2020-01-03 – 2023-05-03 | 4,826 | 0 | 457 | 0 | 281,346 | 0 | 0 | 6,409 |
| `govcy` | 4 | 2020-03-09 – 2022-04-14 | 3,038 | 0 | 4 | 0 | 767 | 0 | 0 | 0 |
| `imed` | 2 | 2020-02-26 – 2022-12-20 | 1,981 | 0 | 87 | 0 | 108,080 | 5,068 | 0 | 0 |
| `jhu` | 3 | 2020-01-22 – 2023-03-09 | 3,429 | 0 | 585 | 0 | 970,407 | 17,145 | 0 | 0 |
| `jhu-usa` | 2 | 2020-01-22 – 2023-03-09 | 2,286 | 0 | 112 | 0 | 7,639,812 | 4,572 | 0 | 0 |
| `jpnmhlw` | 2 | 2020-05-09 – 2023-05-09 | 2,192 | 0 | 94 | 0 | 103,024 | 0 | 0 | 0 |
| `measles-usa` | 1 | 2025-01-16 – 2026-10-02 | 449 | 0 | 49 | 0 | 1,691 | 0 | 0 | 0 |
| `minciencia` | 1 | 2020-03-30 – 2021-01-08 | 84 | 0 | 346 | 0 | 30,424 | 0 | 1,360 | 346 |
| `moh` | 4 | 2020-01-25 – 2025-05-31 | 6,141 | 0 | 60 | 0 | 97,605 | 0 | 0 | 0 |
| `mpoxgh` | 2 | 2022-05-01 – 2026-04-30 | 2,922 | 0 | 282 | 0 | 155,453 | 0 | 0 | 0 |
| `owid` | 20 | 2020-01-01 – 2024-08-14 | 26,402 | 2.2e-16 | 3,445 | 0 | 380,511 | 0 | 0 | 1,408 |
| `phe` | 5 | 2020-01-30 – 2023-11-22 | 5,898 | 0 | 1,747 | 0 | 1,988,030 | 0 | 0 | 0 |
| `rki` | 2 | 2020-03-02 – 2023-01-26 | 2,122 | 0 | 802 | 0 | 850,922 | 0 | 0 | 0 |
| `sciensano` | 5 | 2020-03-01 – 2025-04-30 | 6,567 | 0 | 55 | 0 | 760,508 | 0 | 62,271 | 0 |
| `spf` | 24 | 2020-03-18 – 2023-07-10 | 20,084 | 0 | 2,436 | 0 | 386,113 | 0 | 0 | 0 |
| `spfnational` | 7 | 2020-03-18 – 2023-06-30 | 7,450 | 0 | 7 | 0 | 1,255 | 0 | 0 | 0 |
| `sumeau` | 2 | 2022-08-01 – 2026-10-12 | 359 | 0 | 2 | 0 | 220 | 0 | 0 | 0 |
| **23 resources** | 123 | | 112,920 | 2.2e-16 | 11,695 | 0 | 13,922,213 | 27,314 | 63,716 | 8,163 |

## Locations set aside

- `covid19india`: 529 rows, "India", "State Unassigned".
- `imed`: 5,068 rows, "ΑΥΤΟΒΟΥΛΩΣ", "ΕΛΛΑΔΑ", "ΚΡΟΥΑΖΙΕΡΟΠΛΟΙΟ", "ΠΥΛΕΣ ΕΙΣΟΔΟΥ".
- `jhu`: 17,145 rows, "Antarctica", "Diamond Princess", "MS Zaandam", "Summer Olympics 2020", "Winter Olympics 2022".
- `jhu-usa`: 4,572 rows, "Diamond Princess", "Grand Princess".

National totals listed among the regions (`covid19india`, `imed`), cases of no known state (`covid19india`), Mount Athos, a cruise ship and the points of entry (`imed`), cruise ships, Antarctica and the Olympic games (`jhu`, `jhu-usa`): none is a unit of the geography.

## Rows without a place, records gathered

- `ebolardc`: 85 rows without a place.
- `europa`: 6,409 records given twice, gathered.
- `minciencia`: 1,360 rows without a place; 346 records given twice, gathered.
- `owid`: 1,408 records given twice, gathered.
- `sciensano`: 62,271 rows without a place.

## Indicators compared

- `covid19india`: `tot_deaths`, `tot_cases`, `tot_recovered`, `tot_test`.
- `covidtracking`: `tot_deaths`, `tot_hosp`, `cur_hosp`, `tot_icu`, `cur_icu`, `tot_neg_test`, `tot_pos_test`, `tot_onVentilator`, `cur_onVentilator`, `tot_test`.
- `dgs`: `tot_cases`.
- `dpc`: `tot_cases`, `tot_deaths`.
- `ebolardc`: `tot_confirmed`, `tot_deaths`, `tot_suspected_cases`, `tot_suspected_deaths`, `tot_contacts_traced`, `cur_confirmed`, `cur_suspected_cases`, `cur_suspected_deaths`, `cur_hospitalised`.
- `escovid19data`: `tot_deaths`, `tot_cases`, `cur_cases`, `cur_hosp`, `tot_hosp`, `cur_icu`, `tot_recovered`.
- `europa`: `tot_deaths`, `tot_positive`, `cur_hosp`, `cur_icu`.
- `govcy`: `tot_deaths`, `tot_cases`, `cur_hosp`, `cur_icu`.
- `imed`: `tot_deaths`, `tot_cases`.
- `jhu`: `tot_deaths`, `tot_confirmed`, `tot_recovered`.
- `jhu-usa`: `tot_deaths`, `tot_cases`.
- `jpnmhlw`: `tot_deaths`, `tot_cases`.
- `measles-usa`: `tot_cases`.
- `minciencia`: `tot_cases`.
- `moh`: `tot_cases`, `tot_deaths`, `beds_icu_covid`, `vax`.
- `mpoxgh`: `total_deaths`, `total_cases`.
- `owid`: `total_deaths`, `total_cases`, `total_tests`, `total_tests_per_thousand`, `total_vaccinations`, `total_boosters`, `total_people_vaccinated`, `total_people_fully_vaccinated`, `total_people_vaccinated_per_hundred`, `total_cases_per_million`, `total_deaths_per_million`, `total_vaccinations_per_hundred`, `cur_reproduction_rate`, `cur_icu_patients`, `cur_hosp_patients`, `cur_weekly_hosp_admissions`, `cur_idx_positive_rate`, `total_gdp_per_capita`, `cur_excess_mortality`, `cur_excess_mortality_cumulative_per_million`.
- `phe`: `tot_deaths`, `tot_cases`, `tot_tests`, `tot_vacc1`, `tot_vacc2`.
- `rki`: `tot_deaths`, `tot_cases`.
- `sciensano`: `tot_cases`, `tot_hosp`, `tot_icu`, `tot_res`, `tot_ecmo`.
- `spf`: `tot_P`, `tot_T`, `tot_dchosp`, `cur_hosp`, `tot_rad`, `cur_rea`, `cur_idx_tx_incid`, `incid_hosp`, `incid_rea`, `incid_rad`, `incid_dchosp`, `cur_idx_R`, `cur_idx_tx_occupation_sae`, `cur_tx_pos`, `tot_vacc1`, `tot_vacc_complet`, `tot_vacc_rappel`, `tot_vacc2_rappel`, `cur_nb_A0`, `cur_nb_A1`, `cur_tx_A1`, `cur_nb_C0`, `cur_nb_C1`, `cur_tx_C1`.
- `spfnational`: `tot_dc_hosp`, `cur_reanimation`, `cur_hospitalises`, `cur_cas`, `tot_dc_esms`, `tot_dc`, `cur_tx_pos`.
- `sumeau`: `ratio12`, `ratio54`.

## Reproducing it

```bash
PYVOA_SOURCES_REPORT=report.json pytest -m network tests/test_sources.py
make -C paper agreement REPORT=report.json
```

With `PYVOA_SOURCES_LIVE=1`, the test reads the files of the providers instead of the archive. The weekly job of the continuous integration runs it both ways and keeps each report as an artefact.

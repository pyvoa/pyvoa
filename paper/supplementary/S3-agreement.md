# Supplementary Material S3: agreement of the data with their sources and their geography

Three parts: the agreement of the data with the files of their sources; the matching of their locations with the geography; the vintages of the geographic references and the members of the groupings.

## Agreement with the sources

Every data resource of pyvoa 1.1.0, as parsed, compared with an independent reading of the same files: the archived files, from the Zenodo records of Supplementary Material S2 (`ebolardc`, which has none, from its provider). Run on 2026-12-08 with pandas 3.1.2 and Python 3.12.16, at a relative tolerance of 1e-06. Written by `paper/agreement.py` from `S3-agreement.json`, the report of the network test `tests/test_sources.py`; `S3-agreement.csv` holds the same table.

### What is compared

The second reading, `read_raw()` in the test, opens the files a resource reads with plain pandas and applies the rules of its JSON descriptor itself (rows dropped or selected, records given twice, replacements, wide files made long, composite location names split, territories merged into their country, increments cumulated); it shares no code with the parser. For each resource:

- **Date totals**: for each indicator and each date both give, the sum over all locations of pyvoa's table against the same sum over the raw files. Summing over the locations keeps the check apart from the geographic matching; a location that stops resolving shows as a gap.
- **Last values**: for each pair of a location and an indicator, the last value `get()` returns against the last value of the parsed table.
- **Largest gap**: the largest relative difference found, |a − b| / max(|a|, |b|); a comparison fails beyond the relative tolerance (with an absolute one of 1e-9, for values near zero).
- **Rows**: the rows of the source files, as the selections of the descriptor leave them.
- **Set aside**: rows of locations pyvoa leaves out on purpose, listed below; the raw reading drops them before comparing.
- **Without a place**: rows that give no location, such as cases of no known province; pyvoa leaves them out with a warning giving their share, and the raw reading alike.
- **Gathered**: records a source gives twice for one place and one date, which the descriptor's `keeplast` gathers into one, keeping the last value given, as the raw reading does.

### Results

23 resources, 123 indicators: 112,926 date totals and 11,693 last values compared, the largest relative gap 2.1e-16, floating-point rounding.

| Resource | Indicators | Period | Date totals | Largest gap | Last values | Largest gap | Rows | Set aside | Without a place | Gathered |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `covid19india` | 4 | 2020-01-30 – 2021-06-01 | 1,810 | 0 | 136 | 0 | 16,060 | 529 | 0 | 0 |
| `covidtracking` | 10 | 2020-01-14 – 2021-03-07 | 3,703 | 0 | 398 | 0 | 20,780 | 0 | 0 | 0 |
| `dgs` | 1 | 2020-11-11 – 2022-03-03 | 68 | 0 | 20 | 0 | 20,944 | 0 | 0 | 0 |
| `dpc` | 2 | 2020-02-24 – 2025-01-08 | 3,562 | 0 | 40 | 0 | 37,401 | 0 | 0 | 0 |
| `ebolardc` | 9 | 2026-05-14 – 2026-12-05 | 423 | 0 | 281 | 0 | 18,520 | 0 | 85 | 0 |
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
| `owid` | 20 | 2020-01-01 – 2024-08-14 | 26,402 | 2.1e-16 | 3,445 | 0 | 380,511 | 0 | 0 | 1,408 |
| `phe` | 5 | 2020-01-30 – 2023-11-22 | 5,898 | 0 | 1,747 | 0 | 1,988,030 | 0 | 0 | 0 |
| `rki` | 2 | 2020-03-02 – 2023-01-26 | 2,122 | 0 | 800 | 0 | 848,800 | 0 | 0 | 0 |
| `sciensano` | 5 | 2020-03-01 – 2025-04-30 | 6,567 | 0 | 55 | 0 | 760,508 | 0 | 62,271 | 0 |
| `spf` | 24 | 2020-03-18 – 2023-07-10 | 20,084 | 0 | 2,436 | 0 | 386,113 | 0 | 0 | 0 |
| `spfnational` | 7 | 2020-03-18 – 2023-06-30 | 7,450 | 0 | 7 | 0 | 1,255 | 0 | 0 | 0 |
| `sumeau` | 2 | 2022-08-01 – 2026-10-12 | 359 | 0 | 2 | 0 | 220 | 0 | 0 | 0 |
| **23 resources** | 123 | | 112,926 | 2.1e-16 | 11,693 | 0 | 13,920,505 | 27,314 | 63,716 | 8,163 |

### Locations set aside

- `covid19india`: 529 rows, "India", "State Unassigned".
- `imed`: 5,068 rows, "ΑΥΤΟΒΟΥΛΩΣ", "ΕΛΛΑΔΑ", "ΚΡΟΥΑΖΙΕΡΟΠΛΟΙΟ", "ΠΥΛΕΣ ΕΙΣΟΔΟΥ".
- `jhu`: 17,145 rows, "Antarctica", "Diamond Princess", "MS Zaandam", "Summer Olympics 2020", "Winter Olympics 2022".
- `jhu-usa`: 4,572 rows, "Diamond Princess", "Grand Princess".

National totals listed among the regions (`covid19india`, `imed`), cases of no known state (`covid19india`), Mount Athos, a cruise ship and the points of entry (`imed`), cruise ships, Antarctica and the Olympic games (`jhu`, `jhu-usa`): none is a unit of the geography.

### Rows without a place, records gathered

- `ebolardc`: 85 rows without a place.
- `europa`: 6,409 records given twice, gathered.
- `minciencia`: 1,360 rows without a place; 346 records given twice, gathered.
- `owid`: 1,408 records given twice, gathered.
- `sciensano`: 62,271 rows without a place.

### Indicators compared

- `covid19india`: `tot_deaths`, `tot_cases`, `tot_recovered`, `tot_test`.
- `covidtracking`: `tot_deaths`, `tot_hosp`, `cur_hosp`, `tot_icu`, `cur_icu`, `tot_neg_test`, `tot_pos_test`, `tot_onVentilator`, `cur_onVentilator`, `tot_test`.
- `dgs`: `cur_cases_14d`.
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
- `sciensano`: `tot_cases`, `cur_hosp`, `cur_icu`, `cur_res`, `cur_ecmo`.
- `spf`: `tot_P`, `tot_T`, `tot_dchosp`, `cur_hosp`, `tot_rad`, `cur_rea`, `cur_idx_tx_incid`, `incid_hosp`, `incid_rea`, `incid_rad`, `incid_dchosp`, `cur_idx_R`, `cur_idx_tx_occupation_sae`, `cur_tx_pos`, `tot_vacc1`, `tot_vacc_complet`, `tot_vacc_rappel`, `tot_vacc2_rappel`, `cur_nb_A0`, `cur_nb_A1`, `cur_tx_A1`, `cur_nb_C0`, `cur_nb_C1`, `cur_tx_C1`.
- `spfnational`: `tot_dc_hosp`, `cur_reanimation`, `cur_hospitalises`, `cur_cas`, `tot_dc_esms`, `tot_dc`, `cur_tx_pos`.
- `sumeau`: `ratio12`, `ratio54`.

## Matching of the location identifiers

Run on 2026-12-08 with pyvoa 1.1.0 and Python 3.12.3 by `paper/geography.py`, which writes `S3-geography.json` (`make -C paper geography`); `S3-geography.csv` holds the table, `S3-empty-units.csv` the units left without data, each with its cause. For each resource, the locations its files name are read again by `read_raw()`, so after the rules of its descriptor, and each is looked up as the parser looks it up: its code, upper-cased, among the codes of the geography in `code` mode; in `name` mode, its name through the resource's aliases and pyvoa's country names at the country level, its name upper-cased below it.

- **In the files**: the distinct identifiers of the source files, the columns of a wide file other than its date included, such as the national sums of `rki`.
- **After the rules**: the distinct locations once the rules of the descriptor apply: counties summed into their state (`measles-usa`, `jhu-usa`), parts of a composite name kept, spellings replaced, territories merged into their country, columns dropped; the second reading also sets apart the twelve districts of Berlin that `rki` gives beside Berlin as a whole, which they add up to.
- **Matched**: found among the units of the geography.
- **Set aside**: listed in the test's `LEFT_OUT`, the locations set aside above.
- **Unmatched**: neither: pyvoa would leave the identifier out, listing it in verbose mode, and the weekly test would fail; counted apart whether its rows carry a value or not.
- **Units**: those of the geography the resource uses, without the aggregates pyvoa adds to some (such as mainland Portugal); a world geography counts once per resource.
- **Covered**: the units that hold data.
- **Folded, absent**: a unit without data is folded into another one, by the `merge` of the descriptor or by a source that lists it as a province of another country, whose rows the parser sums; or absent from the source.

Over the 23 resources, the 2,946 identifiers of the files become 2,506 under the rules: 2,493 match a unit of the geography, 13 are set aside, 0 match none. Of the 3,165 units of their geographies, 2,493 hold data; the 672 others are folded into another unit (52) or absent from the source (620).

| Resource | Level | Mode | In the files | After the rules | Matched | Set aside | Unmatched | Units | Covered | Folded | Absent |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `covid19india` | region | name | 38 | 36 | 34 | 2 | 0 | 34 | 34 | 0 | 0 |
| `covidtracking` | subregion | code | 56 | 56 | 56 | 0 | 0 | 56 | 56 | 0 | 0 |
| `dgs` | region | name | 20 | 20 | 20 | 0 | 0 | 20 | 20 | 0 | 0 |
| `dpc` | region | name | 21 | 20 | 20 | 0 | 0 | 20 | 20 | 0 | 0 |
| `ebolardc` | subregion | name | 77 | 71 | 71 | 0 | 0 | 519 | 71 | 0 | 448 |
| `escovid19data` | subregion | name | 52 | 52 | 52 | 0 | 0 | 52 | 52 | 0 | 0 |
| `europa` | country | code | 222 | 214 | 214 | 0 | 0 | 248 | 214 | 8 | 26 |
| `govcy` | country | code | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| `imed` | subregion | name | 56 | 56 | 52 | 4 | 0 | 52 | 52 | 0 | 0 |
| `jhu` | country | name | 200 | 200 | 195 | 5 | 0 | 248 | 195 | 34 | 19 |
| `jhu-usa` | subregion | name | 58 | 58 | 56 | 2 | 0 | 56 | 56 | 0 | 0 |
| `jpnmhlw` | subregion | name | 48 | 47 | 47 | 0 | 0 | 47 | 47 | 0 | 0 |
| `measles-usa` | subregion | name | 442 | 49 | 49 | 0 | 0 | 56 | 49 | 0 | 7 |
| `minciencia` | subregion | code | 346 | 346 | 346 | 0 | 0 | 347 | 346 | 0 | 1 |
| `moh` | subregion | name | 16 | 15 | 15 | 0 | 0 | 15 | 15 | 0 | 0 |
| `mpoxgh` | country | code | 143 | 141 | 141 | 0 | 0 | 248 | 141 | 2 | 105 |
| `owid` | country | code | 237 | 229 | 229 | 0 | 0 | 248 | 229 | 8 | 11 |
| `phe` | subregion | code | 380 | 380 | 380 | 0 | 0 | 382 | 380 | 0 | 2 |
| `rki` | subregion | code | 415 | 400 | 400 | 0 | 0 | 401 | 400 | 0 | 1 |
| `sciensano` | region | name | 12 | 11 | 11 | 0 | 0 | 11 | 11 | 0 | 0 |
| `spf` | subregion | code | 104 | 102 | 102 | 0 | 0 | 102 | 102 | 0 | 0 |
| `spfnational` | country | code | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| `sumeau` | country | code | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| **23 resources** | | | 2,946 | 2,506 | 2,493 | 13 | 0 | 3,165 | 2,493 | 52 | 620 |

The units folded into another one:

- `europa`, folded by the descriptor (merge): Guernsey, Guadeloupe, French Guiana, Jersey, Martinique, Mayotte, French Polynesia, Réunion.
- `jhu`, folded into another country, which names it: Aruba, Anguilla, Bonaire, Sint Eustatius and Saba, Saint Barthélemy, Bermuda, Cook Islands, Curaçao, Cayman Islands, Falkland Islands (Malvinas), Faroe Islands, Guernsey, Gibraltar, Guadeloupe, Greenland, French Guiana, Hong Kong, Isle of Man, Jersey, Macao, Saint Martin (French part), Montserrat, Martinique, Mayotte, New Caledonia, Niue, Pitcairn, French Polynesia, Réunion, Saint Helena, Ascension and Tristan da Cunha, Saint Pierre and Miquelon, Sint Maarten (Dutch part), Turks and Caicos Islands, Virgin Islands, British, Wallis and Futuna.
- `mpoxgh`, folded by the descriptor (merge): Guadeloupe, Martinique.
- `owid`, folded by the descriptor (merge): Guernsey, Guadeloupe, French Guiana, Jersey, Martinique, Mayotte, French Polynesia, Réunion.

## Geographic references and their vintages

Every file of the geographic layer that Supplementary Material S2 lists, and the values `pyvoa/geo.py` holds itself: what it gives, its source, its vintage, and how the vintage is known. *Stated*: written in the archived file, its metadata or its provider's page; *inferred*: from the units it holds; *unknown*: with the bounds the units give, if any. Read from the archived copies; kept by hand in `S3-vintages.csv`, which the paper tests check against S2.

| Geography | Content | Source | Vintage | Evidence | Certainty | File |
|---|---|---|---|---|---|---|
| World | country boundaries | TM World Borders 0.3, thematicmapping.org | version 0.3, 30 July 2008 | Readme.txt of the zip: "VERSION 0.3 - 30 July 2008"; 246 entities, the Netherlands Antilles still one, no South Sudan | stated | `github.com_1175938253.zip` |
| World | boundaries of Sudan | johan/world.geo.json | unknown, after July 2011 | from the collection that gives South Sudan apart; the file holds an id and a name only | inferred | `github.com_4268107279` |
| World | boundaries of South Sudan | johan/world.geo.json | unknown, after July 2011 | South Sudan, independent in July 2011; the file holds an id and a name only | inferred | `github.com_1854498702` |
| World | flags | linssen/country-flag-icons | unknown | no date in the file | unknown | `github.com_2504812701` |
| World | population, area, fertility, median age, urban share | Worldometer, from UN DESA | values for 2026, projected by the World Population Prospects 2024 | title "Population by Country (2026)", column "Population 2026", source "World Population Prospects: The 2024 Revision" | stated | `www.worldometers.info_3137997969` |
| World | population of Jersey and Guernsey, added to the United Kingdom | Statistics Jersey; States of Guernsey | 21 March 2021 | 103,267 and 63,463, the counts of that date, given in the code with their source | stated | `pyvoa/geo.py` |
| World | UN M49 regions and subregions: their codes and names | Wikipedia, "UN M49" | revision 986603718, 1 November 2020 | pinned by its revision in pyvoa/geo.py; the members of each region come from the geoscheme list below | stated | `en.wikipedia.org_3193032226` |
| World | UN geoscheme: region of each country, capitals | Wikipedia, "List of countries by United Nations geoscheme" | revision 1008989486, 26 February 2021 | pinned by its revision in pyvoa/geo.py; differs only by a category from revision 995722927 of 22 December 2020, in force on 1 January 2021 (Wikipedia API) | stated | `en.wikipedia.org_2951535408` |
| World | continents | pycountry_convert | release 0.7.2 | the lower bound pyproject.toml sets | stated |  |
| France | departments | Opendatasoft, georef-france-departement (INSEE, IGN) | 2021 | field year = 2021 for each of the 109 departments | stated | `raw.githubusercontent.com_2335139325` |
| France | populations of the departments | INSEE, Populations légales des départements en 2018 | legal populations of 2018, published 28 December 2020 | title and publication date of the page | stated | `github.com_2291215763` |
| France | population of Mayotte | INSEE | 2017 census | 256,518, given in the code with its source page | stated | `pyvoa/geo.py` |
| France | population of the overseas collectivities, summed (code 980) | INSEE | unknown | five counts in the code; the page it cites belongs to the 2018 legal populations, the counts are not in the archived file | unknown | `pyvoa/geo.py` |
| France | names and logos of the regions | Wikipedia, "Région française" | revision 177269957, 4 December 2020 | pinned by its revision in pyvoa/geo.py | stated | `fr.wikipedia.org_548392600` |
| United States | states | ESRI sample layer "usa states", from the US Census Bureau | layer made on 1 November 2006; boundaries of the 2000 census | states.shp.xml: creation date 20061101, attributes POP2000 and POP2005; state boundaries have not changed since | inferred | `github.com_398557378.zip` |
| United States | populations of the states | US Census Bureau, via Wikipedia, "List of states and territories of the United States" | 2020 census (page of 19 December 2025, revision 1328389274) | column "Population (2020)" | stated | `en.wikipedia.org_2422603347` |
| United States | population of the District of Columbia | US Census Bureau | 2020 census | 689,545, given in the code | stated | `pyvoa/geo.py` |
| Italy | provinces | openpolis/geojson-italy, from ISTAT | unknown, from 2016 to 2025 | 107 provinces, Sud Sardegna (ISTAT 111, created in 2016) among them; ISTAT counts 110 since 1 January 2026; no date in the file | inferred | `raw.githubusercontent.com_2998809187` |
| India | states | deldersveld/topojson, GADM attributes | unknown: names before 2007, boundaries before 2014 | "Uttaranchal" (Uttarakhand since 2007) and "Orissa" (Odisha since 2011); neither Telangana (2014) nor Ladakh (2019) | inferred | `raw.githubusercontent.com_2397056550` |
| Germany | districts (Kreise) | BKG, VG250, via jgehrcke/covid-19-germany-gae | 1 January 2020 | the README of the repository ("State of data: January 1, 2020"); in the file, the latest effective date is 1 January 2019, and Eisenach, merged into the Wartburgkreis in July 2021, is still apart | stated | `github.com_3559548379` |
| Germany | names of the Länder | Wikipedia (de), "Amtlicher Gemeindeschlüssel", via de.zxc.wiki | page of 10 August 2020 | date the page gives at its foot | stated | `de.zxc.wiki_1348256671` |
| Spain | provinces | Opendatasoft, provincias-espanolas | unknown; exported on 6 January 2022 | 52 provinces, unchanged since 1927 but for Ceuta and Melilla; no date in the file | unknown | `github.com_2101355873.zip` |
| United Kingdom | local authority districts | ONS, Local Authority Districts (December 2019) Boundaries UK BUC | December 2019 | name of the layer, fields lad19cd and lad19nm; 382 districts | stated | `github.com_2923844869` |
| United Kingdom | English region of each district | ONS, Local Authority District to Region (April 2018) Lookup in England | April 2018; the five districts of 2019 added in pyvoa/geo.py | header LAD18CD, LAD18NM, RGN18CD, RGN18NM | stated | `hub.arcgis.com_2789866989` |
| Belgium | arrondissements | Opendatasoft, arrondissements-belges-2019 | 2019 | name of the dataset; modification dates up to 1 January 2019; 43 arrondissements | stated | `github.com_4167619742.zip` |
| Portugal | municipalities (concelhos) | GADM attributes (ID_0, HASC_2, CCA_2) | unknown; archive made on 14 May 2021 | 308 municipalities, their number since 2013; no date in the file | unknown | `github.com_2268149835.zip` |
| Malaysia | states | JUPEM and ISCGM, Global Map Malaysia 2.1, via Stanford EarthWorks | published 6 November 2012 (titled "Districts, Malaysia, 2013") | ISO 19139 metadata in the zip: title, edition 2.1, publication date | stated | `stacks.stanford.edu_894069651.zip` |
| Chile | comunas | Biblioteca del Congreso Nacional, via the Dirección Meteorológica de Chile | unknown, before September 2018; exported on 30 June 2022 | 346 comunas in 15 regions, without Ñuble (created in September 2018); pyvoa assigns Ñuble its comunas by their codes | inferred | `geonode.meteochile.gob.cl_1059462176.zip` |
| Chile | codes of the comunas (CUT) | pyvoa's geo record on Zenodo | after September 2018 | Ñuble's 21 comunas carry its codes, 16xxx | inferred | `chl_comuna_codes.csv` |
| WHO Europe | sub-national regions and their populations | WHO Regional Office for Europe (national sources: NUTS, HDX, EuroGeographics) | April 2021; year of the populations not given | field LastUpdate from 23 November 2020 to 7 April 2021 | inferred | `github.com_281814880` |
| Greece | nomoi and their populations | geodata.gov.gr (ELSTAT) | boundaries of September 2010, before the Kallikratis reform (2011); populations of the 2001 census | files of 6 September 2010; 54 nomoi and Mount Athos; field POP sums to 10,934,097, the 2001 census count | inferred | `github.com_1606658814.zip` |
| Japan | prefectures | GSI, Global Map Japan, via dataofjapan/land | unknown | 47 prefectures, unchanged since 1972; no date in the file | unknown | `raw.githubusercontent.com_1219552663` |
| Japan | populations and areas of the prefectures | Statistics Bureau of Japan | populations of the 2020 census; areas unknown | given in the code: Tokyo 14,047,594, the 2020 census count | stated | `pyvoa/geo.py` |
| DR Congo | health zones | INRB-UMIE, BDBV2026-Data, from HDX's DRC health zones (DSNIS) | built in 2026; version of the boundaries unknown | 519 health zones in 26 provinces; no version in the file | unknown | `raw.githubusercontent.com_1514732914` |
| DR Congo | populations of the health zones | WorldPop, summed by INRB-UMIE | year of the estimate unknown | 519 lines, a name and a count, no date | unknown | `raw.githubusercontent.com_1086191760` |

Six geographies give populations below the country, France, the United States, WHO Europe, Greece, Japan and DR Congo: pyvoa refuses `normalize` below the country level of the others. Some boundaries are older than the data they hold (the world's, India's, Greece's, Chile's, Malaysia's): a unit created since is matched to the unit it came from.

## Groupings: their members on 1 January 2021

A grouping passed in `where` stands for its member states on 1 January 2021, in the middle of the COVID-19 years most resources cover; a list of countries gives any other membership. The membership was established from the revision of each grouping's Wikipedia page in force on that date, member states alone: neither observers nor candidates, and a suspended member counted. The members are those pyvoa 1.1.0 returns (`S3-geography.json`).

| Grouping | Members | Page | Revision in force on 1 January 2021 | Note |
|---|---:|---|---|---|
| European Union | 27 | Member state of the European Union | [996794494](https://en.wikipedia.org/w/index.php?oldid=996794494), 2020-12-28 | the 27 states, the United Kingdom having left on 31 January 2020 |
| G7 | 7 | G7 | [997491535](https://en.wikipedia.org/w/index.php?oldid=997491535), 2020-12-31 |  |
| G8 | 8 | G8 | [996513966](https://en.wikipedia.org/w/index.php?oldid=996513966), 2020-12-27 | the historical group, with Russia, suspended since 2014 |
| G20 | 19 | G20 | [996976109](https://en.wikipedia.org/w/index.php?oldid=996976109), 2020-12-29 | the 19 states; the European Union is not a country |
| OECD | 37 | OECD | [996751816](https://en.wikipedia.org/w/index.php?oldid=996751816), 2020-12-28 | 37 members: Colombia (2020) in, Costa Rica (May 2021) not yet |
| G77 | 134 | Group of 77 | [994943293](https://en.wikipedia.org/w/index.php?oldid=994943293), 2020-12-18 |  |
| BRICS | 5 | BRICS | [996901886](https://en.wikipedia.org/w/index.php?oldid=996901886), 2020-12-29 | before the enlargement of 2024 |
| Commonwealth | 54 | Member states of the Commonwealth of Nations | [997529527](https://en.wikipedia.org/w/index.php?oldid=997529527), 2020-12-31 | before Gabon and Togo (2022) |
| CELAC | 33 | Community of Latin American and Caribbean States | [997044144](https://en.wikipedia.org/w/index.php?oldid=997044144), 2020-12-29 | Brazil counted: it suspended its participation in January 2020 without leaving |
| CEDEAO | 15 | ECOWAS | [993041055](https://en.wikipedia.org/w/index.php?oldid=993041055), 2020-12-08 | with Burkina Faso, Mali and Niger, who left in January 2025 |
| SADC | 16 | Southern African Development Community | [995317719](https://en.wikipedia.org/w/index.php?oldid=995317719), 2020-12-20 |  |
| AMU | 5 | Arab Maghreb Union | [994675042](https://en.wikipedia.org/w/index.php?oldid=994675042), 2020-12-16 |  |
| CEEAC | 11 | Economic Community of Central African States | [994958092](https://en.wikipedia.org/w/index.php?oldid=994958092), 2020-12-18 |  |
| EAC | 6 | East African Community | [991401292](https://en.wikipedia.org/w/index.php?oldid=991401292), 2020-11-29 | before DR Congo (2022) and Somalia (2024) |
| CENSAD | 29 | Community of Sahel–Saharan States | [995832355](https://en.wikipedia.org/w/index.php?oldid=995832355), 2020-12-23 | Cabo Verde, Kenya, Liberia and Sao Tome and Principe rest on this revision alone |
| COMESA | 21 | Common Market for Eastern and Southern Africa | [996217402](https://en.wikipedia.org/w/index.php?oldid=996217402), 2020-12-25 |  |

- **European Union**: AUT, BEL, BGR, CYP, CZE, DEU, DNK, ESP, EST, FIN, FRA, GRC, HRV, HUN, IRL, ITA, LTU, LUX, LVA, MLT, NLD, POL, PRT, ROU, SVK, SVN, SWE.
- **G7**: CAN, DEU, FRA, GBR, ITA, JPN, USA.
- **G8**: CAN, DEU, FRA, GBR, ITA, JPN, RUS, USA.
- **G20**: ARG, AUS, BRA, CAN, CHN, DEU, FRA, GBR, IDN, IND, ITA, JPN, KOR, MEX, RUS, SAU, TUR, USA, ZAF.
- **OECD**: AUS, AUT, BEL, CAN, CHE, CHL, COL, CZE, DEU, DNK, ESP, EST, FIN, FRA, GBR, GRC, HUN, IRL, ISL, ISR, ITA, JPN, KOR, LTU, LUX, LVA, MEX, NLD, NOR, NZL, POL, PRT, SVK, SVN, SWE, TUR, USA.
- **G77**: AFG, AGO, ARE, ARG, ATG, AZE, BDI, BEN, BFA, BGD, BHR, BHS, BLZ, BOL, BRA, BRB, BRN, BTN, BWA, CAF, CHL, CHN, CIV, CMR, COD, COG, COL, COM, CPV, CRI, CUB, DJI, DMA, DOM, DZA, ECU, EGY, ERI, ETH, FJI, FSM, GAB, GHA, GIN, GMB, GNB, GNQ, GRD, GTM, GUY, HND, HTI, IDN, IND, IRN, IRQ, JAM, JOR, KEN, KHM, KIR, KNA, KWT, LAO, LBN, LBR, LBY, LCA, LKA, LSO, MAR, MDG, MDV, MHL, MLI, MMR, MNG, MOZ, MRT, MUS, MWI, MYS, NAM, NER, NGA, NIC, NPL, NRU, OMN, PAK, PAN, PER, PHL, PNG, PRK, PRY, PSE, QAT, RWA, SAU, SDN, SEN, SGP, SLB, SLE, SLV, SOM, SSD, STP, SUR, SWZ, SYC, SYR, TCD, TGO, THA, TJK, TKM, TLS, TON, TTO, TUN, TZA, UGA, URY, VCT, VEN, VNM, VUT, WSM, YEM, ZAF, ZMB, ZWE.
- **BRICS**: BRA, CHN, IND, RUS, ZAF.
- **Commonwealth**: ATG, AUS, BGD, BHS, BLZ, BRB, BRN, BWA, CAN, CMR, CYP, DMA, FJI, GBR, GHA, GMB, GRD, GUY, IND, JAM, KEN, KIR, KNA, LCA, LKA, LSO, MDV, MLT, MOZ, MUS, MWI, MYS, NAM, NGA, NRU, NZL, PAK, PNG, RWA, SGP, SLB, SLE, SWZ, SYC, TON, TTO, TUV, TZA, UGA, VCT, VUT, WSM, ZAF, ZMB.
- **CELAC**: ARG, ATG, BHS, BLZ, BOL, BRA, BRB, CHL, COL, CRI, CUB, DMA, DOM, ECU, GRD, GTM, GUY, HND, HTI, JAM, KNA, LCA, MEX, NIC, PAN, PER, PRY, SLV, SUR, TTO, URY, VCT, VEN.
- **CEDEAO**: BEN, BFA, CIV, CPV, GHA, GIN, GMB, GNB, LBR, MLI, NER, NGA, SEN, SLE, TGO.
- **SADC**: AGO, BWA, COD, COM, LSO, MDG, MOZ, MUS, MWI, NAM, SWZ, SYC, TZA, ZAF, ZMB, ZWE.
- **AMU**: DZA, LBY, MAR, MRT, TUN.
- **CEEAC**: AGO, BDI, CAF, CMR, COD, COG, GAB, GNQ, RWA, STP, TCD.
- **EAC**: BDI, KEN, RWA, SSD, TZA, UGA.
- **CENSAD**: BEN, BFA, CAF, CIV, COM, CPV, DJI, EGY, ERI, GHA, GIN, GMB, GNB, KEN, LBR, LBY, MAR, MLI, MRT, NER, NGA, SDN, SEN, SLE, SOM, STP, TCD, TGO, TUN.
- **COMESA**: BDI, COD, COM, DJI, EGY, ERI, ETH, KEN, LBY, MDG, MUS, MWI, RWA, SDN, SOM, SWZ, SYC, TUN, UGA, ZMB, ZWE.

## Reproducing it

```bash
PYVOA_SOURCES_REPORT=report.json pytest -m network tests/test_sources.py
make -C paper agreement REPORT=report.json
make -C paper geography
```

With `PYVOA_SOURCES_LIVE=1`, the test reads the files of the providers instead of the archive. The weekly job of the continuous integration runs it both ways and keeps each report as an artefact. `make -C paper geography` parses every resource again, from the cache when it holds the files, and writes S3 anew.

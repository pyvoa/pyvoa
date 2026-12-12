# Supplementary Material S3: agreement of the data with their sources and their geography

## In short

- **Agreement with the sources** (R1.1, R2.3, R3.1, R4.6, E.1): the 23 data resources of pyvoa 1.1.0, as parsed, agree with an independent reading of the same files: 112,926 date totals over 123 indicators and 11,693 last values, the largest relative gap 2.1e-16, a floating-point rounding; compared place by place, all 11,693 pairs of a place and an indicator agree over their 9,922,128 dated values.
- **Matching of the locations** (R1.4, R2.6, R4.4, R6.6): the 2,946 location identifiers of the files become 2,506 under the rules of the descriptors; 2,493 match a unit of the geography, 13 are set aside on purpose, and none is left unmatched. Of the 3,165 units, 672 hold no data, each for a cause found in the source.
- **Vintages and groupings** (R2.6, R2.7, R3.8, R4.4): the source and vintage of every geographic reference, boundaries and populations, and the members of every grouping on 1 January 2021.

## Agreement with the sources

Every data resource of pyvoa 1.1.0, as parsed, compared with an independent reading of the same files: the archived files, from the Zenodo records of Supplementary Material S2 (`ebolardc`, which has none, from its provider); relative tolerance 1e-06.

### What is compared

The second reading, `read_raw()` in the network test `tests/test_sources.py`, opens the files with plain pandas and applies the rules of the resource's JSON descriptor itself; it shares no code with the parser. It applies the same rules: it checks that pyvoa reads the files as its descriptor says, not the rules, which follow the provider's documentation (Section 2.3 of the paper). For each resource:

- **Date totals**: for each indicator and each date, the sum over all locations of pyvoa's table against the same sum over the raw files; summing over the locations keeps this check apart from the matching of the locations, checked below.
- **Last values**: for each pair of a location and an indicator, the last value `get()` returns against the last value of the parsed table: this checks the query interface, not the source.
- **Largest gap**: the largest relative difference, |a − b| / max(|a|, |b|).
- **Set aside**: rows of locations that are no unit of the geography, left out on purpose and listed below.
- **Gathered**: records a source gives twice for one place and one date, kept once (the descriptor's `keeplast`).

### Results

| Resource | Indicators | Period | Date totals | Largest gap | Last values | Largest gap | Set aside | Gathered |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `covid19india` | 4 | 2020-01-30 – 2021-06-01 | 1,810 | 0 | 136 | 0 | 529 | 0 |
| `covidtracking` | 10 | 2020-01-14 – 2021-03-07 | 3,703 | 0 | 398 | 0 | 0 | 0 |
| `dgs` | 1 | 2020-11-11 – 2022-03-03 | 68 | 0 | 20 | 0 | 0 | 0 |
| `dpc` | 2 | 2020-02-24 – 2025-01-08 | 3,562 | 0 | 40 | 0 | 0 | 0 |
| `ebolardc` | 9 | 2026-05-14 – 2026-12-05 | 423 | 0 | 281 | 0 | 0 | 0 |
| `escovid19data` | 7 | 2020-02-09 – 2023-07-02 | 7,130 | 0 | 250 | 0 | 0 | 0 |
| `europa` | 4 | 2020-01-03 – 2023-05-03 | 4,826 | 0 | 457 | 0 | 0 | 6,409 |
| `govcy` | 4 | 2020-03-09 – 2022-04-14 | 3,038 | 0 | 4 | 0 | 0 | 0 |
| `imed` | 2 | 2020-02-26 – 2022-12-20 | 1,981 | 0 | 87 | 0 | 5,068 | 0 |
| `jhu` | 3 | 2020-01-22 – 2023-03-09 | 3,429 | 0 | 585 | 0 | 17,145 | 0 |
| `jhu-usa` | 2 | 2020-01-22 – 2023-03-09 | 2,286 | 0 | 112 | 0 | 4,572 | 0 |
| `jpnmhlw` | 2 | 2020-05-09 – 2023-05-09 | 2,192 | 0 | 94 | 0 | 0 | 0 |
| `measles-usa` | 1 | 2025-01-16 – 2026-10-02 | 449 | 0 | 49 | 0 | 0 | 0 |
| `minciencia` | 1 | 2020-03-30 – 2021-01-08 | 84 | 0 | 346 | 0 | 0 | 346 |
| `moh` | 4 | 2020-01-25 – 2025-05-31 | 6,141 | 0 | 60 | 0 | 0 | 0 |
| `mpoxgh` | 2 | 2022-05-01 – 2026-04-30 | 2,922 | 0 | 282 | 0 | 0 | 0 |
| `owid` | 20 | 2020-01-01 – 2024-08-14 | 26,402 | 2.1e-16 | 3,445 | 0 | 0 | 1,408 |
| `phe` | 5 | 2020-01-30 – 2023-11-22 | 5,898 | 0 | 1,747 | 0 | 0 | 0 |
| `rki` | 2 | 2020-03-02 – 2023-01-26 | 2,122 | 0 | 800 | 0 | 0 | 0 |
| `sciensano` | 5 | 2020-03-01 – 2025-04-30 | 6,567 | 0 | 55 | 0 | 0 | 0 |
| `spf` | 24 | 2020-03-18 – 2023-07-10 | 20,084 | 0 | 2,436 | 0 | 0 | 0 |
| `spfnational` | 7 | 2020-03-18 – 2023-06-30 | 7,450 | 0 | 7 | 0 | 0 | 0 |
| `sumeau` | 2 | 2022-08-01 – 2026-10-12 | 359 | 0 | 2 | 0 | 0 | 0 |
| **23 resources** | 123 | | 112,926 | 2.1e-16 | 11,693 | 0 | 27,314 | 8,163 |

### Locations set aside

- `covid19india`: 529 rows, "India", "State Unassigned".
- `imed`: 5,068 rows, "ΑΥΤΟΒΟΥΛΩΣ", "ΕΛΛΑΔΑ", "ΚΡΟΥΑΖΙΕΡΟΠΛΟΙΟ", "ΠΥΛΕΣ ΕΙΣΟΔΟΥ".
- `jhu`: 17,145 rows, "Antarctica", "Diamond Princess", "MS Zaandam", "Summer Olympics 2020", "Winter Olympics 2022".
- `jhu-usa`: 4,572 rows, "Diamond Princess", "Grand Princess".

National totals listed among the regions, cases of no known state, Mount Athos, cruise ships, points of entry, Antarctica and the Olympic games: none is a unit of the geography.

### Rows without a place

Rows that name no location, such as cases of no known province, are left out by pyvoa and by the second reading alike, with a warning giving the share of each indicator they hold. A row is not a case: the 85 such rows of `ebolardc`, 1,360 such rows of `minciencia`, 62,271 such rows of `sciensano` hold a small share of the values, 1.4% of the Belgian cases for `sciensano` (Section 2.4 of the paper).

### Place by place

The date totals cannot see a value attributed to the wrong place, so each resource was also compared place by place (pyvoa 1.1.0, archived data, 2026-12-09). For each unit of the geography and each indicator, pyvoa's parsed series was compared with the sum of the raw rows, read by `read_raw()`, whose identifier is sent to that unit by matching rules written again apart from the parser: by code, or by name in upper case, with pyvoa's alias table for the country names of `jhu`, checked against an exact pycountry lookup. Rows without a place and locations set aside are left out on both sides; merged territories are folded into their country, and the sub-units a source lists under one place summed, by the second reading.

All 11,693 pairs of the 23 resources agree over 9,922,128 dated values: no value is present on one side only, and the largest relative gap, 3.1e-15, is a floating-point rounding. As a negative control, swapping the two identifiers with the most values makes their pairs differ, in each of the 20 resources with more than one place. The geography itself (units, codes, names) is pyvoa's, and the rules of the descriptor apply on both sides.

## Matching of the location identifiers

Run on 2026-12-08 with pyvoa 1.1.0. For each resource, the locations its files name, after the rules of its descriptor, are looked up as the parser looks them up, by code or by name.

- **In the files**: the distinct identifiers of the source files.
- **After the rules**: the distinct locations once the rules of the descriptor apply: counties summed into their state, spellings replaced, territories merged into their country.
- **Matched**: found among the units of the geography.
- **Set aside**: the locations set aside above.
- **Unmatched**: neither; pyvoa would leave the identifier out, and the weekly test would fail.
- **Units**: those of the geography the resource uses; *covered*, those that hold data.
- **Folded, absent**: a unit without data is folded into another one, by the descriptor or by the source, or absent from the source.

| Resource | Level | In the files | After the rules | Matched | Set aside | Unmatched | Units | Covered | Folded | Absent |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `covid19india` | region | 38 | 36 | 34 | 2 | 0 | 34 | 34 | 0 | 0 |
| `covidtracking` | subregion | 56 | 56 | 56 | 0 | 0 | 56 | 56 | 0 | 0 |
| `dgs` | region | 20 | 20 | 20 | 0 | 0 | 20 | 20 | 0 | 0 |
| `dpc` | region | 21 | 20 | 20 | 0 | 0 | 20 | 20 | 0 | 0 |
| `ebolardc` | subregion | 77 | 71 | 71 | 0 | 0 | 519 | 71 | 0 | 448 |
| `escovid19data` | subregion | 52 | 52 | 52 | 0 | 0 | 52 | 52 | 0 | 0 |
| `europa` | country | 222 | 214 | 214 | 0 | 0 | 248 | 214 | 8 | 26 |
| `govcy` | country | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| `imed` | subregion | 56 | 56 | 52 | 4 | 0 | 52 | 52 | 0 | 0 |
| `jhu` | country | 200 | 200 | 195 | 5 | 0 | 248 | 195 | 34 | 19 |
| `jhu-usa` | subregion | 58 | 58 | 56 | 2 | 0 | 56 | 56 | 0 | 0 |
| `jpnmhlw` | subregion | 48 | 47 | 47 | 0 | 0 | 47 | 47 | 0 | 0 |
| `measles-usa` | subregion | 442 | 49 | 49 | 0 | 0 | 56 | 49 | 0 | 7 |
| `minciencia` | subregion | 346 | 346 | 346 | 0 | 0 | 347 | 346 | 0 | 1 |
| `moh` | subregion | 16 | 15 | 15 | 0 | 0 | 15 | 15 | 0 | 0 |
| `mpoxgh` | country | 143 | 141 | 141 | 0 | 0 | 248 | 141 | 2 | 105 |
| `owid` | country | 237 | 229 | 229 | 0 | 0 | 248 | 229 | 8 | 11 |
| `phe` | subregion | 380 | 380 | 380 | 0 | 0 | 382 | 380 | 0 | 2 |
| `rki` | subregion | 415 | 400 | 400 | 0 | 0 | 401 | 400 | 0 | 1 |
| `sciensano` | region | 12 | 11 | 11 | 0 | 0 | 11 | 11 | 0 | 0 |
| `spf` | subregion | 104 | 102 | 102 | 0 | 0 | 102 | 102 | 0 | 0 |
| `spfnational` | country | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| `sumeau` | country | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| **23 resources** | | 2,946 | 2,506 | 2,493 | 13 | 0 | 3,165 | 2,493 | 52 | 620 |

## Geographic references and their vintages

Every file of the geographic layer that Supplementary Material S2 lists, and the values pyvoa holds itself: what it gives, its source and its vintage. *Stated*: written in the file, its metadata or its provider's page; *inferred*: from the units it holds; *unknown*: not established.

| Geography | Content | Source | Vintage | Certainty |
|---|---|---|---|---|
| World | country boundaries | TM World Borders 0.3, thematicmapping.org | version 0.3, 30 July 2008 | stated |
| World | boundaries of Sudan | johan/world.geo.json | unknown, after July 2011 | inferred |
| World | boundaries of South Sudan | johan/world.geo.json | unknown, after July 2011 | inferred |
| World | flags | linssen/country-flag-icons | unknown | unknown |
| World | population, area, fertility, median age, urban share | Worldometer, from UN DESA | values for 2026, projected by the World Population Prospects 2024 | stated |
| World | population of Jersey and Guernsey, added to the United Kingdom | Statistics Jersey; States of Guernsey | 21 March 2021 | stated |
| World | UN M49 regions and subregions: their codes and names | Wikipedia, "UN M49" | revision 986603718, 1 November 2020 | stated |
| World | UN geoscheme: region of each country, capitals | Wikipedia, "List of countries by United Nations geoscheme" | revision 1008989486, 26 February 2021 | stated |
| World | continents | pycountry_convert | release 0.7.2 | stated |
| France | departments | Opendatasoft, georef-france-departement (INSEE, IGN) | 2021 | stated |
| France | populations of the departments | INSEE, Populations légales des départements en 2018 | legal populations of 2018, published 28 December 2020 | stated |
| France | population of Mayotte | INSEE | 2017 census | stated |
| France | population of the overseas collectivities, summed (code 980) | INSEE | unknown | unknown |
| France | names and logos of the regions | Wikipedia, "Région française" | revision 177269957, 4 December 2020 | stated |
| United States | states | ESRI sample layer "usa states", from the US Census Bureau | layer made on 1 November 2006; boundaries of the 2000 census | inferred |
| United States | populations of the states | US Census Bureau, via Wikipedia, "List of states and territories of the United States" | 2020 census (page of 19 December 2025, revision 1328389274) | stated |
| United States | population of the District of Columbia | US Census Bureau | 2020 census | stated |
| Italy | provinces | openpolis/geojson-italy, from ISTAT | unknown, from 2016 to 2025 | inferred |
| India | states | deldersveld/topojson, GADM attributes | unknown: names before 2007, boundaries before 2014 | inferred |
| Germany | districts (Kreise) | BKG, VG250, via jgehrcke/covid-19-germany-gae | 1 January 2020 | stated |
| Germany | names of the Länder | Wikipedia (de), "Amtlicher Gemeindeschlüssel", via de.zxc.wiki | page of 10 August 2020 | stated |
| Spain | provinces | Opendatasoft, provincias-espanolas | unknown; exported on 6 January 2022 | unknown |
| United Kingdom | local authority districts | ONS, Local Authority Districts (December 2019) Boundaries UK BUC | December 2019 | stated |
| United Kingdom | English region of each district | ONS, Local Authority District to Region (April 2018) Lookup in England | April 2018; the five districts of 2019 added in pyvoa/geo.py | stated |
| Belgium | arrondissements | Opendatasoft, arrondissements-belges-2019 | 2019 | stated |
| Portugal | municipalities (concelhos) | GADM attributes (ID_0, HASC_2, CCA_2) | unknown; archive made on 14 May 2021 | unknown |
| Malaysia | states | JUPEM and ISCGM, Global Map Malaysia 2.1, via Stanford EarthWorks | published 6 November 2012 (titled "Districts, Malaysia, 2013") | stated |
| Chile | comunas | Biblioteca del Congreso Nacional, via the Dirección Meteorológica de Chile | unknown, before September 2018; exported on 30 June 2022 | inferred |
| Chile | codes of the comunas (CUT) | pyvoa's geo record on Zenodo | after September 2018 | inferred |
| WHO Europe | sub-national regions and their populations | WHO Regional Office for Europe (national sources: NUTS, HDX, EuroGeographics) | April 2021; year of the populations not given | inferred |
| Greece | nomoi and their populations | geodata.gov.gr (ELSTAT) | boundaries of September 2010, before the Kallikratis reform (2011); populations of the 2001 census | inferred |
| Japan | prefectures | GSI, Global Map Japan, via dataofjapan/land | unknown | unknown |
| Japan | populations and areas of the prefectures | Statistics Bureau of Japan | populations of the 2020 census; areas unknown | stated |
| DR Congo | health zones | INRB-UMIE, BDBV2026-Data, from HDX's DRC health zones (DSNIS) | built in 2026; version of the boundaries unknown | unknown |
| DR Congo | populations of the health zones | WorldPop, summed by INRB-UMIE | year of the estimate unknown | unknown |

What an unknown vintage changes. For boundaries (Spain, Portugal, Japan, the DR Congo) it bears on maps only: every identifier of those resources matches a unit (table above). For populations it bears on the rates `normalize` gives: those of the DR Congo health zones, of WHO Europe's regions and of France's overseas collectivities, whose year is not known. Six geographies give populations below the country, France, the United States, WHO Europe, Greece, Japan and DR Congo: pyvoa refuses `normalize` below the country level of the others. Some boundaries are older than the data they hold (the world's, India's, Greece's, Chile's, Malaysia's): a unit created since is matched to the unit it came from.

## Groupings: their members on 1 January 2021

A grouping passed in `where` stands for its member states on 1 January 2021, in the middle of the COVID-19 years most resources cover; a list of countries gives any other membership. The membership was taken from the revision of each grouping's Wikipedia page in force on that date, member states alone. The regions and subregions of the United Nations M49 standard are read the same way, from a dated revision of the page that reproduces the standard's table.

| Grouping | Members | Revision in force on 1 January 2021 | Note |
|---|---:|---|---|
| European Union | 27 | [996794494](https://en.wikipedia.org/w/index.php?oldid=996794494), 2020-12-28 | the 27 states, the United Kingdom having left on 31 January 2020 |
| G7 | 7 | [997491535](https://en.wikipedia.org/w/index.php?oldid=997491535), 2020-12-31 |  |
| G8 | 8 | [996513966](https://en.wikipedia.org/w/index.php?oldid=996513966), 2020-12-27 | the historical group, with Russia, suspended since 2014 |
| G20 | 19 | [996976109](https://en.wikipedia.org/w/index.php?oldid=996976109), 2020-12-29 | the 19 states; the European Union is not a country |
| OECD | 37 | [996751816](https://en.wikipedia.org/w/index.php?oldid=996751816), 2020-12-28 | 37 members: Colombia (2020) in, Costa Rica (May 2021) not yet |
| G77 | 134 | [994943293](https://en.wikipedia.org/w/index.php?oldid=994943293), 2020-12-18 |  |
| BRICS | 5 | [996901886](https://en.wikipedia.org/w/index.php?oldid=996901886), 2020-12-29 | before the enlargement of 2024 |
| Commonwealth | 54 | [997529527](https://en.wikipedia.org/w/index.php?oldid=997529527), 2020-12-31 | before Gabon and Togo (2022) |
| CELAC | 33 | [997044144](https://en.wikipedia.org/w/index.php?oldid=997044144), 2020-12-29 | Brazil counted: it suspended its participation in January 2020 without leaving |
| CEDEAO | 15 | [993041055](https://en.wikipedia.org/w/index.php?oldid=993041055), 2020-12-08 | with Burkina Faso, Mali and Niger, who left in January 2025 |
| SADC | 16 | [995317719](https://en.wikipedia.org/w/index.php?oldid=995317719), 2020-12-20 |  |
| AMU | 5 | [994675042](https://en.wikipedia.org/w/index.php?oldid=994675042), 2020-12-16 |  |
| CEEAC | 11 | [994958092](https://en.wikipedia.org/w/index.php?oldid=994958092), 2020-12-18 |  |
| EAC | 6 | [991401292](https://en.wikipedia.org/w/index.php?oldid=991401292), 2020-11-29 | before DR Congo (2022) and Somalia (2024) |
| CENSAD | 29 | [995832355](https://en.wikipedia.org/w/index.php?oldid=995832355), 2020-12-23 | Cabo Verde, Kenya, Liberia and Sao Tome and Principe rest on this revision alone |
| COMESA | 21 | [996217402](https://en.wikipedia.org/w/index.php?oldid=996217402), 2020-12-25 |  |

## Data files

- `S3-agreement.json`: the report of the network test, as written on 2026-12-08, with the versions it ran with.
- `S3-agreement.csv`: the table of the agreement, with the rows and the rows without a place of each resource, and the names of the indicators compared.
- `S3-geography.json`, `S3-geography.csv`: the matching, resource by resource, and the members of every grouping.
- `S3-empty-units.csv`: every unit without data, with its cause.
- `S3-places.json`: the comparison place by place, resource by resource, with its negative control and the pairs that differ (none).
- `S3-vintages.csv`, `S3-groupings.csv`: the vintages and the groupings, each row with its evidence and the archived file it was read from.

They are written again at each release from the network test, which runs every week on the archived files and on the providers' current ones.

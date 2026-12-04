# Changelog

## Unreleased

- missing days: a running total (`tot_…`, `total_…`) is interpolated between
  the two values around a day its source left empty, so that `daily` shows a
  steady increase instead of a zero followed by a jump, and a source
  published once a week rises day by day; the total is kept. A silence of
  more than 31 days, and any variable that is not a running total, still
  keep their last value.
- edges: a series has no `daily` value on its first day, no `weekly` value
  over its first seven and no `smooth7` value over its first six, instead of
  values taken from the days after; `when` is cut after the computations, so
  that `what='daily', option='smooth7'` no longer gives zero over the first
  week of a range.
- `when`: a date is settled on the dates on which one of the locations asked
  for has a value of the quantity handed out, no longer on those of the data.
  A histogram or a map of the first date in `daily` was empty without a word
  (a map failed on it): it shows the day after, with a warning saying why,
  and `get(what='daily')` no longer starts on a row without any value. A
  date before or after the data was moved at one end of the range only,
  which left it empty ('Data seems to be empty', in `current` too): it is
  moved to the first or last date with a value; a range without any is
  refused with the dates there are. A chart with no value to draw, or zero
  everywhere, says so with its date, under matplotlib and bokeh alike.
- data: `spf`'s vaccination counts (`tot_vacc1`, `tot_vacc_complet`,
  `tot_vacc_rappel`, `tot_vacc2_rappel`) were twice too high, the all-ages
  class of the file being summed with the age classes.
- data: a record a source gives twice is no longer summed. A new key of the
  database descriptions, `keeplast`, keeps for each place, date and value of
  the columns it names the last value given, column by column: Austria's
  cases in `europa` were twice too high from March 2020 to June 2021,
  `minciencia` doubled every commune on its last date, 8 January 2021, and
  `owid` the GDP of the Faroe Islands and East Timor.
- dependencies: `pillow>=8.3.2` is declared, since pyvoa imports it (the logo
  of the matplotlib charts); matplotlib brought it anyway. The floor is the
  oldest release with wheels for Python 3.10. `get_posteriors()`, which no
  code called, is commented out, and with it the only import of scipy,
  which pyvoa never declared.
- names: `listwhere()` writes the names as `get()` does in a national or
  sub-national database -- Greece's prefectures, which the geography gives
  in capitals, title-cased in both (one rule, `tools.shown_name()`); a
  world-wide database keeps its groupings ('OECD') as they are.
- pie charts, bokeh: the hover tool gives the share of the slice, with or
  without the date slider.
- cache: a database parsed in live mode keeps pickles of its own
  (`<db>_live.pkl`). They were shared: after a live parse, `setwhom(db,
  reload=False)` in archive mode read the live data back without a word.
- matplotlib: the type of a chart is sized relative to matplotlib's
  `font.size` (10 points unless set otherwise), no longer in points: setting
  `matplotlib.rcParams['font.size']` now scales the axis labels, the legends,
  the colour bar and the credit line of a map too, which kept 8- and 6-point
  sizes. Nothing changes at the default size.
- maps, matplotlib: borders of 0.25 point instead of 0.2, the thinnest line
  publishers advise for print.
- pie charts, matplotlib: the percentages are written at 0.7 of the radius
  instead of 0.6, where a slice is wider; those of two neighbouring slices of
  5 to 9 % touched once the chart was printed at a column's width.
- pie charts: the slices of one chart get colours of their own -- past twenty
  locations front's colours repeated, and two slices could share one --,
  the percentage is written on a slice of 5 % or more only, so that the
  labels of thin slices no longer overlap, and the legend gives every slice
  with its percentage (matplotlib).
- descriptors: `CONTRIBUTING.md` (section 6) documents every key of the JSON
  descriptors -- required or not, meaning, example, the order in which the
  parser applies them, the validation and the limits of the mechanism --
  around the descriptor of `measles-usa`; `tests/test_readme.py` fails on a
  key a shipped descriptor uses and the guide does not list. The validation
  now stops at the first dataset or column missing a required key: a later
  one that passed used to hide it.
- archive: a file is read from its provider instead of the archive only when
  the archive has no copy of it (Zenodo answers 404). Zenodo failing (a 500,
  a 429 under load) used to send pyvoa to the provider as well, which in
  archive mode cached a live page under the archive's name, for good: on CI
  a population page that now writes "Turkey (Türkiye)" broke `owid`, and a
  dead provider's page stood for the geography of Chile. A server answering
  429 or 5xx is now tried twice more, after 5 then 20 seconds, and an error
  is raised if it keeps failing.
- archive: every file read from the Zenodo archive is checked against the
  MD5 checksum the release records for it in `pyvoa/archive.json`, shipped
  with the package and written with Supplementary Material S2 of the paper
  (`make -C paper manifest`); a file with another content raises an error
  and is not stored. A copy already in the cache is checked too, the first
  time it is read in a session: an older release may have stored another
  file under the archive's name (a provider's page, read when the archive
  failed), which no download replaced, `reload=True` included. A copy that
  differs is downloaded again, with a warning, and never used, even when
  the archive cannot be reached. Files read from a provider are not
  checked, nor is the result of a previous parse that `reload=False` reads
  back: after upgrading, or after such a warning, `reload=True` parses the
  database again.
- `setwhom()`: its documentation no longer says that `reload=True`
  downloads the database; it parses the files the cache holds, and
  downloads only what it lacks, as `reload=False` does.
- downloads: a download gives up after 30 s without a connection or 300 s
  without data, instead of waiting for ever; a file is written aside, under
  a name of its own, then renamed, so that a write cut short leaves no
  truncated copy in the cache and two downloads of the same file at once do
  not write into each other;
  when a provider cannot be reached and a copy is stored, the warning says
  so at the default verbosity, with the date of that copy.
- errors: a source that changed its format stops the parsing with an error
  naming the database, the file and pandas' own words ("columns expected but
  not found: ['deaths']"), instead of a generic message; a failed download
  is no longer reported as a format change.
- CI: a weekly `live` job runs `tests/test_sources.py` in live mode
  (`PYVOA_SOURCES_LIVE=1`), every database read from its provider against
  an independent read of the same files, so that a provider changing its
  format is seen before a user meets it; the `network` job checks the
  archive.
- CI: a weekly `audit` job runs pip-audit on the dependencies of pyvoa,
  resolved to their newest releases, against the published vulnerabilities.
- catalogue: every descriptor declares its `disease`, its `provider` and the
  `licence` of its data, and `pf.listwhom(detailed=True)` returns them with the availability
  of each database (archive and live, archive only, live only), from the descriptors
  alone, with no network; `pf.setwhom()` recalls them in the summary it
  prints, unless the verbosity is 0. The README table gains the disease and the period
  of the archived data, and a note on the temporal resolution of each
  source; `tests/test_readme.py` checks the disease, the provider and the
  licence against the descriptors.
- tests: `tests/test_sources.py` now says what its comparisons covered --
  per database, the indicators and the period compared, how many date totals
  and last values were checked and the largest relative gap, the rows left
  out on purpose or giving no place, and the records given twice that
  `keeplast` gathered -- as JSON to the file `PYVOA_SOURCES_REPORT` names and
  as a table in the summary of the weekly network job, which keeps the JSON.
- where: a subdivision given by its code now selects it -- '91' as 'Essonne',
  '2a' or '2A' as 'Corse-du-Sud', 'PT.LI' as 'Lisboa' -- where the selection
  used to come back empty. In a database of subregions a code is read as a
  subregion's ('11' is the Aude, not Île-de-France); in a database of regions,
  as a region's. A region named in lower case ('lisboa') no longer brings an
  empty "Portugal continental" with it.
- charts: location names are cut at 25 characters by default instead of 20
  (`maxlettersdisplayed`), so that every French department, US state or
  Spanish province shows whole ("Alpes-de-Haute-Provence").
- names: a location is named as its geography writes it -- "Bouches-du-Rhône",
  "Meißen", "Bosnia and Herzegovina" -- instead of title-cased ("Bouches-Du-Rhône",
  "Meissen", "Bosnia And Herzegovina"); some 270 names change, those the
  geography gives in capitals (Greece's) excepted. A name in `where` is
  still matched whatever its case; code that compares the names `get()`
  returns with a title-cased string needs updating.
- sumall + normalize: the rate of a group leaves out, from its count as from
  its population, the locations whose population is unknown; their counts
  went into the sum alone (jhu-usa's territories raised the national rate by
  0.56%).
- groupings: every grouping stands for its members on 1 January 2021, in
  the middle of the COVID-19 years most databases cover. Nine were read from
  web pages and gave their state when archived: ECOWAS lacked Mali and
  Niger and was misread (Burkina Faso and duplicates from another table),
  the EAC had the DR Congo and Somalia, CEN-SAD lacked four members. They
  are now written in the code, like the seven others; for another date,
  give the countries in `where`.
- places: what a database leaves out is said. Rows that give no location are
  left out with a warning giving their share (1.4 % of `sciensano`'s cases,
  about 3 % of `minciencia`'s, part of `ebolardc`'s), so that a sum over the
  locations is known to fall short of the national figure; identifiers that
  match no location of the geography (national totals among regions, cruise
  ships) are listed with `set_verbose_mode(2)`.
- places: thirteen country names that pycountry's fuzzy search used to
  guess (rightly), from the sources, the list of the world's countries and
  the groupings' pages, now resolve through common aliases; `where`
  keeps reading 'Micronesia' as the UN M49 subregion. Common English names
  that `where` refused ('Turkey', 'Ivory Coast', 'Burma', 'East Timor',
  'DR Congo'…) or guessed ('Holland', 'Vatican') resolve too, and 'Kosovo',
  which ISO 3166 does not list and which was read as Serbia, is refused
  with an explanation.
- errors: a variable the database, or the table passed as `input`, does not
  hold gives a `PyvoaError` naming the closest one there is, instead of a
  bare `KeyError` from pandas.
- examples: the frame printed after Fig. 4, in `paper_examples.py` and
  `PaperExamples.ipynb`, is read with the keywords of the histogram, without
  `what='daily'`: its column is `cur_hosp normalize:pop1M`, as in the paper.

## 1.0.0 — 2026-11-05
Three months and 489 commits since 0.5.0 (2026-08-06 to 2026-11-05), in short:

- data sources: `measles-usa` and `ebolardc` come in, `sentinellesIRA` and
  `risklayer` go out for licence reasons (23 databases, each one's licence in
  the README); `pf.setlive(True)` reads the providers' files instead of the
  frozen Zenodo copies; new keys in the database descriptions; Kosovo is
  left out, and France counts its overseas territories in `owid`, `europa` and
  `mpoxgh`, without inflating its rates.
- parsing: day-first dates are read right in `govcy` and `dgs`, locations
  that were lost are matched again (`rki`, `minciencia` and four more), and
  `tests/test_sources.py` checks every database against its files.
- maps and charts: matplotlib maps are drawn in Eckert IV and both backends
  use OpenStreetMap tiles; `show_values` writes the values on the map; many
  bokeh fixes, to the map proportions, the date slider, the colours and
  `savefig()`.
- behaviour changes: whole location names from `get()`, `'tot_cases smooth7'`
  with a space, the death count as default `which`, `setwhom(reload=False)`
  without parsing, and `pip install pyvoa` brings matplotlib and bokeh, making
  `pyvoa-full` unnecessary.
- packaging: Python 3.13 and 3.14, tested lower bounds for every dependency,
  `pyvoa/js/` back in the wheel, and the API documentation published online.

The details follow.

Data sources:

- new databases: `measles-usa`, the US measles cases of the JHU tracking team,
  and `ebolardc`, the 2026 Ebola outbreak in the DR Congo by health zone.
  `ebolardc` is read from its provider only, the INSP asking to be consulted
  before any republication, which a mirror would be.
- removed: `sentinellesIRA` and `risklayer`, whose data are not licensed for
  redistribution. 23 databases are shipped; the README gives each one's
  licence, set by its provider.
- live mode: `pf.setlive(True)` reads the upstream files instead of the frozen
  Zenodo copies (now record 23601685), `pf.getlive()` tells which is in use.
- new keys in the database descriptions: `names` (csv with no header line),
  `splitwhere` (composite locations), `cumulative` and `fillmissing` (sources
  reporting increments), `dateformat` (day-first dates), `merge` with the
  column key `intensive` (locations folded into their country), and
  `archiveonly` (datasets read from the archive in live mode too); the last
  two are described below.
- `sumeau` is read from Odissé, where Santé publique France publishes it
  now: its data.gouv.fr file, which pyvoa's live mode read, stopped at the
  second week of 2026. The archive is a new Zenodo record (23822170), up to
  October 2026.
- `govcy` reads the current file of the Cypriot portal, to 14 April 2022
  instead of 13 January: the one it read had been replaced. The Ministry of
  Health has revised the deaths upwards since January 2021 (730 instead of
  672 on 13 January 2022); the archive is a new Zenodo version (23838249).
- Kosovo is left out of every database, as the UN does not recognise it; `jhu`
  used to add it into Serbia.

Parsing:

- fix: dates were read month-first in the day-first `govcy` and `dgs`; `govcy`
  now takes the source's own running totals.
- fix: locations were lost on the way, and are now matched: 22 German
  Landkreise named like the city they surround (`rki`, 6 % of the cases), 140
  Chilean comunas whose codes were truncated upstream (`minciencia`), and
  naming mismatches in `covid19india`, `escovid19data`, `dgs` and `moh`.
  `tests/test_sources.py` compares every database with a direct read of its
  files.
- fix: locations a source reports but its geometry lacks (Curaçao, the US
  territories, Lakshadweep, …) keep their counts and are simply not drawn.

Maps and charts:

- matplotlib maps are drawn on an equal-area projection, Eckert IV;
  `projection='mercator'` brings Web Mercator back, `listprojection()` lists
  both. Bokeh stays in Mercator.
- maps use OpenStreetMap tiles by default, on both backends; `positron` and
  `stamen` are withdrawn, so `listtile()` gives `['openstreet', 'esri']`.
  `esri` is Esri's World Street Map on both backends (bokeh drew its satellite
  imagery), and both credit their tiles with one short line in the bottom
  right corner of the map: bokeh credited none, and matplotlib's two-line Esri
  credit ran over the pink note.
- new keywords: `pyvoalogo` (the logo is no longer stamped unasked),
  `return_pltaxis` and `maxcountrydisplayed`; `maxlettersdisplayed` defaults
  to 20. Locations missing from the parsed database are shown in pink.
- `map(typeofmap='show_values')` writes each location's value on the map,
  plainly between 0.001 and 999 (`570`, `0.0123`) and in scientific notation
  otherwise (`5.49×10⁷`), under matplotlib and bokeh alike;
  `typeofmap` takes a list to combine it, as in `['dense', 'show_values']`.
- fix: bokeh maps were squashed by their colour bar; they keep their
  proportions now, and are framed like matplotlib's, pink locations included.
- fix: `listtile()` and `listprojection()` raise a `PyvoaError` when no
  backend is set, and a backend named by `MPLBACKEND`, such as Agg, is no
  longer switched to TkAgg at the first matplotlib chart.
- fix: `savefig()` saved the previous bokeh figure instead of the last one.
- fix: a bokeh histogram or pie chart with `dateslider` opened on the wrong
  date, and mixed its bars up once the slider moved; with the slider, a pie
  chart gathers the other locations into 'SumOthers' as it does without. The
  title follows the slider, and the colour bar of a map labels its ticks
  legibly at every date.
- the date slider covers the histogram by value too, which took
  `dateslider=True` and binned every date together. A location keeps its
  colour in every histogram and pie chart, from one date to another and with
  or without the slider, and 'SumOthers' is white.
- fix: two bokeh charts with a date slider in one notebook shared a single
  Play timer, so that pausing one stopped the other.
- a pie chart gathers into 'SumOthers' every location under 2 % of the
  total, on both backends and with or without the date slider: the names
  (bokeh) and percentages (matplotlib) of the thin slices were written over
  one another, as for the small countries of `where='Western Europe'`. The
  locations at zero no longer leave an empty 'SumOthers' slice, which wrote
  a lone 0.0 % on the chart.

Behaviour changes:

- `get()` returns location names whole; they are cut in chart labels only.
- a variable read with an option is named `'tot_cases smooth7'`, with a space,
  like `'tot_cases daily'`; it was `'tot_casessmooth7'`.
- the default `which` is the death count when the database has one, otherwise
  its first cumulative variable.
- `setwhom()` on the current database redoes what `reload` asks instead of
  doing nothing, and `reload=False` really reads the pickles back without
  parsing (`owid` in 0.6 s instead of 9.4 s).
- `listwhom(detailed=True)` no longer lists the variables: see `listwhich()`.
- `plot()` refuses `dateslider`, which it ignored.
- `saveoutput()` writes `pyvoa_out.*` by default, instead of `pycoa.ut.*`.
- `pf.set_verbose_mode()` and `pf.get_verbose_mode()` are front methods again.
- `sumeau`'s `ratio` is now `ratio54`, the national indicator of the 54
  stations, which starts in February 2024; `ratio12`, the indicator of the
  12 historic stations, from August 2022, is new and the default `which`.
- `get()` carries a value forward, never back: before a series starts there
  is no value, where it used to take the first one (`sumeau`'s `ratio54` read
  as a constant over the 18 months before its first measurement), and a day
  missing inside a series takes the last value before it, not the next.
  `daily`, `weekly` and `smooth7` follow. A location without any value of
  a variable has none on any day, where it used to read 0 (`spf`'s overseas
  collectivities, reported in the tests alone, had 0 hospital stays).
- a week number (`2022-S31`) is dated on its own Monday, not on the Monday
  after (`sumeau`, the weekly tests of `spf`).
- `pip install pyvoa` brings the matplotlib and bokeh backends with it;
  `pyvoa-full`, which only added them, is no longer needed.
- `pf.getversion()`, and the welcome banner, name the exact pyvoa that runs,
  in the format of `git describe --tags --always --dirty`: `v0.5.0` for a
  release, `v0.5.0-g512aefe` for a copy installed from GitHub with
  `pip install git+https://…` (the commit pip recorded), `v0.5.0-484-g512aefe`
  for a clone of the repository, with `-dirty` when it holds local changes.
  It returned `0.5.0`, without the `v`, whatever was installed. SUPPORT.md and
  every issue form now ask for it, and so do the new forms of the Discussions
  categories (Q&A, Ideas, General, Show and tell).

Packaging and documentation:

- Python 3.13 and 3.14 are supported and tested.
- fix: on Windows, `import pyvoa.front` failed with `KeyError: 1`. The
  database descriptions, the bokeh callbacks and a scraped page were read in
  the locale's encoding, cp1252 there, instead of utf-8, and a description
  that failed to read stopped the import instead of being set aside.
- fix: a script whose output went to a file or a pipe on Windows could see a
  `UnicodeEncodeError` in place of a `PyvoaError`, when the message held a
  character cp1252 lacks (an emoji, a Greek or Japanese name). Such a
  character is now printed as `?`, and the error is the one raised.
- every dependency has a lower bound, tested by a `minimum` CI job (pandas
  2.1.1, geopandas 1.0, shapely 2.0.2, numpy 1.26); `beautifulsoup4` replaces
  `bs4`.
- fix: matplotlib maps on an OpenStreetMap basemap, the default, failed with
  "AxesImage.set() got an unexpected keyword argument 'headers'" when
  contextily was older than 1.7, as it can be in an Anaconda installation.
  contextily 1.7 is now the declared minimum.
- fix: with pycountry older than 23.12.7, the `jhu` database failed to parse,
  since those releases do not know Türkiye, the name JHU uses. pycountry
  23.12.7 is now the declared minimum.
- fix: an error page served by a busy server (a 429 or a 503 of Zenodo) was
  cached as if it were the data, and in archive mode never downloaded again.
  It is now refused, and the download fails with a `PyvoaError`.
- fix: the nine regions of England (North East, London, …) were missing from
  the United Kingdom's geography, every English district falling under
  "England": the ONS lookup of districts to regions had moved, and its error
  message was read in its place. It is read at its new address, and archived
  in the Zenodo record 23599920.
- fix: every bokeh time series (`plot()`) failed with "Cannot setitem on a
  Categorical with a new category (#FFFFFF)" since the white of 'SumOthers'
  came in, `where` being a Categorical.
- fix: a bokeh map with `typeofmap='show_values'` and the date slider failed
  with "cannot reindex on an axis with duplicate labels"; its labels give the
  last date, the one the map opens on.
- fix: `map(input=...)` of a GeoDataFrame of one's own failed with an
  `AttributeError` when no database was loaded, although its docstring
  offers it; the docstring now says the table needs a `geometry` column.
- fix: under bokeh, `savefig()` named its file for the rest of the session
  (through `output_file()`), so that in a script the next chart shown was
  written over the one saved.
- fix: `plot(typeofplot='compare')` of a table of one's own (`input=`)
  failed with "'AllVisu' object has no attribute 'granularity'": it read the
  granularity of a database, for a fallback no granularity ever triggered.
- the axes of the bokeh `compare` and `versus` plots are written in the ×10
  notation of the other time series (4×10²), no longer as 4.00e+2.
- fix: `where` was ignored for a table of one's own (`input=`): every
  location came back, and `option='sumall'` added them all up. The table is
  now cut to the locations asked for, compared regardless of case, and a
  name it lacks raises a `PyvoaError` that lists those it has.
- pandas' `mode.chained_assignment` option is set under pandas 2 only:
  pandas 3.1 warns at each use (Pandas4Warning), and pandas 4 removes it,
  which would make `import pyvoa` fail.
- fix: `option='sumall'` repaired the geometry of every row of the database
  before joining those of the last date: `minciencia` ran out of memory
  (over 8 GB) and `owid` took about two minutes. Only the last date is
  repaired now: 1.1 GB and 30 s for `minciencia`, under a second for `owid`.
- fix: `option='normalize:pop…'` left 518 of the 519 health zones of
  `ebolardc` empty: the parser upper-cases the codes, the INRB geography
  keeps them mixed-case. They are now compared regardless of case. The
  locations asked for that have no population are named in a warning,
  rather than left silently empty, and a database whose geography has no
  population at all (`dpc`, `rki`, …) says so in plain words.
- fix: `hist(typeofhist='value')` under matplotlib failed when every
  location had the same value (one location under `sumall`, or only
  zeros); it draws two bins from 0 to that value, as bokeh does. A pie
  chart of negative values, or of values all zero, raises a `PyvoaError`
  saying so on both backends: matplotlib failed, bokeh drew a wrong pie.
- the District of Columbia has a population (2020 census, 689,545) in the
  geography of the United States, so that `normalize` covers it.
- France in `owid`, `europa` and `mpoxgh` now counts its overseas
  territories (Guadeloupe, Martinique, French Guiana, Réunion, Mayotte,
  French Polynesia), and the United Kingdom Jersey and Guernsey, as `jhu`
  already did: a new `merge` key of the database description folds them in.
  `owid` and `mpoxgh` used to add French Guiana and French Polynesia alone,
  summing every column, so that France's rates per inhabitant were inflated.
  Each part's running totals are carried over the days it does not report
  before they are summed, rates per inhabitant (`intensive` columns) are
  averaged weighted by population, and `normalize` divides by the population
  of the whole. Jersey and Guernsey get a population (2021 censuses).
- removed: the seaborn backend, which `listvis()` no longer offered;
  matplotlib and bokeh draw every chart.
- fix: `option='sumall'` counts a location with no value on a date with its
  last one, so that a histogram of the sum no longer drops it.
- the Zenodo archives of `mpoxgh`, `dpc` and `moh` are refreshed from their
  live sources: mpox data now run to 2026-04-30 (from 2023-10-19), Italian
  data to 2025-01-08 (from 2023-10-25), Malaysian cases and intensive care
  to 2025-05-31 (from 2023-10-28; deaths and vaccination, whose upstream
  files were renamed, stay as they were).
- live mode reads `phe`, `minciencia` and two datasets of `moh` from their
  archive, whose live sources are gone, with a warning saying why, rather
  than failing to parse them; a new `archiveonly` key of the database
  description gives the reason.
- fix: `option=['sumall', 'normalize:…']` handed out the raw sum under the
  normalised name (142 M cases "per million" for the European Union): the
  normalised column came out twice, as `_x` and `_y`, and went unread.
- every chart, of each backend, is drawn and written to a file by the
  offline test suite, its tiles alone stubbed out, so that a new release of
  matplotlib, bokeh, contextily or pandas that breaks one fails in CI.
- fix: live mode read the geographic references upstream as well, where
  several have moved or changed shape: on an empty cache, every world
  database failed to load (the UN M49 table of Wikipedia no longer parses),
  and so did the geographies of Chile, India and Malaysia. Live mode now
  applies to the data files of the databases alone; the geography is read
  from the archive in both modes.
- fix: the wheel of 0.5.0 left out `pyvoa/js/`, so that a bokeh chart raised
  `FileNotFoundError` on an installed copy; the callbacks are shipped again.
- the API documentation is published at <https://pyvoa.github.io/pyvoa/>,
  the bokeh callbacks of `pyvoa/js/` included.
- the bokeh callbacks of `pyvoa/js/` are run in node by the test suite, and
  checked against the Python they mirror; the `dev` extra brings node with
  `nodejs-wheel-binaries`, and bokeh, so that CI runs the bokeh tests too.
- `GeoCountry` converts region and subregion codes to names and back.
- a welcome banner is printed when `pyvoa.front` is imported. In a notebook its icon is a
  small image, which no monospace font can tear apart.
- a new example reads the Insee death records into a DataFrame and plots them
  through `input=`: `PyvoaFront-withINSEE.ipynb` and
  `examples/pyfiles/insee_deaths.py`.

## 0.5.0 — 2026-08-06
Eight months and 236 commits since 0.4.2 (2025-12-12 to 2026-08-06), in two
strands: the data and visualisation work that occupied most of the period, and
the publication-readiness push of the last few days. A handful of names
changed, so this is not a drop-in upgrade from 0.4.2 — see the renames below.

Data sources and caching:

- eleven database descriptions were added, taking the catalogue from 12 to 23:
  `covid19india`, `covidtracking`, `dgs`, `dpc`, `escovid19data`, `jpnmhlw`,
  `minciencia`, `moh`, `phe`, `risklayer` and `rki`. `listwhom()` now answers
  in alphabetical order.
- the databases read from the project's own Zenodo deposits rather than from
  the original upstream sites, which had grown unreliable. The downloader
  identifies itself as wget, and a file under 1000 characters is treated as a
  failed download and fetched again.
- the download cache moved out of the system temporary directory to
  `~/.cache/pyvoa.data_<user>`, so it survives a reboot.
- `html5lib` became a mandatory dependency.

Geography:

- `where` is forced to a string internally, so numeric département or state
  codes no longer have to be cast at the call site.
- fix: USA subregions gained a three-character `code_region`; the ESP subregion
  naming was homogenised on `Coruña, A`; DEU data is cast to geopandas;
  Belgium's mixture of NaN and None in the geo data no longer breaks a lookup.
- fix: Canada, Chile, Greece and Norway could be drawn individually but not
  under `sumall`, an invalid-geometry problem worked around with `buffer(0)`.
  Portugal needed a different CRS.
- fix: the `europa` database declared its geography as `EUR` while its data is
  world-wide; it is described as `WLD` now.

Visualisation:

- `setvisu()` is now `setvis()`, and `get_echoinfo()` moved to the front module.
- the axis-type option is now `scale` (`linear` or `log`), and it applies to
  both the matplotlib and the bokeh backends.
- the bokeh callbacks left the Python sources for `pyvoa/js/`: slider, rollover
  and animation are now three JavaScript files.
- location labels are truncated to a common length, decided in one place, with
  a `dicodisplayloc` keyword to override the displayed name.
- fix: a long list of plotting defects — log scales on histograms and on the
  yearly plot, missing histogram axis labels, the date slider, autozoom for
  maps with few points, country borders, 10⁸ tick notation on bokeh maps,
  colour maps that disagreed between the two backends, `savefig`, and the size
  and placement of the logo.

Data handling:

- fix: cumulative series were reworked throughout — the cumulative sum is taken
  after the missing values are filled, the first `tot_*` variable is selected
  by default, and several databases carried a cumulation they should not have.
- fix: the non-negative filter broke against newer pandas and numpy.
- a pandas or geopandas frame can be plotted through `input=` without calling
  `setwhom()` first, and a session can move between the two in either
  direction.

Errors, warnings and verbosity:

- `PyvoaError` is a real `Exception` subclass and is raised everywhere, instead
  of being called as a bare statement. It is the single exception type of the
  library; the former `PyvoaTypeError`, `PyvoaKeyError`, `PyvoaDbError`,
  `PyvoaWhereError`, `PyvoaLookupError`, `PyvoaConnectionError` and
  `PyvoaNotManagedError` names are gone.
- fix: a missing `import shutil` made every error raise `UnboundLocalError`
  instead of `PyvoaError` when running outside a terminal (script, cron, CI).
- fix: an unknown database name passed to `setwhom()` is reported as a
  `PyvoaError` rather than a `KeyError` from the JSON parser.
- fix: `return_nonan_dates_pandas` trims the leading all-NaN dates.
- `pyvoa/error.py` is gone: the error and warning helpers live in `tools.py`,
  which is also where the geometry helper `wgs84_to_web_mercator` moved, so
  both backends share one copy.
- Warnings are quiet at verbosity 1, and the noise that external modules print
  when a French map archive or a datetime column is read is swallowed below
  verbosity 2. This entry used to say that `set_verbose_mode()` was exposed on
  the front module as well. It was, on `main`, from `36e0768` (February 2026)
  until `5b127de` cleared the lint findings hours before the tag: the name was
  only ever imported into `front.py`, never used there, so ruff reported it as
  an unused import and removed it. No released version shipped it, and the
  claim was written four days after the removal. It is true again from the next
  release; see the 1.0.0 entry.

Packaging, tests and process:

- packaging moved to PEP 621: `setup.py` is deleted, `pyproject.toml` reads the
  version from `pyvoa/__version__.py`, and `import pyvoa` exposes
  `pyvoa.__version__` without pulling in the heavy dependencies.
- minimum Python is now 3.10; 3.10, 3.11 and 3.12 are tested.
- a pytest suite that never touches the network by default: any test needing an
  upstream server is marked `@pytest.mark.network` and deselected.
- continuous integration on GitHub Actions: lint, the test matrix, and a weekly
  job for the network tests.
- `ruff check .` is clean and enforced by CI.
- community files for citation and contribution: `AUTHORS`, `CITATION.cff`,
  `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md` and the issue forms.
- `__pycache__` is no longer tracked.

## 0.4.2 — 2025-12-12
- a re-release for pip: the version string and the help text, nothing else.

## 0.4.1 — 2025-12-12
- cosmetic: the project logo is the PNG one, and the JPEG `pyvoa_logo2.jpg` is
  dropped from the package data.

## 0.4.0 — 2025-12-12
Five months and 359 commits (2025-07-08 to 2025-12-12). The release settles the
vocabulary of the front-end API and finishes the visualisation layer inherited
from PyCoA, so nearly every rename a 0.3.x user has to know about is here.

- Most of the work consisted of adding decorators to the classes.
- Jupyter is not mandatory to use pyvoa; it can be used from a console.
- each database is described by a JSON file.
- each visualisation backend has a class of its own.
- renamed on the front, with no compatibility aliases: `setvisu()` is
  `setvis()` (by way of a short-lived `setgraphics()`), `listvisu()` is
  `listvis()`, `getrawdb()` is `getdatabase()`, `listbypop()` is `listpop()`,
  `listtiles()` is `listtile()`, `listmapoption()` is `listmap()`,
  `listchartkargskeys()` is `listargument()`, and `getvisukwargs()` is
  `getkwargsvisu()`. `setdisplay()`, `getdisplay()` and `setoptvis()` are gone.
  `getvis()`, `listchart()`, `listargumentvalue()` and `getdbmetadata()` are
  new.
- renamed among the chart options: `bylocation` is `location`, `byvalue` is
  `value`, `menulocation` is `compare`, `bypop` is `pop`. `typeofmap` is new.
- `setbatch()` renders without opening a window, on every backend.
- a date slider for the bokeh maps, histograms and pie charts, with a play
  button.
- an external pandas or geopandas frame can be passed as `input=` and charted
  without loading a database at all, and the figure or map object can be
  retrieved rather than only displayed.
- a `help()` function in English, using ANSI codes instead of colorama, and a
  welcome message on import.
- matplotlib, seaborn and bokeh are detected at import, so a missing backend is
  reported instead of raising. The seaborn backend caught up with the others
  (yearly plot, legends, `savefig`, watermark, use from a terminal), and a
  folium map was added and then withdrawn from the advertised list before the
  tag.
- titles, legends, axis labels, logo and watermark were harmonised across the
  backends, and the plot title carries the database name and the date.
- fix: `bypop` was broken outright; `nonneg` is no longer applied by default;
  `sumall`, the cumulative sums, the empty-data cases and the map bounds under
  the date slider were each fixed several times over.
- fix: geography — the FRA description left an obsolete URL for the cached
  copy, France's overseas collectivities joined the dense geometry, GRC got a
  working URL, `europa` and `govcy` entered `geo.py`, and the mpox database
  lost an invalid `XKX` iso3.
- the JHU database is back, the `empty` placeholder is gone, and the Olympics
  database was removed for not being a virus database.
- the surviving `pycoa` references became `pyvoa`, and `pyvoa.fr` became
  `pyvoa.org`.

## 0.3.1 — 2025-07-08
First full release on PyPI. No git tag was ever pushed for it; the release was
prepared in `05b3f0c`.

- cosmetic changes, and docstrings.
- the docstrings were written across the whole code base with LLM assistance.
- Google Colab is detected and handled.
- the front-end input handling was refactored, and the error messages with it.
  `PyvoaError` no longer calls `sys.exit()`, so a caller can catch it and carry
  on.
- the error banner adapts to the terminal size, and to there being no terminal.

## 0.3.0 — 2025-03-26
- the whole former PyCoA software is imported into pyvoa.
- matplotlib is added as a graphical output, next to bokeh.
- the import landed in a single commit — 24 files, about 5100 lines — bringing
  the bokeh, matplotlib and seaborn visualisers, the geo module and the JSON
  database descriptions.
- bokeh is detected rather than assumed, and the data path the import brought
  with it was corrected.

## 0.2.2 — 2025-03-19
- nothing new: a re-release, after pip trouble with the previous one.

## 0.2.1 — 2025-03-19
- the package is structured for pip.
- the data files can be accessed now; see `test1.py`.
- no git tag was pushed for this one either.

## 0.2.0 — 2024-12-19
Adds the `geo` module and a Python example. This changelog starts here.

## 0.1.0 — 2024-12-19
First import, skeleton only: the project structure and a first upload to PyPI.

---

## Before pyvoa — CoCoA and PyCoA, 2020 to 2023

pyvoa is the third name of one continuous project, and version 0.3.0 above is
the import of the code base it had already accumulated. The lineage:

| | name | dates | repository |
|---|---|---|---|
| 1 | **CoCoA** — Covid Collaborative Analysis | 2020-04-29 to 2020-11-26 | <https://github.com/tjbtjbtjb/CoCoA> (public, archived) |
| 2 | **PyCoA** — Python Covid Analysis | 2020-11-18 to 2023 | <https://github.com/coa-project/pycoa> (private), until 2025-03-24 |
| 3 | **pyvoa** — Python Virus Open Analysis | since 2023 | a branch of the PyCoA repository, then <https://github.com/pyvoa/pyvoa>, opened in 2024-12 and holding the code from 2025-03 |

### CoCoA, April to November 2020

Started during the Covid Hackathon of April 2020 by Tristan Beau, Julien
Browaeys and Olivier Dadoun. 266 commits, tags `v0.1` (May 2020), `v0.2` and
`v0.3` (June 2020), and a `1.0` announced in the README while the code still
called itself `pre1.0`.

- the aim was already the one pyvoa states today: simplified, unified access to
  Covid databases for people who are not data specialists — pupils, students,
  science journalists, and scientists outside the field — with raw data, time
  series and maps a few lines of code away.
- bokeh output from `v0.2`, in May 2020; worldometers support in July.
- three modules of that first design are still in pyvoa under the same names:
  `geo.py`, which arrived in July 2020 already carrying `GeoManager` and the
  standardisation of location names, and `tools.py`, renamed from `verb.py` in
  November 2020. A third, `error.py`, survived until 0.5.0 folded it into
  `tools.py`.
- in November 2020 the project was renamed and moved; the CoCoA README has
  pointed at the new home ever since.

### PyCoA, November 2020 to 2023, and pyvoa in its repository until March 2025

The repository is private, so the history below is summarised from PyCoA's own
`Release_notes.md` and from its log — the authoritative record, and not public.

1924 commits on the main line — Olivier Dadoun (about 1350), Tristan Beau
(about 470), Noam Boulze (77), Alexander Martínez Méndez and Julien Browaeys.
2021 was the busiest year, at 822 commits.

- **v1.0, November 2020** — first official release: the worldwide JHU database.
- **v2.0, February 2021** — major release. More than one database at last:
  OWID worldwide, JHU-USA, and SPF and OpenCovid19 for France. A `GeoCountry`
  class for local geography, an automatic cache, and a wide rework of the
  graphical output, the data processing and the front end.
- **v2.01 and v2.02, March 2021** — local databases for the USA
  (Covidtracking), Italy (dpc) and India (covid19india). A pandas dataframe
  became the standard output; pie charts and the date slider arrived; Windows
  and SPF fixes.
- **v2.10, October 2021** — national databases for ESP, DEU, BEL, GBR and PRT,
  the Obépine and opencovid19national French sets, map labels for the bokeh
  maps, a `rapport` class, `export` and `merger`, and `sumall` over lists of
  lists.
- **v2.11** — decorators and kwargs uniformised across the front, date plots
  over several variables and locations, `vline` and `hline` modes, the GRC and
  CYP databases, geopandas output.
- **v2.20, March 2022** — population figures for the USA and France and
  normalisation by population, yearly and spiral plots, a choice between dense
  and standard geometry for ESP, FRA and USA, the Insee, Risklayer, Europa,
  Greece and Cyprus databases, and the bokeh figure handed back to the caller.
- **v2.21, September 2022** — the `condensed` map label for USA and FRA, and
  repairs to databases that had changed shape upstream. Tagged for FdS 2022.
- **v2.22, November 2023** — the database parsing split into a `dbparser`
  class, so that one file describes a database; `setwhom(reload=True)` reading
  a pickled cache; OWID replacing JHU as the default database.

After v2.22 the work went on untagged for 311 more commits. In 2023 the project
was renamed pyvoa, and developed in a branch of the PyCoA repository:

- matplotlib and seaborn backends joined bokeh in May 2024, and the front end
  was pulled apart from the visualisation classes — batch output separated from
  graphical output, `bypop` moved out of `allvisu`, `front.py` rewritten.
- an Olympics medal dataset was carried for a while as an experiment. pyvoa
  dropped it in 0.4.0, on the grounds that it is not a virus database.
- in February and March 2025 pyvoa left the PyCoA repository for a repository
  of its own, and the code took the name: `src` became `pyvoa`, the JSON
  descriptions became `pyvoa-data`, `Coa` became `Pyvoa` throughout, and the
  covid-specific vocabulary was taken out of the code. The last PyCoA commit is
  dated 2025-03-24, and pyvoa 0.3.0 was tagged two days later.

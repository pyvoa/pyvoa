# Supplementary Material S1: the JSON descriptor of a data resource

For R4.5, R6.3 and R6.4. pyvoa describes each data resource (a *database* in the code and below) by one JSON file, its descriptor, shipped in `pyvoa/data/`: adding a resource needs no Python code in most cases. This supplement gives a complete descriptor, that of `measles-usa`, a source of measles counts by county, as pyvoa ships it, then every key the parser reads, the order in which its rules apply, how a descriptor is validated, and the limits of the mechanism. It is section 6 of `CONTRIBUTING.md` in the repository, *The JSON descriptor*.

A database is one JSON file in `pyvoa/data/`, named after its key. The
descriptor of `measles-usa`, a source of increments by county that pyvoa sums
into cumulative counts by state, shows most of what one needs:

```json
{
  "disease": "measles",
  "licence": "CC BY 4.0",
  "provider": "Johns Hopkins University Measles Tracking Team",
  "header": "Laboratory-confirmed measles cases in the United States, by state, from the Johns Hopkins University Measles Tracking Team. The upstream counts are county-level increments reported on the day of the update, see https://github.com/CSSEGISandData/measles_data",
  "geoinfo": {
    "granularity": "subregion",
    "iso3": "USA",
    "locationmode": "name"
  },
  "datasets": [
    {
      "urldata": "https://zenodo.org/records/23165146/files/measles_county_all_updates.csv?content",
      "urlparent": "https://raw.githubusercontent.com/CSSEGISandData/measles_data/main/measles_county_all_updates.csv",
      "urlmaster": "https://github.com/CSSEGISandData/measles_data",
      "separator": ",",
      "splitwhere": {
        "separator": ",",
        "keep": -1
      },
      "columns": [
        {
          "name": "where",
          "alias": "location_name"
        },
        {
          "name": "date"
        },
        {
          "name": "tot_cases",
          "alias": "value",
          "description": "Cumulative number of laboratory-confirmed measles cases, summed by pyvoa from the increments reported by the counties of the state",
          "fillmissing": true,
          "cumulative": true
        }
      ]
    }
  ]
}
```

The keys below are all those the parser reads; **bold** ones are required.
`tests/test_readme.py` checks that every key a shipped descriptor uses is
listed here.

**Top level**

| Key | Meaning | Example |
|---|---|---|
| **`geoinfo`** | the geography, below | |
| **`datasets`** | the files, a list of objects, below | |
| `disease` | the disease, as the README states it (required of a shipped database) | `"mpox"` |
| `licence` | the provider's licence of the data, word for word as in the README (required of a shipped database) | `"CC BY-NC 4.0"` (`imed`) |
| `provider` | who publishes the data, word for word as in the README (required of a shipped database) | `"Santé publique France"` (`spf`) |
| `header` | a description, kept as the database's | |
| `replace` | `{"source value": "new value"}`, applied to the whole table; `"np.nan"` blanks a value | a place renamed (`covid19india`) |
| `merge` | `{"FRA": ["GLP", "MTQ", ...]}`: places the source lists apart, folded into their country; running totals are carried over the country's dates, counts summed, `intensive` columns averaged weighted by population | `owid`, `europa`, `mpoxgh` |

**`geoinfo`**

| Key | Meaning |
|---|---|
| **`granularity`** | `country`, `region` or `subregion`: the level of the places |
| **`iso3`** | the geography: `WLD` for the world, or the country whose regions or subregions are given |
| **`locationmode`** | `code` (ISO 3166 or official codes) or `name`: how the source designates places |

**A dataset** (one file; a database may have several, joined on date and place)

| Key | Meaning | Example |
|---|---|---|
| **`urldata`** | the file read by default: its Zenodo mirror. A url elsewhere has no mirror, and is read live whatever the mode | `ebolardc` |
| **`columns`** | the columns to keep, below | |
| `urlparent` | the provider's file, read in live mode (required of a shipped database) | |
| `urlmaster` | the provider's page, for the reader; never fetched | |
| `archiveonly` | why the provider's file is gone: in live mode the archive is read instead, with a warning | `phe` |
| `separator` | the field separator; `;` by default | `","` |
| `decimal` | the decimal separator; `.` by default | `","` (`spf`) |
| `na_values` | strings that mean "no value" | `["ND", "NA"]` (`ebolardc`) |
| `names` | the column names of a file shipped **without** a header line | `ebolardc` |
| `cast` | `{"column": "dtype"}` for columns pandas would misread | `sciensano` |
| `dateformat` | a `strftime` pattern; without it, dates are read with pandas' `mixed` format, month first when ambiguous, so a day-first source needs it | `"%d/%m/%Y"` (`govcy`) |
| `drop` | `{"column": ["prefix", ...]}`: rows whose value starts with one of the prefixes, or that have none, are left out | `{"iso3": ["WWW", "XKX"]}` (`europa`) |
| `selections` | `{"column": value}`: only the rows with that value are kept | `{"cl_age90": 0}` (`spf`) |
| `keeplast` | a list of columns, possibly empty: rows sharing place, date and these columns are **one record given twice**, gathered, each column keeping the last value given | `["Region"]` (`europa`) |
| `splitwhere` | `{"separator": ",", "keep": -1}`: keeps one part of a composite place name; the rows that then share date and place are summed | `"Gaines, Texas"` → `"Texas"` |
| `namedata` | for a **wide** file, whose columns are dates: the name of the values once melted to long form; a long file must not carry it | `jhu` |
| `var_name` | with `namedata`, for a wide file whose columns are **places** and rows dates | `rki`, `jpnmhlw` |
| `renamedata` | with `namedata`, the pyvoa name to give the values instead | `rki` |
| `descriptiondata` | with `namedata`, what the values are, as `pf.getwhichinfo()` gives it: a wide file has no column to carry a `description` | `jhu` |
| `dropcolumns` | with `namedata`, columns removed before the melt | `imed` |

**A column**

| Key | Meaning |
|---|---|
| **`name`** | the pyvoa name; `where` and `date` are required among the columns, and a running total is named `tot_...` or `total_...` |
| `alias` | the source's column name, when it differs |
| `description` | what the variable is, as `pf.getwhichinfo()` gives it: the provider's definition, cumulative or not, the unit, the date a value is attached to (report, publication, specimen, death) and the scope (in hospital only, …) |
| `cumulative` | `true` for a source of increments: pyvoa sums them into a running total, per place |
| `fillmissing` | `true` with `cumulative` for a source that lists a place only on the days it has new counts: a day it skips has none, so it counts as zero and the running total carries on |
| `intensive` | `true` for a rate per inhabitant: averaged, weighted by population, where places are merged, instead of summed |

**Order of the rules.** For each dataset, the parser:

1. reads the file (`separator`, `decimal`, `na_values`, `names`, `cast`);
2. filters and cleans the rows: `drop`, `selections` and `keeplast`, which
   use the source's column names, then `replace`;
3. renames the aliased columns, then applies `splitwhere` and `merge`;
4. melts a wide file and reads the dates (`dateformat`);
5. sums the rows that share date and place.

The datasets are then joined, the missing days inserted (`fillmissing`) and
the increments summed into running totals (`cumulative`).

**Validation.** At startup, pyvoa checks that each descriptor is valid JSON
and has the required keys; otherwise `pf.setwhom()` raises an error naming
the problem. It checks neither the keys it does not know nor the types of
the values: a misspelt optional key is ignored. For the databases shipped, a
test fails on any key this guide does not list. If a source no longer matches its descriptor (a column renamed
or gone), parsing stops with an error naming the file and the column. Every
week, `tests/test_sources.py` compares each database with its archived and
live files, so that a change of format upstream is caught within a week.

**Limits.** A descriptor handles delimited text files that can be downloaded
directly. Anything else (authentication, paginated API, nested JSON, HTML
page, spreadsheet, or a computation between columns) needs Python code in
`pyvoa/jsondb_parser.py`.

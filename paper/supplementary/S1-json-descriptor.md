# Supplementary Material S1: the JSON descriptor of a data resource

pyvoa describes each data resource (a *database* in the code and below) by one JSON file, its descriptor, shipped in `pyvoa/data/`: adding a resource needs no Python code in most cases. This supplement gives a complete descriptor, that of `measles-usa` as pyvoa ships it, then every key the parser reads, the order in which its rules apply, how a descriptor is validated, and the limits of the mechanism. It is section 6 of `CONTRIBUTING.md` in the repository, *The JSON descriptor*, written here by `paper/descriptor.py`; a test fails when the two differ.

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
| `fillmissing` | `true` with `cumulative` for a sparse source: the days it skips count as zero, so that the sum does not stop at the first gap |
| `intensive` | `true` for a rate per inhabitant: averaged, weighted by population, where places are merged, instead of summed |

**Order of the rules.** For each dataset the parser reads the file
(`separator`, `decimal`, `na_values`, `names`, `cast`, the aliased columns
only), then applies `drop`, `selections`, `keeplast`, `replace`, the
renaming of the aliases, `splitwhere` and `merge`, melts a wide file, reads
the dates (`dateformat`), and sums the rows that share date and place. The
datasets are then joined, the missing days inserted (`fillmissing`) and the
increments cumulated (`cumulative`). Rules on source columns (`drop`,
`selections`, `keeplast`) use the source's names, before the renaming.

**Validation.** When pyvoa starts, each descriptor is checked for the
required keys above. One that fails, or is not valid JSON, is marked
invalid: `pf.setwhom()` on it raises an error naming the first missing key,
or the JSON error. A source that no longer matches its descriptor (a column
renamed or gone) stops the parsing with an error naming the file and the
column. `tests/test_sources.py` compares every shipped database, as parsed,
with an independent reading of its files, weekly and twice: on the archived
files, and on the providers' files as live mode reads them, so that an
upstream change of format is seen within a week.

**Limits.** A descriptor covers delimited text files reachable by a plain
download. A source behind an authentication, a paginated API, nested JSON,
an HTML page or a spreadsheet, or one that needs a computation between
columns, needs Python code in `pyvoa/jsondb_parser.py`.

# Handoff — pyvoa publication readiness

Context brief for an agent session run at the root of https://github.com/pyvoa/pyvoa.
Goal: bring the repository to the state expected by a software-paper review.
Target journal: **SoftwareX** (Elsevier, ISSN 2352-7110), article type *Original
Software Publication*. Guide for authors:
https://www.elsevier.com/journals/softwarex/23527110/guide-for-authors

This file lists **what is still to study or decide**, and nothing else up front.
What has landed is in `CHANGELOG.md` and `git log`; how the code and the CI work
is in `CLAUDE.local.md`, machine-local and deliberately not checked in. The
decisions already taken, the notes for whoever edits the manuscript, and the
history of the repository are at the end.

**Status, 2026-11-05.** **pyvoa 1.0.0 is released** (2026-11-05): on PyPI, on
Zenodo (version DOI `10.5281/zenodo.23976534`, concept `10.5281/zenodo.21829901`),
and archived by Software Heritage (`swh:1:rel:42f9b1f51e9c5da2eef3f5d048a3e3995cfe854f`);
`pyvoa-full` 0.2.0, its last release, is out and `pyvoa/pyvoa_full` is archived.
The rest of this paragraph dates from 2026-10-30. CI is green — `lint`, `test` on Python 3.10 to 3.14,
`os` (macOS and Windows), `minimum`, `paper` and `docs` on every push; `network`
(newest and oldest dependencies) and `conda` (Windows, Anaconda `defaults` and
`conda-forge`) on the Monday cron and on demand. The suite is at 523 passed, 98
deselected (network, 69 of them in `tests/test_sources.py`, which compares every
database with a direct read of its files); `ruff check` is clean. v0.5.0 was the release before (Zenodo `21829902`, Software Heritage
`swh:1:rel:75b64eb789cc495c7543d058fbf660f7d3d0f527`). The API documentation is published at
<https://pyvoa.github.io/pyvoa/>. Archived data are read from Zenodo record
`23601685`, and every geographic file pyvoa reads is in it. Two backends draw
the charts, matplotlib and bokeh: seaborn was removed on 2026-10-27.
`examples/pyfiles/stress_test.py` runs about 1 170 cases on every database
(1169 ok, 0 refused, 0 error on 2026-10-28; without figures and the
`sources` section, 1124 ok on 2026-10-30) and compares each archive with
its live source; its notebook twin, `PyvoaFrontStressTest.ipynb`, takes every
case added to it. The repository is linked to an Overleaf project for the
writing of the paper (2026-10-30): pull from GitHub in Overleaf before editing
there, and expect its pushes on `main`.

## Still open, at a glance

| # | Open item | Blocking? |
|---|---|---|
| 1 | Manuscript: §4 adoption evidence, highlights and graphical abstract; at submission, the funder in Editorial Manager. It describes 1.0.0 since 2026-11-05. | submission |
| 2 | Merging locations through `replace` sums raw dates as they are; none shipped is shown to suffer from it. The `merge` key (world databases, 2026-10-27) does it properly: running totals carried, rates averaged by population. | no |
| 3 | `ebolardc` has no public mirror until the INSP agrees to one (a private backup exists, Zenodo 23671225); the Ebola figure is pinned by `when='01/10/2026'` meanwhile. | no |
| 4 | Retiring `pyvoa-full`: done on 2026-11-05 (PyPI 0.2.0, GitHub archived; pyvoa.org no longer mentions it). To drop from this table. | no |
| 5 | Populations missing for normalize: 12 territories world-wide (worldometers), none with data; five US territories. Set aside: the 9 geographies with no population at all (IND, PRT, ITA, ESP, CHL, MYS, GBR, DEU, BEL). Done on 2026-10-27: the District of Columbia, Jersey and Guernsey. | no |
| 6 | pyvoa.org, by hand in WordPress: Olivier Dadoun is to update the figures there, after the fill fix (`7884d57`) and the regenerated paper figures (`d750399`, with the new Fig. 6). | no |
| 7 | A use case of pyvoa for data.europa.eu ("Tell us your story", https://data.europa.eu/en/impact-studies/tell-us-your-story): pyvoa as a whole rather than one database (23 databases, the Zenodo archives, live mode), giving the URL of a reused dataset; to draft, then submit by its form. Use cases there are chosen by the portal's team. Found on 2026-10-31 while looking for reuse pages beyond data.gouv.fr: elsewhere only data.gov.cy has a showcase form (Cyprus, submitted on 2026-10-31), and the other providers publish on GitHub or on portals without one. | no |
| 8 | Cyprus showcase: *pyvoa — Cyprus COVID-19 data in two lines of Python*, submitted to data.gov.cy on 2026-10-31. Check every day whether it is published, on https://www.data.gov.cy/en/showcases and https://www.data.gov.cy/el/efarmoges-0 (search the page for "pyvoa"); any answer would go to contact@pyvoa.org. Not there on 2026-10-31. Checked every day at 09:23 by the systemd user timer `vitrine-chypre.timer` (script `~/cernbox/Config/bin/vitrine-chypre`): once the showcase appears it mails contact@pyvoa.org and disables itself; state in `~/.local/state/vitrine-chypre/` (`derniere-verification`, then `publiee`). Close this item when that mail arrives. | no |

---

## 1. The manuscript

All in `paper/main.tex`, as `\attn` / `\attnpar` annotations unless stated:

- **§4 adoption evidence** — third-party uses of pyvoa, still to document.
  The data.gouv.fr reuse is cited under *Uptake so far* (`datagouv_pyvoa`,
  `c68e6a1`) as the authors' own page, not as adoption. Its view count, 5 452
  on 2026-10-09 and 5 778 on 2026-10-30 from the data.gouv.fr API, must be
  read again before submission ("over 5 000" in the text still holds).
  **Search for third-party citations, 2026-10-30: none found.**
  - OpenAlex: "pyvoa" returns only our own Zenodo deposits, and the pyvoa
    concept DOI (10.5281/zenodo.21829901) has 0 citations; "pycoa" returns
    homonyms only.
  - DataCite: our 96 DOIs, 0 citations in all.
  - HAL: nothing for "pycoa" or "pyvoa".
  - GitHub: no third-party code imports `pycoa` or `pyvoa`; `pyvoa/pyvoa` has
    0 stars and 0 forks.
  - Web: institutional or our own pages only (MODCOV19, UFR de physique of
    Université Paris Cité, Sorbonne Université, the Hackathon COVID forum,
    data.gouv.fr, the IN2P3 GitLab wiki). A 2021 thread of the Bokeh forum
    names PyCoA only in Olivier Dadoun's reply; the dashboard it is about
    does not use it.
  - Google Scholar has no API: search "PyCoA" there by hand.
  - [mxrtinez/pycoa-book](https://github.com/mxrtinez/pycoa-book), a "PyCoa
    Jupyter Book" of teaching notebooks published in June 2024, is **not**
    third-party use: Alexander Martínez Méndez contributed to PyCoA during
    his internship (listed in `CONTRIBUTORS.md`; confirmed by the authors on
    2026-10-31).
  So far §4 can only rest on the authors' own material: teaching figures
  (course titles, levels, yearly numbers of students) are still to supply.
- **The release described is 1.0.0** (2026-11-05): rows C1, C2, S1 and S2,
  the history sentence, `pyvoa_github` and `CITATION.cff` carry its DOI and
  SWHID. A later release before submission means updating them again
  (`CONTRIBUTING.md` §9).
- **Highlights and a graphical abstract** — both *encouraged*, both drafted (highlights in `paper/highlights.txt`),
  both submitted as separate files. Highlights: 3 to 5 bullets, at most 85
  characters each, in a file named with "highlights". Graphical abstract:
  531 x 1328 px (h x w) or proportionally larger, readable at 5 x 13 cm.
  Graphical abstract: `paper/figures/graphical_abstract.{tiff,png,pdf}`
  (2656 x 1062 px), in the schema's Work Sans and colours. It is produced, like
  the other figures: edit `paper/figures/graphical_abstract.html`, then run
  `paper/figures/make_graphical_abstract.sh` (headless Chrome, and Pillow for
  the TIFF), and commit the three images with their source. The font is in
  `paper/figures/fonts/`, with its SIL Open Font License.
  Elsevier asks for an AI-use disclosure on images made with AI tools.
- **At submission, the funder in Editorial Manager.** The funding statement
  is written (*Acknowledgements*, in the guide's imposed form "Funding: This
  work was supported by … [grant number …]", with the wording the funder
  requires: the IdEx « Université Paris Cité 2022 », the « Investissements
  d'avenir » programme, ANR-18-IDEX-0001, and the Institut Covid-19 Ad
  Memoriam; its last sentence is the funders' role the guide asks for). The
  same sentence is in `AUTHORS`, the README and `.zenodo.json`, which also
  carries the grant under `grants`. Left to do, in the submission form only:
  enter the funder in Editorial Manager (Funder Registry: Agence Nationale de
  la Recherche, ANR-18-IDEX-0001). The `\attnpar` that said so was taken out
  of the manuscript on 2026-10-30.

## 2. Merging locations: a merge sums the raw dates as they are

`replace` maps several raw locations onto one, and the parser sums the rows
sharing `(date, where)`. That is right when every location reports every day
(`jhu` provinces, `jhu-usa` and `measles-usa` counties, `dpc`, `moh`,
`covid19india`, `dgs`, `minciencia`, the age classes of `sciensano` and `spf`),
wrong for cumulative or stock series reported on different days. The case that
showed it, Serbia and Kosovo in `europa` (325 common dates only), is moot now
Kosovo is left out; no shipped merge has been shown to suffer from it, and
`europa`'s sums of regions are the one not checked. Every column is summed,
rates included, but no shipped merge sums a rate since the `GUF`/`PYF` merge of
`owid` went (see the decisions).

One source defect goes through the same sum: `owid` ships East Timor twice on
1014 dates and the Faroe Islands on 394. The rows are half empty, so the sum is
harmless except for `total_gdp_per_capita` of East Timor, which comes out
doubled (13 140.2 for 6 570.1).

**Options.** (1) A real merge in the parser: carry each raw location's last
value forward over the union of their dates before summing, sum only counts and
running totals, and mark the other columns in the JSON (an `"intensive": true`
column key, say) to give them a value that is not a sum. Increments
(`cumulative: true`) are summed as they are. It touches every existing merge:
run `pytest -m network tests/test_sources.py` afterwards. (2) Leave things as
they are.

## 3. The Ebola mirror

`ebolardc` is read from its provider only (*live only* in the README): its
`urldata` is the INRB/UMIE GitHub file, and the parser reads any dataset whose
`urldata` is not on Zenodo in live mode, whatever `setlive()` says. The reason
is the data's terms. The repository's MIT `LICENSE.md` covers its code; the
sitrep extracts pyvoa reads carry their own, in
`data/insp_sitrep/metadata.yaml`: *"reuse with attribution to INSP and citation
of the specific report number and date. Confirm distribution terms with INSP
before external republication."* (contact given: pierre.akilimali@insp.cd).

Zenodo record 23165598 (owner account 1008528) was such a republication;
pyvoa no longer reads it, and it has been closed to the public (embargoed,
files no longer served) on 2026-10-07. It is kept as a **private backup**
since 2026-10-26: titled and described like the other data records
(`ebolardc — Ebola data for the Democratic Republic of the Congo (mirror for
pyvoa)`), INSP and INRB-UMIE as creators, the INSP's terms as its rights
instead of MIT, in the `pyvoa` community, and a new version **23671225** with
the nine `insp_sitrep__*.csv` of build `build-2026-10-24-9993f90` (data from
2026-05-14 to 2026-10-21). Its files stay restricted, under an embargo until
2099-12-31 — an anonymous download answers 403, so nothing is redistributed;
pyvoa cannot read it either. A new snapshot is a new version with the same
access, checked after publishing: an embargo that ends opens the files by
itself. With the INSP's written agreement the files can be opened and the
record read as a mirror, under the INSP's terms.
Meanwhile the Ebola listing of the manuscript carries `when='01/10/2026'`, so
that Fig. 5 does not follow the latest report; it would still change if the
provider revised past reports, or withdrew them. INRB/UMIE's own deposit (10.5281/zenodo.21223302, cited
as `bdbv2026`) is also labelled MIT; that is theirs to settle.

## 4. Retiring `pyvoa-full`

Done on 2026-11-05, with pyvoa 1.0.0, the first release depending on
matplotlib and bokeh:

1. **PyPI.** `pyvoa-full` 0.2.0 is published: it depends on `pyvoa>=1.0.0`
   alone, its summary and README say to install pyvoa instead, its status is
   *7 - Inactive*. The project is kept, not deleted: a deletion cannot be
   undone, breaks every install pinning `pyvoa-full`, and frees the name.
2. **GitHub.** `pyvoa/pyvoa_full` is archived (tag `v0.2.0`, CI green on
   Python 3.10 to 3.14 and at the floors, against pyvoa 1.0.0 from PyPI), its
   description pointing to pyvoa. The local clones `~/cernbox/Git/pyvoa_full`
   and `~/Git/pyvoa_full`, and the two `pyvoa-full` ones of a repository that
   no longer exists on GitHub, are stale.

3. **pyvoa.org.** Nothing left: checked on 2026-11-05, neither the home page
   (WordPress page 218, modified 2026-10-23) nor any page or post found by the
   site's search mentions `pyvoa_full` or `pyvoa-full` any more.

---

## Notes for whoever edits the manuscript

- **The figures are produced, not drawn.** `examples/pyfiles/paper_examples.py`
  writes them into `paper/figures/` (`make figures`); run `--check` first.
  `schema_PYVOA_vertical.pdf` is the exception, a drawing supplied by the
  authors.
- **The documentation's landing page shows PNG copies of three of them**:
  `docs/_static/img/fig2_timeseries_weu.png`, `fig3_map_g20.png` and
  `architecture.png` (the schema), with the paper's listings beside them in
  `docs/index.rst`. Nothing regenerates them: when a figure or a listing
  changes, render the PDF again (`pdftocairo -png -singlefile -scale-to-x 1700
  -scale-to-y -1`, 1500 for the schema) and align the listing and the
  captions. They had drifted until 2026-10-11 (`376c486`).
- **No room left: 6 figures of 6, 3 985 words of 4 000** (2026-10-30, after
  Fig. 6, the wastewater comparison of §4). A new figure means removing one;
  a sentence added means one taken out — `test_paper.py` fails beyond 4000.
  Fig. 6 is example 6 of `paper_examples.py`, whose code the text describes
  without a listing; the `\attnpar` under it holds the caveats (weekly
  resolution, the producer's two-sided smoothing, the 8 February 2023 spike).
- **Layout.** Submit the single-column `preprint,12pt,a4paper` of the
  SoftwareX template; Elsevier typesets the two-column version itself. The
  limit that binds is the 4000 words of sections 1-5, which the guide puts
  before the page count (`paper/README.md`).
- **The metadata tables come from the template.** Renumbering them moves the row
  `tests/test_paper.py` reads for the dependency check (C6).
- **elsarticle and latexmk may be missing**: build the class from CTAN with
  `tex elsarticle.ins` into `~/texmf/tex/latex/elsarticle/`; the Makefile falls
  back to three `pdflatex` passes.
- **`CITATION.cff`'s commented `preferred-citation` title must equal the
  manuscript's** — the test enforces it.
- **Word count.** The guide's PDF renders digits as U+FFFD (read its limits as
  images), and the counted region ends at the string `CRediT`.
- **Every database count in the text must equal `pyvoa/data/`**
  (`test_paper.py`); `\attn` / `\attnpar` contents are not searched.

## Decisions already taken — do not re-open

- **The manuscript word limit is 4000, not 3000**, and keywords number 1 to 7;
  `tests/test_paper.py` asserts both.
- **Dependencies carry lower bounds only**; the `minimum` job proves every floor.
- **matplotlib and bokeh are dependencies of `pyvoa`** (2026-10-19): a plain
  `pip install pyvoa` draws, and `pyvoa-full`, which only added those two, is
  retired. This settles the other way the question of moving `contextily`
  out to `pyvoa-full`, considered on 2026-10-08. seaborn and folium stay
  optional backends.
- **The geolocation example stays out of the manuscript** (2026-10-30):
  example 5 of `paper_examples.py` (section 6 of `PaperExamples.ipynb`) checks
  the claims of §2.1 and §4 on `pyvoa.geo` and is not a listing. Its four
  unrelated API calls are not the two-line query of the other listings, it
  does not show a use outside epidemiology, Figs. 2-5 already exercise the
  layer, and the manuscript has no room left. If a reviewer asks for proof of
  that use, add a short reconciliation of a non-epidemiological table instead.
- **`ruff format` is deliberately not run**; contributors match the surrounding
  style (`CONTRIBUTING.md` §5).
- **No `PULL_REQUEST_TEMPLATE.md`** — the checklist stays in `CONTRIBUTING.md` §4.
- **`CHANGELOG.md` does not follow Keep a Changelog** (`CONTRIBUTING.md` §4.7).
- **The changelog lists user-visible changes only**, grouped by theme as in
  the 0.5.0 entry. The manuscript, metadata, tests, lint and internal
  refactors stay out, and so do fixes of regressions no release shipped. The
  *Unreleased* entry was cut from about 400 lines to 76 on that basis on
  2026-10-09 (`d81e0e6`); a new entry is a line or two, not a paragraph.
- **`requirements.txt` is kept**: mybinder.org builds from it.
- **The test suite draws on matplotlib's Agg backend** (2026-10-11,
  `ea7c6a9`), set in `tests/conftest.py`: run from a terminal with a display,
  the two plots of `test_front.py` opened windows the run waited on. Do not
  call `setbatch()` in a test instead: it sets the `front` singleton for the
  rest of the session, with no way back. `matplotlib.use("Agg")` alone did not
  hold: `visu_matplotlib()` switched to TkAgg outside a notebook at every
  chart. Since 2026-10-13 (`90030bb`) it leaves alone a backend named by
  `MPLBACKEND`, which `conftest.py` sets as well, and a test guards it. A
  script drawing on Agg is no longer switched either. `visu_seaborn()` still
  forces TkAgg, but only under `vis='seaborn'`, which is parked.
- **The workflows use the Node 24 majors of the GitHub actions** (2026-10-11,
  `2706e27`): `checkout` and `setup-python` v7, `upload-artifact` v7,
  `upload-pages-artifact` and `deploy-pages` v5. GitHub forces Node 20 actions
  onto Node 24 with a warning. The one warning left, `punycode` (DEP0040) in
  the `github pages` job, comes from `deploy-pages@v5.0.1` itself and goes
  away with its next release.
- **`SUPPORT.md` and `bug_report.yml` say "about two dozen" databases**; the
  exact count lives in the README's table.
- **A database archive is refreshed by a new version of its Zenodo record**
  (2026-10-27), when the `sources` section of `stress_test.py` finds its live
  source over a month ahead: the new version holds the source files only (the
  PyCoA-era `.pkl` and `PyCoa-DF.csv` stay in the version before, which the
  description says), a file whose upstream is gone is carried over unchanged,
  the *Collected* date and the description follow, and the `urldata` of the
  JSON moves to the new record id. `tests/test_sources.py` is run on the
  database afterwards.
- **A live source known gone is marked `archiveonly` in its dataset**
  (2026-10-27), with the reason: live mode then reads the archive and warns,
  instead of failing to parse; the README marks such a database *archive
  only*, which `tests/test_readme.py` checks.
- **Overseas territories are merged into France, Jersey and Guernsey into
  the United Kingdom, in the world databases** (2026-10-27; it replaces the
  decision of 2026-10-08 that dropped French Guiana and French Polynesia).
  `jhu` already did it at the source; `owid`, `europa` and `mpoxgh` do it
  through the `merge` key (see `CLAUDE.local.md`), which carries running
  totals over the days a part does not report and averages the rates by
  population. Checked on 2026-10-27: every other country unchanged in all
  three databases; the merged totals equal the sum of the parts' last values
  (owid's France +177 428 cases: French Guiana and French Polynesia, dropped
  before); no new fall in a running total; owid's France at 39.60 M cases on
  2023-03-09 against JHU's 39.87 M (38.5 M for the metropolis alone). The
  merged rates are weighted by worldometers' populations, while owid's
  per-million figures divide by its own (64.3 M for metropolitan France):
  `normalize` and owid's rates differ by a few per cent for that reason, for
  every country. Normalised, France counts 69.29 M inhabitants, the United
  Kingdom 70.10 M.
- **Kosovo is left out of every database**, its independence not being
  recognised by the United Nations (2026-10-08). `owid` drops `OWID_KOS` (by
  the `OWID_` prefix), `europa` and `mpoxgh` drop `XKX`, `jhu` drops the
  `Kosovo` row, which used to be added into Serbia. The world borders file has
  no Kosovo polygon, its `SRB` polygon takes the territory in, so a map
  paints it with Serbia's value; the population pyvoa gives Serbia
  (6 641 964) excludes Kosovo, as the data now do.
- **`option='sumall'` on rates is set aside, not for the paper** (2026-10-08).
  It adds rates up (`total_cases_per_million` of France and Germany is
  summed), and its own branch for `cur_idx_`/`cur_tx_` names returns one
  location's value rather than a mean (0.14 for France 0.33 and Germany 0.14).
  A fix needs to know which columns are rates: the `"intensive"` column key of
  item 2 would serve both.
- **The Zenodo 0.5.0 record (`21829902`) stays as it is** (2026-10-08), though
  it differs from `CITATION.cff` and `.zenodo.json`: shorter affiliations
  (`Université Paris Cité` for Beau and Browaeys, `Centre National de la
  Recherche Scientifique` for Dadoun), 6 keywords instead of 8, `continues` and
  `isDocumentedBy` pointing at `https://pyvoa.org` instead of the pycoa
  repository and the Pages site, and the sdist alone without the wheel.
  `.zenodo.json` is right, so the next release is the first consistent deposit.
- **The IdEx award is a structured `grants` entry of `.zenodo.json`**,
  `00rbzpz17::ANR-18-IDEX-0001` (2026-10-08): the ROR id of the ANR, then the
  award number. Zenodo's awards vocabulary holds it (`/api/awards/` answers
  "Université de Paris", funder Agence Nationale de la Recherche), and the
  GitHub release reads `.zenodo.json` through Zenodo's legacy schema, whose
  `load_funding` takes `funder::award` and keeps a ROR id as it is
  (`zenodo-rdm`, `site/zenodo_rdm/legacy/deserializers/metadata.py`). The
  funder DOI form `10.13039/501100001665::...` would be mapped to the same ROR
  id. No manual step: the next release carries it. The free-text `notes`
  stay, for the Institut Covid-19 Ad Memoriam, which has no award id.
- **The generative-AI declaration is written** (2026-10-08), in the two places
  Elsevier's current policy asks for. The use in the software goes in §2.3 of
  the manuscript (`sec:history`): docstrings of 0.3.1 drafted with GitHub
  Copilot and Claude; in 2026, Claude through Claude Code for finalising and
  debugging the code and preparing the publication (metadata, PyPI,
  consistency checks). The use in the manuscript goes in the section
  "Declaration of generative AI and AI-assisted technologies in the manuscript
  preparation process" — the title Elsevier now uses — placed after the
  acknowledgements, just before the references: Claude for consistency checks
  and editing, ChatGPT for the English phrasing. Recheck Elsevier's page at
  submission; its wording has changed three times.
- **Zenodo creators linked to a ROR entry keep the ROR's name** (2026-10-09):
  `measles-usa` stays "Johns Hopkins University" rather than its Measles
  Tracking Team, `sumeau` "Santé Publique France" with the capital *P* —
  renaming them would put the displayed name at odds with the identifier.
- **Dates of the Zenodo data records follow DataCite** (2026-10-09): the
  *publication date* is the deposit date of the version; the first and last
  dates in the data go in a single `dates` entry of type *Collected*. The
  download date (2023-10-31 on the 2023–2024 versions) was dropped.
- **pyvoa dates from 2023** (2026-10-08): the project took the name in 2023
  and was developed in a branch of the pycoa repository until March 2025, when
  it moved to a repository of its own and the code took the name. The
  manuscript (§2.3), `AUTHORS`, `CITATION.cff` and the CHANGELOG say so alike;
  the "some 1900 commits" of PyCoA stay, unverifiable by a third party since
  the pycoa repository is private.
- **One funding sentence everywhere** (2026-10-08) — the manuscript, `AUTHORS`,
  the README and `.zenodo.json`: "This work was supported by the IdEx
  « Université Paris Cité 2022 », funded by the French State under the
  « Investissements d'avenir » programme [grant number ANR-18-IDEX-0001]; and by
  the « Institut Covid-19 Ad Memoriam » of Université Paris Cité." It is the
  journal's form (`Funding: ... [grant number ...]`) and carries every mention
  the funder requires, the « Investissements d'avenir » one included, which was
  missing before. The manuscript adds that the funders had no role in the
  design, the writing or the decision to submit, as the guide asks.
  `test_funding_acknowledgement_is_present` checks the fragments.
- **The issue forms are checked on GitHub, and the bug form's example answers
  are timeless** (2026-10-08): `pyvoa X.Y.Z`, `Python X.Y.Z` and
  `YYYY-MM-DD`, so that no release has to update them. The bug form also asks
  whether the problem shows with the archived or the live data
  (`pf.getlive()`, `pf.setlive()`), as SUPPORT.md's third check does.
- **`tile='openstreet'` is the default** of both backends; matplotlib sends a
  pyvoa User-Agent, without which OpenStreetMap serves a blocked image. Bokeh
  fetches the tiles over https from `tile.openstreetmap.org` (2026-10-13,
  `552a488`): plain http is blocked in a notebook served over https (Colab),
  and OSM no longer recommends the `a/b/c` subdomains. A plain bokeh map had
  lost its tiles on 2026-10-10 (`2de0629` inverted the `'dense'` test when
  `typeofmap` became a list); no release shipped that.
- **A map is framed on every location, pink ones included, on both backends**
  (2026-10-13, `552a488`). Bokeh used to measure the extent on the locations
  with data only, so `ebolardc` zoomed on the north-east of the DRC. The bokeh
  plot frame (`frame_width`/`frame_height`, not the canvas, which the colour
  bar and the notes below eat into) keeps the proportions of the extent: short
  side 350 px, long side held at 800 px when it would pass it (Malaysia,
  800 × 266). The aspect still differs from matplotlib's, by design: Mercator
  there, Eckert IV here, which stretches north–south about 1.4 at the equator.
- **`show_values` writes a label plainly between 0.001 and 999**, in
  scientific notation otherwise (2026-10-13, `426ecde`), judged on the value
  rounded to three significant figures, so 999.6 is `1.00×10³`. A location
  without a geometry of its own (`owid`'s continents) gets no label
  (`632908f`): its empty point made the matplotlib map fail. Labels overlap on
  a world map, in Europe and West Africa; not addressed.
- **matplotlib maps are equal-area (Eckert IV) by default; bokeh stays Web
  Mercator**, its tiles existing in that projection only. An equal-area bokeh
  map would have no basemap: set aside on 2026-10-07.
- **`LICENSE` keeps its name**, although the SoftwareX template asks for a
  `Licence.txt` and the guide for authors for a `LICENSE.txt`: GitHub, the
  package metadata and `CITATION.cff` all go by `LICENSE` (2026-10-08).
- **The package stays in a flat layout (`pyvoa/` at the root), not under
  `src/`**, although the guide for authors asks for "source code in a
  repo/src directory": both layouts are standard for the PyPA and PyPI alike,
  numpy, pandas, scipy and matplotlib are flat, and CI tests the installed
  package (2026-10-08).
- **The Bulk archive keeps its reference files as they are**, those whose
  licence is restricted or unknown included (worldometers, worlddata.info, the
  WHO/Europe gateway, meteochile, the socrata USA geometry,
  johan/world.geo.json, the Belgian *arrondissements*, the Spanish provinces,
  the Malaysian states): the description of record 23212632 states each
  file's licence (2026-10-08). Revisiting one means a new Zenodo version,
  hence a new record id in `tools.get_local_from_url`.
- **The geography reads nothing outside the archive, in either mode**
  (2026-10-23). Live mode applies to the data files of the databases only;
  `get_local_from_url()` reads the archive unless told `live=True`, which the
  database parser alone does. A geographic file found missing from the Bulk
  is deposited in a new version, never read upstream:
  `test_every_geographic_reference_comes_from_the_archive` fails otherwise.
  A file whose source also carries data that are not ours to redistribute is
  deposited *reduced* to what pyvoa reads, as the DRC health zones are
  (geometry, `nom`, `zscode`, `province`: the INRB geojson embeds INSP, ACLED
  and Flowminder data), and its row in the Bulk table says so.
- **Windows is tested on GitHub's runners, not on Windows 10/11 desktops**
  (2026-10-23): the hosted images are Windows Server only, and the behaviours
  that broke pyvoa there (cp1252, a contextily from conda) do not depend on
  the edition. `os` covers a PyPI install, `conda` an Anaconda or conda-forge
  one.
- **The CI badge follows the pushes only** (`?event=push`, 2026-10-26), so
  that an upstream outage in the Monday `network` or `conda` job does not
  turn it red; a static `platform` badge names Linux, macOS and Windows. The
  `Operating System :: OS Independent` classifier stays.
- **The Japanese geography is credited in the Zenodo record only**, as every
  other file of the Bulk archive is (2026-10-08). `GeoCountry('JPN')` reads
  `dataofjapan/land`'s `japan.geojson`, archived in record 23212632, whose
  description gives the source: 地球地図日本 (Global Map Japan), GSI (国土地理院),
  under the Public Data License 1.0 (compatible with CC BY 4.0), GeoJSON
  conversion by dataofjapan/land. That repository has no licence of its own
  for what it added (English names, ids); not pursued.
- **pyvoa.org is the project's showcase site, the documentation is
  <https://pyvoa.github.io/pyvoa/>**, which pyvoa.org links to with the
  repository. The metadata follow suit: `Homepage` in `pyproject.toml` and the
  `url` of `CITATION.cff`, `codemeta.json` and `schemaorg.jsonld` give
  pyvoa.org; `Documentation` in `pyproject.toml` and `isDocumentedBy` in
  `.zenodo.json` give the Pages site (2026-10-08).
- **The code is cited in Software Heritage as well as on Zenodo**
  (2026-10-08). Software Heritage had only archived the PyPI sdists
  (origin `https://pypi.org/project/pyvoa/`, *synthetic* releases without
  `tests/`, `paper/` or the CI); a "Save code now" of
  `https://github.com/pyvoa/pyvoa` added the git history the same day. The
  annotated tag `v0.5.0` is the release
  `swh:1:rel:75b64eb789cc495c7543d058fbf660f7d3d0f527` (commit `7c16489`),
  cited next to the Zenodo DOIs in row C2 of the code metadata table, in the
  `pyvoa_github` reference, in `CITATION.cff` (`type: swh`) and
  `codemeta.json`; the README carries the Software Heritage badge. The
  guide for authors lists Software Heritage IDs among the accepted
  persistent identifiers for software. The two archives complement each
  other: Zenodo keeps the release as deposited (sdist, metadata, DOIs
  `21829902` for 0.5.0 and concept `21829901`, both already cited) and is
  also the archive of the data; Software Heritage keeps the git history,
  with an identifier computed from the content. **At each release**: request a
  "Save code now" of the GitHub origin once the tag is pushed (a few
  minutes), read the `swh:1:rel:` of the new tag from the snapshot
  (`/api/1/origin/https://github.com/pyvoa/pyvoa/visit/latest/`), and
  update those four places. A lightweight tag would give a `swh:1:rev:`
  instead: tag annotated.

- **Five data.gouv.fr reuses, all ours, all under the organisation
  `pyvoa-python-virus-open-analysis`** (id `5ffc533f00bfcd36835bd37b`;
  *Python Covid Analysis*, slug `python-covid-analysis`, until 2026-10-30,
  when it was renamed *pyvoa — Python Virus Open Analysis*, acronym pyvoa,
  site pyvoa.org, the pyvoa icon as logo, and a new description centred on
  the data.gouv.fr datasets pyvoa reads; the old address redirects) (counted on 2026-10-30, with their views): pyvoa
  (ex-PyCoa), `603c9fb5aee027e6de724e33`, 5 778; *Décès journaliers en
  France depuis 2000*, `6ac90c777cbe1b9e85e73df9`, 408; *Eaux usées, cas et
  hospitalisations COVID-19 en France (2022-2023), vus par pyvoa*,
  `6ae5198fe1b565b480759a81`, published on 2026-10-30 (Fig. 6 of the paper
  and the code of example 6, linked to the SUM'Eau and *Synthèse des
  indicateurs* datasets; it embeds `docs/_static/img/wastewater_spf.png`,
  served by GitHub Pages: do not remove or rename it); and two older PyCoA
  pages this handoff used to leave out, "pycoa" `61c1fe7e3dbb92f35d72805f`,
  3 478, and "Pycoa" `6040b794a41e0978f78840b4` (created 2021-03-04, last
  modified 2024-04-30), 2 827 — 12 491 views in all for the first four. The two old ones
  duplicate the pyvoa page: merging or redirecting them is for the authors
  to decide. They show where pyvoa is used, but they are
  not third-party adoption: §4 of the manuscript cites the pyvoa one as the
  authors' own page, and must keep doing so. `docs/_static/img/map_spf_metropole.png` is the image embedded in
  the pyvoa reuse, served by GitHub Pages: do not remove or rename it.

## History

- **pyvoa 1.0.0, 2026-11-05.** Released by the checklist of
  `CONTRIBUTING.md` §9, rewritten that day (`49861e7`): no GitHub-Zenodo hook
  exists on the repository (0.5.0 was deposited by hand as well), so the
  version DOI was reserved on a Zenodo draft first and written into the
  release commit `c7628f9`, tagged `v1.0.0` (annotated) after the whole CI,
  network and conda jobs included, was green on it. The Zenodo version
  (23976534) carries the sdist and the wheel and, for the first time, the
  metadata of `.zenodo.json` (full affiliations, 8 keywords, the ANR award,
  `isSupplementTo` the tag). Development status *5 - Production/Stable*.
  The manuscript followed (`ae832e2`). The same day `pyvoa-full` 0.2.0 went
  out and `pyvoa/pyvoa_full` was archived (§4).

- **`govcy` brought up to date, 2026-10-31.** Its `urlparent` was the file
  `…Extended - new_247.csv`, still served but replaced on the portal by
  `…new_300.csv`: 91 more days (to 2022-04-14, the Omicron wave). Same 16
  columns, same encoding; dates now zero-padded, which `dateformat` reads.
  On the 676 common dates every column is identical except the deaths,
  revised upwards by the Ministry from 2021-01-09 (+58 on 2022-01-13, 672 to
  730). New Zenodo version **23838249** (v3.0.0, DOI 10.5281/zenodo.23838249)
  with the source file alone (the PyCoA cache and export of v2 dropped);
  `urlmaster` is now the dataset page, `/en/dataset/1070`, the stable
  landmark: the portal renames the file at every upload (`_247`, `_300`), so
  a live read can break again. Done before submitting a showcase of pyvoa to
  data.gov.cy: *pyvoa — Cyprus COVID-19 data in two lines of Python*,
  submitted by the authors through the portal's form on 2026-10-31, contact
  contact@pyvoa.org. Nothing says whether the portal answers: check
  https://www.data.gov.cy/en/showcases for its publication.

- **A data.gouv.fr reuse for SUM'Eau, 2026-10-30.** *Eaux usées, cas et
  hospitalisations COVID-19 en France (2022-2023), vus par pyvoa*
  (`6ae5198fe1b565b480759a81`): Fig. 6 and the code of example 6, its
  results and their caveats, linked to the SUM'Eau and *Synthèse des
  indicateurs* datasets. Odissé shows no reuse for its dataset, so data.gouv.fr
  it is. The same day a search for third-party citations of PyCoA and pyvoa
  found none (§1), and turned up two older PyCoA reuses of ours this handoff
  had left out. The organisation that holds the reuses, *Python Covid
  Analysis*, was renamed *pyvoa — Python Virus Open Analysis* (slug
  `pyvoa-python-virus-open-analysis`, the old one redirects), with the pyvoa
  icon, pyvoa.org and a description centred on the data.gouv.fr datasets
  pyvoa reads, in inclusive writing; the record before the change is not
  kept in the repository.

- **`sumeau` from Odissé, 2026-10-30.** Santé publique France publishes SUM'Eau
  on Odissé now; its data.gouv.fr file, the old `urlparent`, stopped at
  2026-S02. Odissé writes decimal points and lower-case names, which one
  description could not read alongside the old archive (decimal commas), so
  the archive was refreshed: a new version of the `sumeau` record,
  **23822170** (DOI 10.5281/zenodo.23822170, version 2 of 18790380), holds
  the Odissé export of 2026-10-30 (2022-S31 to 2026-S42), and `urldata` and
  `urlparent` now read the same format; 18790381 stays for older releases.
  The new delivery differs from the old one by 0.1 % in median over
  2022-23: Fig. 6 was regenerated, r = 0.85 and 0.91 unchanged, +6 days.
  The docs' PNG of Fig. 2 was regenerated after the fill fix.

- **`get()` carries values forward only, 2026-10-30 (`7884d57`).** It filled
  every series backwards before forwards: the days before a location's first
  value took that value (`sumeau`'s `ratio54` a constant over the 18 months
  before February 2024; 7 Ebola cases counted on 1 October 2026 in three
  zones that reported them later), and a gap took the next value. Present
  since `geopd_builder.py` was created (`209bc0b`, 2025-03-21), in its current
  form since `b9c7556` (2025-12-01). `week_to_date()` dated a week number on
  the Monday after it, which the backward fill nearly cancelled; both were
  fixed together. Checked old code against new on every database: 492 frames
  of `get()` differ only before a series starts or on gaps now filled from
  the past (each changed cell of the plain variants traced to the parsed
  data), the stress test without figures gives 1124 ok before and after, and
  the two data.gouv.fr reuses are unaffected (the map identical, the Insee
  curve 4 deaths in 26 years). Figs. 2, 4, 5 and 6 were regenerated: Figs. 2
  and 4 do not visibly change, Fig. 5's SumOthers goes from 18.0 % to 17.9 %
  (the 7 cases of Alimbongo, Wapinda and Ango, reported after 1 October),
  and Fig. 6's admissions correlate at r = 0.91 at +1 week (0.90 before),
  still +6 days at daily resolution and 4 to 11 days by wave; the note under
  it says so. Fig. 3 is identical and was left alone, as was the PNG of
  Fig. 2 on the documentation's landing page.

- **Overleaf, Fig. 6 and `sumeau`, 2026-10-30.** The repository is linked to
  an Overleaf project; its first push (`3870c81`) reset every file to mode
  100644, which broke ruff's `EXE001` on the example scripts. `EXE` is now
  ignored under `examples/` (`c39fde9`), so later Overleaf pushes cannot break
  the lint job. `sumeau`'s `ratio` (National_54, from February 2024) had no
  overlap with `spfnational` (to June 2023), and example 6 compared cases with
  a back-filled constant: `ratio12` (National_12, the 12 historic stations,
  from August 2022) is new and the default, `ratio` became `ratio54`
  (`6a7a5ba`). Example 6 was rewritten around it (`c43565b`) and is Fig. 6 of
  §4 (`916128c`): the cases move with the wastewater, the hospital admissions
  follow it by about a week (r = 0.90), consistent with Jourdain et al. 2025,
  the network's own paper, now cited. The producer smooths with a two-sided
  LOESS, then since September 2025 a hierarchical GAM; the archive (February
  2026) differs from Odissé (October 2026) by 0.1 % in median over 2022-23.
  The figures are sized on `\linewidth` (`ff4c845`) and the frame under
  Fig. 4 is wrapped at 60 characters (`23723e1`), so the two-column layout
  no longer overflows. The funding note left the manuscript for §1 here
  (`8ce5539`).

- **Map tiles alike on both backends, 2026-10-28.** Olivier Dadoun's
  `0adba12` gave bokeh's `esri` tile Esri's World Street Map, the one
  matplotlib draws through contextily (bokeh drew the satellite imagery).
  `7dbc741` credits the tiles on both backends in one short line, in the
  bottom right corner (`TILE_ATTRIBUTION` in `kwargs_options`): bokeh
  credited none, and contextily's two-line Esri credit ran over the "In
  pink" note of a matplotlib map. Fig. 3 of the paper and its PNG on the
  documentation's landing page were regenerated for the credit alone
  (`247f5da`). The `charts` section of the stress test draws each chart under
  matplotlib then bokeh with the same arguments, maps on every tile included
  (`b1d3ea0`, 24 cases, script and notebook alike).

- **`sumall` with `normalize` handed out the raw sum, fixed on 2026-10-27**: in
  `get_stats` an option that works on the table in place (`sumall`) was merged
  with itself, the normalised column came out twice (`_x`, `_y`), and `front`
  fell back on the raw column: 142 M cases "per million" for the European
  Union, 315 380 now. The stress test's `options` section ends on 12/04/2026,
  the last date every series of `mpoxgh` is not negative and not all zero:
  780 cases, all ok.

- **Data archives refreshed on 2026-10-27**, found by the new `sources`
  section of `stress_test.py` (archive against live, every database):
  `mpoxgh` to 2026-04-30 (record 23698612, from 2023-10-19), `dpc` to
  2025-01-08 (23698613, from 2023-10-25), `moh` cases and intensive care to
  2025-05-31 (23698918; deaths, vaccination and hospital carried over, their
  upstream files renamed). `measles-usa` was 21 days behind, under the 30-day
  flag: it will need the same before long. The 17 other databases had no
  newer live data; `phe`, `minciencia` and two datasets of `moh` are gone
  upstream and now marked `archiveonly`.
- **Olivier Dadoun's commits of 2026-10-27** removed the seaborn backend
  (kept) and made `sumall` carry a location's last value over the dates it
  has none, which fixed the histograms of a sum (kept). Two of them,
  `3a9922b` and `d7197e3`, were made on older copies of `front.py` and
  `geopd_builder.py` and undid the fixes of the days before (nine tests
  failed on CI, and the docs build): `bee93f0` restored them, keeping his
  changes. Pull before editing.

- **`hist()` under matplotlib stopped failing on 2026-10-27** (found by
  `stress_test.py` on `mpoxgh`, 24 cases): a histogram by value of equal values
  is drawn in two bins, as bokeh did; a pie of negative or all-zero values
  raises a `PyvoaError` on both backends, bokeh having drawn a wrong pie.

- **The Bulk archive gained two versions on 2026-10-23.** `23599920` added the
  ONS lookup of English districts to regions, whose `geoportal1-ons` address
  had died: its error message had been read in its place, every English
  district falling under "England". `23601685` added the three files the
  geography still read upstream — the country flags of
  `linssen/country-flag-icons` (MIT), the WorldPop counts of the DRC health
  zones (CC BY 4.0) and those health zones reduced to their geometry (ODbL,
  HDX/DSNIS) — and a sentence on reduced files in the description. Both were
  found by the network job run at the dependency floors, and by tracing every
  download of the geography on an empty cache.

- **GitHub no longer emails pushes, since 2026-10-15.** The push email
  notifications of the repository (*Settings → Email notifications*) stopped
  that day: GitHub retired the feature for every repository ("Email
  notifications for repository push events have been retired", confirmed by
  GitHub support on 2026-10-20). Nothing on our side caused it — git, hooks,
  webhooks, workflows, recipient addresses and push credentials were all ruled
  out — and nothing there will bring it back. GitHub's replacement, a
  workflow on `push` sending mail through an SMTP server of our own, is
  `.github/workflows/push-email.yml` since 2026-10-20: every push on a branch
  or a tag, every deletion of one (an event of its own: a deletion does not
  trigger `push`) and every published release mail `contact@pyvoa.org`, the
  pushes in the layout of the retired emails,
  through OVH's `ssl0.ovh.net` with the repository secrets `SMTP_USERNAME`
  and `SMTP_PASSWORD`. The SMTP login is the full mailbox address, not the
  `NNNN-NNNN-NN/name` login of OVH's web interface. Without the secrets the
  job warns and sends nothing. The branch `test/push-email` holds the empty
  commits of that diagnosis and can be deleted.
- **The data.gouv.fr reuses were updated on 2026-10-09.** The 2021 PyCoa reuse
  became [pyvoa](https://www.data.gouv.fr/reuses/pyvoa-ex-pycoa-python-virus-open-analysis)
  (id `603c9fb5aee027e6de724e33`). The old slug redirects to the new one, and
  the views since 2021 are kept. It got a new text, a matplotlib example drawing
  the map of hospital deaths per 1000 inhabitants in metropolitan France, the
  pyvoa logo and the type `application`. Its eleven PyCoa-era datasets were
  replaced by the six pyvoa reads or illustrates: the five behind `spf`,
  `spfnational` and `sumeau`, and the Insee death records. A second reuse,
  [Décès journaliers en France depuis 2000](https://www.data.gouv.fr/reuses/deces-journaliers-en-france-depuis-2000-vus-par-pyvoa)
  (id `6ac90c777cbe1b9e85e73df9`, type `visualization`), presents
  `examples/notebooks/PyvoaFront-withINSEE.ipynb` and its script twin
  `examples/pyfiles/insee_deaths.py`, whose figure it shows: the one of the
  2026-08-05 Bluesky post, redrawn with matplotlib and its arrows placed by
  code. The Insee resource titled `deces-2026-m09.txt` serves
  `deces-2025-m09.txt`; both examples leave it out by name, to be lifted
  once Insee fixes it.

- **The Zenodo records were brought in line on 2026-10-09**, metadata only, no
  new version: data producers credited (Risklayer was wrong on every `rki`
  version), the three authors with ORCID and affiliation on Bulk and Beau on
  `geo`, `pyvoa.org` as the one DataCurator of the 44 data records, titles of
  the form `<key> — <description> (mirror for pyvoa)`, the period of the data
  as the *Collected* date, three stray drafts deleted. Records read by no code
  were left as they are: the test deposits "PYVOA - GEO 6/7" and `coadata`
  11198165. The three others followed on 2026-10-26: `sentinellesIRA` 18790187
  and `risklayer` 18789238 got the standard title, description, curator and
  *Collected* date, their files still restricted (the databases were withdrawn,
  their data not being licensed for redistribution); `ebolardc` 23165598, see
  §3. How to edit them is in `CLAUDE.local.md`.
- **The journal was JOSS until 2026-08-13**; the repository work carried over,
  only the manuscript format changed.
- **Every tag is an ancestor of `main` again, since 2026-09-12.** Before, `v0.1.0`
  to `v0.3.0` pointed into an orphaned copy of the early history. Two releases,
  **0.2.1 and 0.3.1, were published to PyPI but never tagged**.
- **Commit hashes before 2026-08-05 are stable; later ones are not.** The
  history was rewritten on 2026-09-12 and again on 2026-09-14, to remove the
  agent guidance file and the AI attribution trailers;
  `pyvoa-before-rewrite-20260912.bundle` and `…20260914.bundle`, beside the
  repository, hold the history as it stood. A clone made before 2026-09-14 must
  be re-cloned, not pulled: merging one back is what forced the second rewrite.
- **Commit subjects do not always match what shipped**: the 0.4.0 rename table
  in `CHANGELOG.md` was built by diffing the trees, which caught two subjects
  that described renames that never happened.

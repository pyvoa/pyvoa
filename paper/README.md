# The pyvoa software paper

The manuscript submitted to *SoftwareX* (Elsevier, ISSN 2352-7110), article type
*Original Software Publication*.

    paper/
    ├── README.md          this file
    ├── Makefile           make draft | make final | make figures | make clean
    ├── main.tex           the manuscript
    └── figures/           artwork: architecture.png is drawn, the rest produced

The listings and the examples are not duplicated here. They live where the rest
of the examples live, and the manuscript refers to them:

    examples/notebooks/PaperExamples.ipynb    the four listings, in order
    examples/pyfiles/paper_examples.py        the same, headless, plus --check

`make figures` runs that script; it writes every figure except
`architecture.png` (a drawing, not an output) straight into `figures/`, under
the names the .tex includes. Re-run it after any release, and after any change
to a listing.

## Supplementary material

`supplementary/` holds what the manuscript gives as supplementary material,
written from the repository, never by hand (but for two tables of S3, below):

    make descriptor   S1-json-descriptor.md and .pdf: the JSON descriptor of a
                      data resource, section 6 of CONTRIBUTING.md, with the
                      descriptor of measles-usa as shipped (descriptor.py;
                      the PDF needs pandoc and lualatex, and is not tracked)
    make manifest     S2-archive-manifest.csv and .md: every file a release
                      reads from the Zenodo archive, with its record, DOI and
                      MD5 checksum, from the Zenodo API, and
                      pyvoa/archive.json from the same answers, through
                      scripts/archive_manifest.py, which writes it alone
                      (manifest.py; network; with --md, the Markdown alone,
                      again, from the CSV)
    make agreement    S3-agreement.json, .md and .csv: the agreement of every
                      data resource with its source files, the report of
                      tests/test_sources.py (agreement.py; REPORT=<file> takes
                      a new report, written by the test or by the weekly CI job)
    make geography    S3-geography.json, S3-geography.csv and
                      S3-empty-units.csv: the location identifiers of every
                      resource matched with its geography, the units left
                      without data and the members of the groupings
                      (geography.py; parses every resource), then S3 again
    make performance  S4-performance.json and .md: the time and the memory
                      pyvoa takes, resource by resource, from an empty cache
                      to a map (performance.py; network, about twenty
                      minutes; never touches the user's cache; --md writes
                      the Markdown again from the JSON)
    make tests        S5-tests.json and .md: the tests of the release, from
                      the run of the CI on its commit (RUN=<run id>; the
                      logs need GITHUB_TOKEN, and GitHub deletes them after
                      90 days) and from a checkout of the tag (CHECKOUT=<dir>):
                      outcome of every job, platforms and versions, tests
                      and coverage module by module (tests_report.py; --md
                      writes the Markdown again from the JSON)

Two tables of S3 are kept by hand, each row with its evidence:
`S3-vintages.csv`, the source and vintage of every geographic reference, and
`S3-groupings.csv`, the Wikipedia revision each grouping's membership on
1 January 2021 comes from.

`tests/test_paper.py` fails when S1 no longer follows the guide or the
descriptor, when S2 misses a file a descriptor reads or differs from
`pyvoa/archive.json`, when S3 no longer follows its report or the
manuscript gives other figures than it, when its vintages miss a
geographic file of S2 or its groupings one that `where` takes, when S4
no longer follows its JSON, and when S5 no longer follows its JSON or the
manuscript gives other test figures than it.

## Why the manuscript is in this repository

Every factual claim the paper makes about pyvoa is derived from the code next to
it: the version in metadata C1, the database count in the abstract, the Python
floor and the dependency list in C7, the databases and the front-end calls the
listings use, the funding sentence `AUTHORS` requires, the title
`CITATION.cff` will cite. All of them drift silently when the code moves, and
all of them are checked by a reviewer in minutes.

`tests/test_paper.py` checks them on every push instead. It reads files only —
no import of the geospatial stack, no network — so it runs inside the existing
offline job and adds no dependency and no CI configuration. It skips itself when
`paper/main.tex` is absent, so a checkout without the manuscript is not a
failing checkout.

The second reason is ordinary: the manuscript then has the same history, the
same review path and the same tags as the software it describes: `v1.1.0` and
the text that describes it sit in one history, a few commits apart.

What `tests/test_paper.py` cannot check is the archives: that the Zenodo
record of the version and its Software Heritage identifier exist and hold
that version. Check them by hand before every submission of a new version of
the code or of the paper, as listed in step 9 of the release checklist,
`CONTRIBUTING.md` §9, and below.

## At every release of pyvoa

The release checklist of `CONTRIBUTING.md` §9 leaves the manuscript out. Along
with its steps:

1. with the version number (step 1), update rows C1, S1 and S2 of
   `main.tex`, which `tests/test_paper.py` checks against
   `pyvoa/__version__.py`;
2. with the version DOI (step 3), update the archived release in row C2 of
   `main.tex`, and the version in the title and the version DOI — not the
   concept DOI, which follows the latest release — of the `pyvoa_github`
   entry of `references.bib`;
3. with the `swh:1:rel:` identifier (step 8), put it in row C2 of `main.tex`
   and in the `pyvoa_github` entry of `references.bib`;
4. when checking the archives (step 9), check that rows C1, C2, S1 and S2 of
   `main.tex` and the `pyvoa_github` entry of `references.bib` carry the same
   identifiers as `CITATION.cff`.

When a database is added, `make catalogue` writes the catalogue table of
`main.tex` again from `pf.listwhom(detailed=True)`; when its files are
mirrored on Zenodo, `make manifest` rather than `scripts/archive_manifest.py`
alone, so that S2 follows `pyvoa/archive.json`.

## Building

    make draft     # with the editorial annotations, in red
    make final     # without them — the file to submit
    make clean

`make` needs a TeX distribution with `elsarticle` (TeX Live:
`texlive-publishers`; on a distribution that does not package it, the CTAN
source builds the class with `tex elsarticle.ins` and drops into
`~/texmf/tex/latex/elsarticle/`). `latexmk` is used when it is installed
(`texlive-extra-utils`), and otherwise `pdflatex`, `bibtex` and `pdflatex`
twice. The references are in `references.bib`, typeset by `elsarticle-num.bst`
(shipped with the class, and named by the SoftwareX template), which numbers
them in order of first citation as the guide for authors requires. Submit
`references.bib` with `main.tex`.

The annotations are switched by a single toggle at the top of `main.tex`; the
Makefile sets it, nothing else differs between the two builds.

The class is `preprint,12pt,a4paper`, the single-column layout of the
SoftwareX template, and the one to submit: Elsevier typesets the published,
two-column version itself. The guide's limits apply to sections 1-5 — at most
4000 words, which it puts before the page count, and at most six figures —
and `tests/test_paper.py` checks both.

## Two things to be aware of

**Licence.** The repository's `LICENSE` is MIT, which is a software licence and
does not sensibly apply to a manuscript. The text in `main.tex` is *not* covered
by it. Until the article is published, treat it as © the authors, all rights
reserved; once published, SoftwareX articles are open access under CC BY, and
this file should then say so explicitly.

Elsevier permits preprints to be posted before and during review — a public
repository is a preprint server like any other — but the sharing terms for the
accepted and published versions differ from those for the submitted one. Check
the current policy at
<https://www.elsevier.com/about/policies/sharing> before replacing this file
with the accepted manuscript.

**The annotations are public.** `main.tex` carries editorial notes wrapped in
`\attn` and `\attnpar`, including a candid assessment of where the paper is
weak. They are invisible in `make final`, but anyone can read the source, and a
reviewer who follows the repository link in metadata C2 will land here.

That is a deliberate trade. If it is judged too candid for the review period,
the remedy is to move the notes into `paper/notes.tex`, `\input` it under the
same toggle, and gitignore that one file — at the cost of the notes no longer
sitting next to what they annotate. Decide once, before submission.

# Build the pyvoa software paper.
#
#   make draft   the manuscript, as pyvoa-softwarex-draft.pdf
#   make final   the same manuscript, as pyvoa-softwarex.pdf: the file to submit
#                (main.tex has no revision markup left, so both are the same)
#   make figures re-run the examples that produce figures/
#   make architecture  draw Fig. 1 from its TikZ source
#   make catalogue  write the rows of the catalogue table from pyvoa
#   make descriptor write Supplementary Material S1, the JSON descriptor
#   make manifest   write Supplementary Material S2, the archived files read
#   make agreement  write Supplementary Material S3, the agreement with the
#                   sources (REPORT=<file> takes a new report of test_sources)
#   make geography  match the locations of every resource again, then write S3
#   make performance  measure time and memory: Supplementary Material S4
#   make check   run the paper/code consistency tests alone
#   make clean   remove build artefacts, keep the PDFs
#   make clean-figures  remove the generated figures/ (not the drawn ones)
#
# Needs a TeX distribution carrying elsarticle (TeX Live: texlive-publishers).
# latexmk is used when present (texlive-extra-utils), pdflatex otherwise.

LATEXMK ?= latexmk
PDFLATEX ?= pdflatex
BIBTEX  ?= bibtex
PYTHON  ?= python3
MAIN     = main.tex

# Only the figures paper_examples.py writes. figures/ also holds drawn
# artwork (the architecture schema of the submitted paper), which no rule
# here may remove: it is not reproducible from the code. Fig. 1 is drawn by
# make architecture from figures/fig1_architecture.tex.
FIGURES  = figures/fig2_timeseries_weu.pdf figures/fig3_map_g20.pdf \
           figures/fig4_hist_spf.pdf figures/fig5_ebola_drc.pdf \
           figures/fig6_wastewater_spf.pdf

# latexmk is not in every TeX installation (Debian/Ubuntu ship it in
# texlive-extra-utils, separately from the class itself). Fall back to what
# latexmk would run here: pdflatex, bibtex on references.bib (typeset by
# elsarticle-num.bst, which ships with the class), then pdflatex twice.
HAVE_LATEXMK := $(shell command -v $(LATEXMK) 2>/dev/null)

.PHONY: all draft final check figures architecture catalogue descriptor manifest agreement geography performance tests clean clean-figures distclean

all: draft

draft:
ifdef HAVE_LATEXMK
	$(LATEXMK) -pdf -interaction=nonstopmode -halt-on-error $(MAIN)
else
	$(PDFLATEX) -interaction=nonstopmode -halt-on-error $(MAIN)
	$(BIBTEX) $(basename $(MAIN))
	$(PDFLATEX) -interaction=nonstopmode -halt-on-error $(MAIN)
	$(PDFLATEX) -interaction=nonstopmode -halt-on-error $(MAIN)
endif
	@mv -f main.pdf pyvoa-softwarex-draft.pdf
	@echo "-> paper/pyvoa-softwarex-draft.pdf"

# \paperfinal selected the build without revision markup while main.tex had
# some; the markup is gone, and so main.tex compiled alone (as Overleaf or the
# journal does) gives the same PDF. Kept harmless for older sources.
final:
ifdef HAVE_LATEXMK
	$(LATEXMK) -pdf -interaction=nonstopmode -halt-on-error \
	  -pretex='\def\paperfinal{1}' -usepretex $(MAIN)
else
	$(PDFLATEX) -interaction=nonstopmode -halt-on-error "\def\paperfinal{1}\input{$(MAIN)}"
	$(BIBTEX) $(basename $(MAIN))
	$(PDFLATEX) -interaction=nonstopmode -halt-on-error "\def\paperfinal{1}\input{$(MAIN)}"
	$(PDFLATEX) -interaction=nonstopmode -halt-on-error "\def\paperfinal{1}\input{$(MAIN)}"
endif
	@mv -f main.pdf pyvoa-softwarex.pdf
	@echo "-> paper/pyvoa-softwarex.pdf (submit this one)"
	@echo "   check it: no red, and sections 1-5 within 4000 words (make check)."

check:
	cd .. && $(PYTHON) -m pytest tests/test_paper.py -v

# The figures are produced, not drawn: this is the command that makes every one
# of them, and the only one that keeps them in step with the listings.
figures:
	cd ../examples/pyfiles && $(PYTHON) paper_examples.py

# Fig. 1, drawn at its printed size in TikZ, its fonts embedded
architecture:
	cd figures && $(PDFLATEX) -interaction=nonstopmode -halt-on-error fig1_architecture.tex
	@cd figures && rm -f fig1_architecture.aux fig1_architecture.log
	@echo "-> paper/figures/fig1_architecture.pdf"

# The catalogue of the data resources, in Supplementary Material S2, is
# generated too: pf.listwhom(detailed=True), read from the descriptors, with
# the README's periods; it writes S2-catalogue.csv and the Markdown of S2, and
# tests/test_paper.py fails when they differ.
catalogue:
	$(PYTHON) catalogue.py

# Supplementary Material S1: section 6 of CONTRIBUTING.md, the JSON
# descriptor, with that of measles-usa as shipped; its PDF needs pandoc and
# lualatex. tests/test_paper.py fails when the Markdown no longer follows.
descriptor:
	$(PYTHON) -I descriptor.py

# Supplementary Material S2: every file pyvoa reads from the Zenodo archive,
# with its record and checksum, from the Zenodo API (network). Needs the
# geography built, from the cache when it holds the files.
manifest:
	$(PYTHON) -I manifest.py

# Supplementary Material S3: the report of tests/test_sources.py, the
# agreement of every data resource with its source files. REPORT names the
# JSON the test wrote (PYVOA_SOURCES_REPORT, or the sources-report artefact
# of the weekly CI job); without it, S3 is written again from the JSON kept.
agreement:
	$(PYTHON) -I agreement.py $(REPORT)

# The geographic part of S3: every resource parsed again (from the cache when
# it holds the files), its locations matched with its geography, the members
# of the groupings; S3-geography.json, then S3 written again.
geography:
	$(PYTHON) -I geography.py
	$(PYTHON) -I agreement.py

# Supplementary Material S4: the time and the memory pyvoa takes, resource by
# resource, each step in a fresh process with its own empty or full cache
# (never the user's); about twenty minutes and 0.9 GiB from Zenodo. Run it
# on a machine at rest, on the release the manuscript describes.
performance:
	$(PYTHON) -I performance.py

# Supplementary Material S5: the tests of the release, kept from the run of
# the CI on its commit (RUN, its id), whose logs GitHub deletes after 90
# days, and the tests of a checkout of the release (CHECKOUT) module by
# module. Reading the logs needs GITHUB_TOKEN.
tests:
	$(PYTHON) -I tests_report.py --run $(RUN) $(if $(CHECKOUT),--checkout $(CHECKOUT))

clean:
ifdef HAVE_LATEXMK
	$(LATEXMK) -c $(MAIN)
else
	@rm -f main.aux main.log main.out main.fdb_latexmk main.fls main.spl main.bbl main.blg
endif
	@rm -f main.bbl main.run.xml

# Kept out of clean, which promises to leave the PDFs alone: re-making these
# means re-running the examples, i.e. re-downloading the data.
clean-figures:
	@rm -f $(FIGURES)
	@echo "-> generated figures removed; make figures rebuilds them"

distclean: clean clean-figures
	@rm -f pyvoa-softwarex.pdf pyvoa-softwarex-draft.pdf

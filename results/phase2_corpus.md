# Phase 2: benchmark corpus

No paid API calls. Cost: $0.00. Key drift at phase start: 0 changes at upstream HEAD (pin `b933af1`); PR #139
pending (ca-007 key, ca-007/ca-008 `remaining_data.json`). Report: `results/key_drift/latest.md`.

Manifest: `data/manifest.csv` (1,979 page rows, schema in `src/corpus/schema.py`). Integrity checks in
`scripts/assemble_manifest.py` pass with 0 errors: unique ids, valid enums, text present for every row, derived
rows share their source's split, every tier has a test split. Statistics: `results/phase2/corpus_stats.json`. Five
sample pages per tier, each with its tier text: `results/phase2/samples.html`.

Build commands (in order):

```
.venv/bin/python scripts/key_drift.py
.venv/bin/python scripts/build_tcb_tiers.py
.venv/bin/python scripts/build_other_tiers.py
.venv/bin/python scripts/assemble_manifest.py
```

## Tier sizes

| Tier | Pages | Documents | Split groups | Train / dev / test pages | Origin | Regex "Form <id>" correct | Regex returns any form id |
|---|---:|---:|---:|---|---|---:|---:|
| clean | 314 | 264 | 50 cases | 156 / 69 / 89 | TaxCalcBench (synthetic) | 314/314 | 314/314 |
| id_masked | 314 | 264 | 50 cases | 156 / 69 / 89 | derived | 0/314 | 0/314 |
| degraded | 314 | 264 | 50 cases | 156 / 69 / 89 | derived | 204/314 | 243/314 |
| substitute | 154 | 93 | 48 cases | 76 / 35 / 43 | generated | 98/154 | 98/154 |
| cross_border | 180 | 135 | 135 instances | 110 / 25 / 45 | generated | 0/180 | 0/180 |
| open_set | 586 | 576 | 126 | 408 / 82 / 96 | FATURA 500, generated 72, real 14 | n/a (gold is not_in_this_list) | 23/586 |
| revision_split | 89 | 15 | 15 forms | 0 / 0 / 89 | irs.gov (real, blank) | 64/89 | 77/89 |
| vita_samples | 28 | 1 | 1 | 0 / 0 / 28 | IRS Form 6744 | gold pending | 28/28 |

The regex column is a sanity check of each tier's construction, not a reported result. Last two columns:
whole-page text, bottom-most "Form <id>" match. In id_masked, the 0/314 confirms that no printed form id survives
masking. In open_set, 23 pages yield a form id even though none belongs to a listed form.

## Tiers

**clean.** TaxCalcBench TY25 inputs at `b933af1`, text from `pdftotext -layout` per page. Gold form id comes from
the fixed filename mapper (`src/common/tcb.py`). Jurisdiction = issuing jurisdiction of the form (all US-federal).
The 50 `1040_2024.pdf` files are prior-year (TY2024) returns, noted per row.

**id_masked.** Clean text with these removed, each removed span replaced by spaces of equal length:
form numbers with "Form", "Forms", "Form(s)" or "Schedule (Form ...)" context; hyphenated information-return ids;
W-series ids; irs.gov/FormXXX URLs; OMB numbers; "Copy X" markers; revision lines; and catalog numbers. Spans removed across
314 pages: OMB 264, URL 208, Form(s) lists 350, form references 1,002, bare information-return ids 50, W-series 50,
Copy markers 214, revision lines 206, catalog numbers 50. Amounts are untouched; every removed digit string is a form
number, a year inside a revision line, or the "2" of W-2.

**degraded.** Each clean page rendered at 150 dpi (`pdftoppm`), Gaussian blur radius 0.6 to 1.0, rotation 1 to 3
degrees with a random sign. Both parameters are drawn from a per-item seed and stored per row. OCR uses Tesseract 5.5.3
(eng, psm 3). Median OCR text is 1,293 characters, against 5,587 for clean. Images are under `data/images/degraded/`
(git-ignored).

**substitute.** The same field values rendered in non-IRS layouts, in 93 documents:
- 56 W-2 substitutes, alternating two employer layouts (28 each);
- 37 consolidated broker 1099 statements (51 and 47 pages across two layouts), one per case and owner, combining that
  owner's 1099-INT, 1099-DIV and 1099-B.

Each page keeps its source's gold form id and owner. A summary page listing several forms carries all of them,
';'-joined in sorted order (16 pages). Field values come from a coordinate-based box reader (`src/corpus/fields.py`).
On the 39 W-2s that match an `IRSW2` record in `output.xml`, it agrees on 115 of 117 checked values (wages 39/39,
state tax 39/39, federal withholding 37/39; `scripts/validate_fields.py`, `results/phase2/fields_validation.json`). The 2 misses are pages that print $3,100 federal withholding where the
XML record has no withholding field. Substitutes print "W-2" or "Form 1099-x" as real substitute statements do,
so this tier tests layout shift, not id removal.

**cross_border.** Synthetic Form 16 (Part A, Part B Annexure-I), Form 26AS (Annual Tax Statement) and AIS:
- 3 layout variants per type, 15 instances per variant;
- generator `src/generators/india.py`, frozen at `e438503` before any tuning;
- structure follows the TRACES Form 16 and Form 26AS e-tutorials and the incometax.gov.in AIS FAQ (URLs and
  download dates in `data/raw/in_formats/*.meta.json`). incometaxindia.gov.in returned HTTP 403 to automated
  requests, so the rule-text PDFs there were not downloaded.

| Type | Gold id | Train/dev variants | Held-out test variant (fixed before generation) |
|---|---|---|---|
| Form 16 | in-form-16 | v1 TRACES Part A, v2 TRACES Part B Annexure-I | v3 payroll-software layout |
| Form 26AS | in-form-26as | v1 TRACES PDF statement, v3 spreadsheet export | v2 caret-delimited text export |
| AIS | in-ais | v1 portal PDF, v2 detailed per-source tables | v3 spreadsheet export |

Instances of the seen variants split 80/20 train/dev. Test is the held-out variant only. Identifiers are fictitious
by construction: PANs carry an invalid holder-type letter (Z), TANs use a fixed fake prefix, Aadhaar appears only
masked. Every row: `data_origin=synthetic`. The manifest keeps `data_origin=real` for a later consented, redacted set.

**open_set** (gold `not_in_this_list`):
- **FATURA:** 500 invoice images, 10 per template, seeded. Licence CC-BY-4.0, confirmed from the Zenodo record shipped
  in the Archive (`8261508.json`, DOI 10.5281/zenodo.8261508); attribution is stored per row. OCR as for degraded.
  Split follows FATURA's own annotation-filename split (36 / 7 / 7 templates).
- **Blank state forms**, downloaded 2026-10-01 from the agency sites (URL and date per row):
  - CA 540: 6 pages, train;
  - NY IT-201: 4 pages, train;
  - VA 760: 2 pages, dev;
  - IL-1040: 2 pages, test.
- **Synthetic IRS-style notices and CPA engagement letters:** 3 variants each, 12 instances per variant, generator
  `src/generators/letters.py`. The held-out test variants are notice n3 and engagement e3. Notice codes, phone
  numbers (555 range), firms and people are invented.

**revision_split.** Test only: the TY2025-revision blank IRS PDFs for the 15 TaxCalcBench form types (89 pages,
instruction pages included). Criteria for Phase 3 come from the TY2024 revisions listed in
`data/revision_split/criteria_sources.csv`. "TY2025 revision" means the revision the TaxCalcBench TY25 inputs print.

| Form | TY2024 criteria source | TY2025 test file | Same revision |
|---|---|---|---|
| W-2, 1040, 1099-B, 1099-R, 1098-T, 1098-E | `--2024` (annual) | `--2025` (annual) | no |
| 1099-MISC, 1099-NEC | Rev. Jan 2024 | Rev. Apr 2025 | no |
| 1099-SA | Rev. 11-2019 (latest earlier revision on irs.gov) | Rev. Apr 2025 | no |
| 1098 | 2021 Form 1098 (latest earlier file on irs.gov) | Rev. Apr 2025 | no |
| W-2G | Rev. Dec 2023 | Rev. Jan 2026 (what the TY25 inputs print) | no |
| 1099-INT, 1099-DIV | Rev. Jan 2024 | Rev. Jan 2024 | **yes** |
| 1099-G, 1099-K | Rev. Mar 2024 | Rev. Mar 2024 | **yes** |

For the four forms where both years use the same revision, test equals criteria source. Results must be reported
separately for the 11 changed forms.

**vita_samples.** The 28 Form 6744 pages with an OMB number. Split test. Gold, owner and jurisdiction are pending the
two independent label files (`data/vita_samples/README.md`).

## Owner labels (CHECKPOINT 1 decision 2)

Applied per document to every page (`src/corpus/tcb_owner.py`).
- owner_intake: `who_applies_to` in `remaining_data.json` for 1099-INT/DIV/G/B, and through the linked Schedule C for
  1099-MISC/NEC/K.
- owner_page: the taxpayer's and spouse's first and last names (from the case's prior-year 1040) found on the page.

| Tier | taxpayer / page | spouse / page | joint / page | joint / intake | unknown / page |
|---|---:|---:|---:|---:|---:|
| clean (pages) | 213 | 33 | 56 | 10 | 2 |
| substitute (pages) | 112 | 28 | 0 | 14 | 0 |

- joint / page: the 28 prior-year 1040s that print a spouse row.
- joint / intake: 1099s that print one name while intake says joint (the finding 5 documents).
- unknown: two 1098-Ts for dependent students.

Where intake and page both resolve, they agree except on the joint flag. cross_border pages are taxpayer / page.
open_set and revision_split pages carry no person, so they are unknown / page.

## Flags for CHECKPOINT 2

1. **Finding 1 figures.** Accepted at CHECKPOINT 2: full 314 / 264, footer removed 190 / 169, body only 48 (15%
   band). The band sweep is Appendix A of `results/phase1_reproduction.md`.
2. **Catalog numbers are masked** in id_masked, one step beyond the listed items. Removing that pattern is a one-line change.
3. **unknown owners.** owner_source has only page | intake, so an unresolved owner is stored as unknown / page. I
   propose excluding owner=unknown from owner accuracy, or adding owner_source=none.
4. **E3 and the splits.** The cascade's T1 trains on the 25 train cases, but E3 runs on all 50 cases, so condition B
   labels for train cases would be in-sample. Options: (a) cross-fit the cascade by case (5 folds) to produce B
   labels for every case, or (b) run E3 on the 15 test cases only. I recommend (a).
5. **revision_split** has 4 of 15 forms with the same revision in both years (1099-INT, DIV, G, K). The TY2024 sources
   for 1098 and 1099-SA are the latest earlier revisions irs.gov serves. The TY25 1040 inputs are TY2024 returns.
6. **Synthetic notices** print "Department of the Treasury / Internal Revenue Service" as a header. They carry invented
   codes and numbers, a visible specimen footer, and specimen metadata. Confirm this is acceptable for a public release.
7. **State-form licensing.** These are agency publications. Check redistribution terms before any public release of data/.
8. **Specimen footer.** It appears on every generated page image and is stripped from the classifier text. The
   degraded tier is built only from TaxCalcBench pages, so no generated page is OCR'd.
9. **cross_border and letters test splits** contain only held-out-variant instances. No seen-variant test instances
   exist, so seen-layout and unseen-layout accuracy cannot be compared on test. That comparison is possible on dev
   (seen variants only) against test.

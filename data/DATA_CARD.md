# Data card: Lumeo tax-document benchmark

Status: research build, not yet released. Manifest: `data/manifest.csv` (one row per page; schema in
`src/corpus/schema.py`). Build commands and checks: `results/phase2_corpus.md`.

Every row has `synthetic` and `data_origin` columns. In this build both take the same value per row:
- `synthetic`: the document describes invented people and amounts (TaxCalcBench cases, Form 6744 training
  scenarios, FATURA invoices, pages from our generators). 1,952 pages.
- `public_blank_form`: an official blank form published by a tax agency (irs.gov revisions, CA/IL/NY/VA state
  forms). It describes no person. 103 pages.
- `real`: reserved for a later set of consented, redacted documents of real people, reported separately. 0 pages.

No page contains real taxpayer data: the Phase 0 PII check and the generators' identifier rules are in
`results/phase0_inventory.md` and `src/generators/common.py`.

## Per tier

| Tier | Pages (train / dev / test) | Source | Licence | Synthetic | Redistribution in a release |
|---|---|---|---|---|---|
| clean | 156 / 69 / 89 | TaxCalcBench TY25 inputs, column-tax/tax-calc-bench at `b933af1` | MIT (Column Tax, Inc.) | synthetic test documents | Yes, with the MIT notice. Page text, plus PDFs referenced by commit |
| id_masked | 156 / 69 / 89 | clean page text with form identifiers removed (`src/corpus/text_tiers.py`) | MIT (derived) | synthetic | Yes (text) |
| degraded | 156 / 69 / 89 | clean pages rasterised, blurred, skewed, OCR'd (Tesseract 5.5.3) | MIT (derived) | synthetic | Yes (images and OCR text) |
| substitute | 76 / 35 / 43 | Lumeo generator `src/generators/substitute.py`, field values read from TaxCalcBench pages | Lumeo (release licence to be chosen) | synthetic | Yes, watermarked |
| cross_border | 110 / 25 / 91 | Lumeo generator `src/generators/india.py`, frozen at `e438503`; structure from TRACES and incometax.gov.in references | Lumeo (release licence to be chosen) | synthetic | Yes, watermarked |
| open_set: FATURA | 360 / 70 / 70 | FATURA (Limam, Dhiaf, Kessentini), Zenodo DOI 10.5281/zenodo.8261508 | CC-BY-4.0 | synthetic invoices | Yes, with attribution (below) |
| open_set: state forms | 10 / 2 / 2 | CA FTB, IL DOR, NY DTF, VA Tax agency sites (URL and date per row) | agency publications | public blank forms (`public_blank_form`) | **No.** Ship `scripts/fetch_state_forms.py` with URLs, dates and SHA-256 (`data/state_forms/sources.json`) |
| open_set: notices and engagement letters | 38 / 10 / 54 | Lumeo generator `src/generators/letters.py` | Lumeo (release licence to be chosen) | synthetic | Yes, watermarked |
| revision_split | 0 / 0 / 89 | irs.gov PDFs (URLs, printed revisions, SHA-256 in `data/revision_split/criteria_sources.csv`) | public domain (US Government work) | public blank forms (`public_blank_form`) | Yes |
| vita_samples | 0 / 0 / 28 | IRS Form 6744 (Rev. 10-2025), fictional scenario documents | public domain (US Government work) | fictional | Yes. Gold labels pending (two independent labelers) |

## Watermark (release only)

Every page of every Lumeo-generated PDF (substitute, cross_border, open_set notices and letters) carries a visible
body watermark, "SYNTHETIC - NOT AN IRS DOCUMENT", in release copies under `data/release/generated/`
(`scripts/build_release.py`).
- **Drawn as an image:** the watermark is not in the text layer. A text-layer version changed T0 or regex output on
  37 of 513 pages; the image version changes 0 of 513 (`results/phase3/watermark_check.json`).
- **Experiments use the unwatermarked files.**
- **Specimen footer:** every generated page also carries "Synthetic specimen generated for research (Lumeo
  benchmark). Not an official document." in its footer and PDF metadata. The footer is removed from classifier
  text.

## Labels

- `gold_form_id`:
  - TaxCalcBench: the input filename prefix, via the fixed mapper `src/common/tcb.py`;
  - generators: the generating document type;
  - revision_split: the form the PDF is;
  - open_set: `not_in_this_list`.

  Never a model prediction. Multi-form pages (substitute summaries) carry all their forms, ';'-joined and sorted.
- `owner`: taxpayer | spouse | joint | unknown.
- `owner_source`:
  - `page`: the page shows it;
  - `intake`: from `remaining_data.json` only (joint 1099s that print one name);
  - `none`: a page with no person.
- Owner accuracy excludes `owner=unknown` and `owner_source=none`. The clean-tier page owners come from a deterministic
  name match against the case's prior-year 1040.
- `jurisdiction`: the issuing jurisdiction of the document.

## Excluded from the benchmark

From the source Archive:
- `invoice-records.csv`, `Accounts-Payable.xlsx`, `General-Ledger.xlsx`: no provenance, not tax documents.
- The two duplicate copies of Form 6744 (byte-identical to `f6744.pdf`).
- The blank IRS forms Form 1099-K, 1099-MISC and 1099-NEC (Rev. December 2026): redundant with the same forms
  already in the corpus from TaxCalcBench and irs.gov.
- The blank 2025 Schedule C (Form 1040) and Form W-9 (Rev. March 2024): not needed by any tier. Phase 0 proposed
  their fields as a schema for substitute layouts; the substitute tier was built from TaxCalcBench W-2 and 1099
  values instead. Schedule C is in the form registry but has no corpus page; W-9 is not in the registry.
- 9,500 of the 10,000 FATURA invoices (500 sampled, 10 per template, fixed seed), the COCO and Original_Format
  annotations (Original_Format was read only by the Phase 0 PII scan), the `strat1_*.csv` and `Strat2_Split.txt`
  split files (they disagree; the split follows the annotation filenames), and `.DS_Store`.

## Attribution

FATURA: Limam, M., Dhiaf, M., Kessentini, Y. FATURA Dataset. Zenodo, 2023. https://doi.org/10.5281/zenodo.8261508.
Licence CC-BY-4.0.
TaxCalcBench: Column Tax, Inc., https://github.com/column-tax/tax-calc-bench, MIT.

## Confirmation set (held out; `data/confirmation/`)

Built by `scripts/build_confirmation.py` after the v2 pre-registration; evaluated once, after the freeze
(`data/confirmation/manifest.csv`, `hashes.csv`). Evaluation only: files whose sources do not allow redistribution are
not shipped; download URLs, dates and SHA-256 are in `data/confirmation/*_sources_fetched.json`.

| Part | Pages | Source | Licence / terms | Redistributed |
|---|---:|---|---|---|
| A | 72 | TaxCalcBench TY24 values on official TY2024 IRS forms (Copy B), fictional names | MIT (Column Tax) + public domain (US Government) | Yes (text) |
| B | 100 | FATURA invoices, unused instances of the test-split templates | CC-BY-4.0 (Limam, Dhiaf, Kessentini) | Yes, with attribution |
| C | 26 | Blank 2025 returns from PA, NJ, GA, OH, NC, CO, MN agency sites | agency terms (recorded per source) | No |
| D1 | 57 | IRS Understanding Taxes fictional W-2s and 1099-INTs; IRS Form 6744 Rev. 10-2026 facsimile pages; university payroll sample W-2 guides (Pittsburgh, UC, Arizona, USF); TRACES e-tutorial Form 16 / 16A / 16D sample pages | IRS: public domain; universities: no terms found; TRACES: see credit below | IRS pages yes; others no |
| D2 | pending | new synthetic layouts (specs in `results/confirmation_specs.md`) | Lumeo (generated) | Yes |

Credit: Form 16, 16A and 16D sample pages are from e-tutorials published by the Income Tax Department, Government of
India (TRACES, https://www.tdscpc.gov.in), used for evaluation only. If any publisher objects to the use of its pages,
they are removed and the confirmation results rescored.

Excluded from the confirmation set: broker, bank and payroll-provider sample statements whose terms limit use to
personal viewing; MA and AZ state forms (automated downloads blocked); MI (terms forbid copying). Reasons per source:
`data/confirmation/*_excluded.json`.

# Phase 0: Archive inventory

Source: `$ARCHIVE_DIR`
Command: `.venv/bin/python scripts/phase0_inventory.py $ARCHIVE_DIR`
Commit: `1dcaef70162bbaee5b52b84a17dee47350b0cbd8` (scripts clean)
Finished: 2026-10-01T07:59:58Z. API calls: 0. Cost: $0.00.
Tools: Python 3.9.6, pypdf 6.19.0, openpyxl 3.1.5, Pillow 11.3.0, pdftotext (poppler).
Raw outputs: `results/phase0/files.csv` (one row per file), `pdf_pages.csv` (one row per PDF page),
`pii_counts.csv` (per-file pattern counts, no values), `summary.json`.

## 1. Files

40,017 files, 555 MB.

| Group | Files | Size | Pages / rows | Text layer |
|---|---:|---:|---:|---|
| Blank IRS forms (Schedule C 2025, 1099-K, 1099-MISC, 1099-NEC, W-9) | 5 | 1.9 MB | 26 pages | yes, all pages |
| Form 6744 (Rev. 10-2025), VITA/TCE test booklet | 3 | 18.0 MB | 3 x 209 pages | 207/209 pages; 2 pages under 60 chars |
| FATURA invoice images (JPG, 595 x 841 px) | 10,000 | 416.5 MB | 1 page each | none (raster) |
| FATURA annotations (Original, COCO, LayoutLM-HF) | 30,000 | 56.7 MB | 10,000 per format | n/a |
| FATURA split files (strat1 csv x3, Strat2_Split.txt) | 4 | 0.5 MB | | n/a |
| Zenodo record metadata (8261508.json) | 1 | 9 KB | | n/a |
| invoice-records.csv | 1 | 56 KB | 200 rows x 25 cols | n/a |
| Accounts-Payable.xlsx | 1 | 42 KB | 800 rows x 9 cols | n/a |
| General-Ledger.xlsx | 1 | 117 KB | 2,000 rows x 10 cols | n/a |
| .DS_Store | 1 | | | |

Duplicates: `f6744.pdf`, `f6744 k.pdf` and `f6744 (samples with qna).pdf` are byte-identical
(md5 `f77f52fe...`). The filenames suggest different content; there is one document. Unique PDF pages: 235.

No PDF is a scan. All 8 PDFs carry a text layer. The 10,000 JPGs have none; Tesseract is not installed
on this machine, so no OCR was run in Phase 0.

## 2. What each file is

All inference used `pdfinfo`/pypdf metadata, `pdftotext` and file contents. No model calls.

**US federal tax forms (IRS-published, public domain)**

| File | Form | Revision / year | Pages | AcroForm fields filled |
|---|---|---|---:|---:|
| 2025 Schedule C (Form 1040).pdf | Schedule C (Form 1040) | TY2025 | 2 | 0 / 124 |
| Form 1099-K.pdf | 1099-K | Rev. December 2026 | 6 | 0 / 273 |
| Form 1099-MISC .pdf | 1099-MISC | Rev. December 2026 | 6 | 0 / 236 |
| Form 1099-NEC.pdf | 1099-NEC | Rev. December 2026 | 6 | 0 / 173 |
| fw9Form W-9.pdf | W-9 | Rev. March 2024 | 6 | 0 / 27 |
| f6744.pdf (x3) | 6744 | Rev. 10-2025, "2025 RETURNS" | 209 | no form fields |

The five forms are blank. Each 1099 PDF has a general instructions page, then Copy A/1/B/2/C pages
with an OMB number and a "Copy" marker on each.

Form 6744 is mostly test questions and interview notes. 28 of its 209 pages carry an OMB number and
contain filled facsimile forms for fictional scenario taxpayers; 10 of those 28 pages carry two OMB numbers. Form types seen
on those pages: W-2, W-2G, W-3, 1099-R, 1099-DIV, 1099-INT, 1099-C, 1099-K, 1099-NEC, SSA-1099,
1098-T, 1098-E, 1095-A, 8843, Schedule OI (1040-NR), 1040-NR, 1040, 8889, 8962. Several pages in the
international section (pp. 193-203) are marked "TREASURY/IRS AND OMB USE ONLY DRAFT".
Per-page detail: `results/phase0/pdf_pages.csv`.

**Not tax forms**

- FATURA (Limam, Dhiaf, Kessentini; Zenodo DOI 10.5281/zenodo.8261508; CC-BY-4.0). 50 templates x 200
  synthetic invoices. Titles: TAX INVOICE 2,512, INVOICE 2,456, COMMERCIAL INVOICE 2,432, none 2,600.
  Currency (first match; symbols merged with codes): EUR 3,077, USD 3,052, none 3,871. Tax line: VAT 3,800, absent 6,200. 1,000 invoices have
  GSTIN fields (an Indian GST concept), but the values do not match the GSTIN structure and the
  addresses are US-style. These are not Indian documents.
- invoice-records.csv: 200 invoice lines. Countries: USA 58, blank 24, UK 19, Germany 18, Canada 15,
  India 15, Australia 14, France 12, China 10, Japan 9, Switzerland 5, Spain 1. No source metadata.
- Accounts-Payable.xlsx: 800 AP rows, 5 vendors, 5 currencies (USD/GBP/AUD/CAD/EUR). No source metadata.
- General-Ledger.xlsx: 2,000 GL rows, every description is "AutoPost N". No source metadata.

**Counts by form type and jurisdiction (unique documents)**

| Jurisdiction | Type | Documents | Pages |
|---|---|---:|---:|
| US federal | blank IRS forms (5 types) | 5 | 26 |
| US federal | Form 6744 booklet | 1 | 209 (28 with facsimile forms) |
| India | Form 16, 26AS, AIS, PAN/Aadhaar docs | **0** | 0 |
| US-India | W-8BEN, mixed packets | **0** | 0 |
| None / mixed (synthetic) | FATURA invoices | 10,000 | 10,000 |
| Mixed, unknown provenance | invoice / AP / GL tables | 3 | n/a |

## 3. PII check

Patterns scanned: SSN (dashed, excluding 9xx, flagging 000/666/00/0000), masked SSN with X,
EIN (dashed, IRS campus-prefix check), PAN (`AAAAA9999A` with valid 4th-char holder type),
GSTIN, Aadhaar (12 digits starting 2-9, Verhoeff checksum), email (reserved `example.*` domains vs
other), phone (555 exchange vs other), street-address shape. Sources: PDF text, CSV and XLSX cells,
FATURA Original_Format full-page text. No matched value is printed here or in `pii_counts.csv`.

| Pattern | Total hits | Files | Where |
|---|---:|---:|---|
| SSN, valid structure, not 9xx | **0** | 0 | |
| SSN, masked with X | 117 | 3 | Form 6744 copies (39 each) |
| EIN, valid prefix | 3 | 3 | Form 6744 copies, 1 each: issuer field on a 1095-A facsimile |
| PAN | **0** | 0 | |
| GSTIN, valid structure | **0** | 0 | |
| Aadhaar, Verhoeff-valid | **0** | 0 | |
| Email, reserved example.* domain | 13,899 | 9,107 | FATURA |
| Email, other domain | 192 | 6 | invoice-records.csv 156; Form 6744 irs.gov 33; W-9 irs.gov/uce.gov 2; FATURA 1 |
| Phone, 555 exchange | 71 | 14 | invoice-records.csv 58; FATURA 10; Form 6744 3 |
| Phone-shaped, other | 9,411 | 8,606 | FATURA 9,392; invoice-records.csv 10; W-9 6 (IRS/SSA/FTC hotlines); Form 6744 3 (not phones) |
| Street-address shape | 2,400 | 2,049 | FATURA 2,146; Form 6744 147; invoice-records.csv 107 |

Names (field counts only):
- Form 6744: 86 distinct scenario-heading name strings. Fictional by IRS design; addresses read
  "YOUR CITY, YOUR STATE, ZIP" and SSNs are masked.
- FATURA: 6,200 buyer blocks with person names. Generated (13,899 of 13,900 emails use reserved
  `example.*` domains).
- invoice-records.csv: 74 distinct customer names, 37 with a company suffix; 139 rows use role mailboxes
  (billing@, accounts@), 17 rows use other local parts. 58 phones use the US 555 fictional range.
- Accounts-Payable.xlsx: 5 vendor names, all generic.

**Assessment.** No real SSN, PAN, Aadhaar or GSTIN pattern exists anywhere in the Archive. The one
unmasked EIN-shaped value sits in an IRS-published training scenario. The IRS PDFs and FATURA are public
and contain no real taxpayer data. Regex cannot prove that names are fictional, and three files have no
provenance record: `invoice-records.csv`, `Accounts-Payable.xlsx`, `General-Ledger.xlsx`. Their content
(Acme Corporation, 555 numbers, "AutoPost N") points to generated data, but I have not verified it.
None of the three are tax documents, so none is needed for the benchmark tiers.

## 4. Existing labels

- IRS PDFs: form identity is in the filename and the PDF `/Title`. No per-page labels.
- Form 6744: no labels. The "(samples with qna)" filename suggests an answer key, but the file is
  identical to the other two copies. Facsimile pages need manual gold labels (28 pages).
- FATURA: field-level labels (24 classes per the Zenodo description; bounding boxes, text) in 3 formats. No document-type label.
  Three split definitions disagree:
  - annotation filename suffixes: train 7,200 / dev 1,400 / test 1,400 (36 / 7 / 7 templates);
  - `Strat2_Split.txt`: 40 train templates, 10 dev templates, and `test_inds = dev_inds`;
  - `strat1_*.csv`: 7,500 / 1,250 / 1,250 instances.
  4 of the 7 filename-test templates are in the Strat2 train list. LayoutLM-HF `words` cover on average
  74.1% of Original_Format text tokens (min 64.1%, 50 files checked), so the formats are not
  interchangeable text sources.
- invoice / AP / GL tables: column headers only.

## 5. How the Archive fits the corpus tiers

| Tier | Archive contribution | Proposal |
|---|---|---|
| clean | none (TaxCalcBench only) | Use TaxCalcBench TY25 as specified. |
| id_masked | none directly | Derived from clean. The 1099 Copy pages here show the exact OMB / "Copy B" / revision strings to strip; use them to test the masker. |
| degraded | none directly | Derived from clean. Needs `brew install tesseract` before Phase 2. |
| substitute | field definitions | Use the blank 1099-K/MISC/NEC, Schedule C and W-9 AcroForm field lists as the field schema for synthetic non-IRS layouts. |
| cross_border | **nothing** | The Archive has no Form 16, 26AS, AIS, W-8BEN or Indian documents. Options: (a) generate synthetic Form 16/26AS/AIS from published CBDT formats and mark synthetic, (b) you supply documents, (c) drop the tier and say so in the paper. |
| open_set | negatives | FATURA invoices (CC-BY-4.0, needs attribution) as `not_in_this_list`, with "TAX INVOICE" titles as hard negatives. Report separately from state forms and letters, which still need a source. Form 6744 question pages are a second negative pool. |
| revision_split | partial | The Archive has Rev. December 2026 versions of 1099-K/MISC/NEC. This allows a forward split (criteria from the TY2025 revision, test on Rev. 12-2026) in addition to the specified TY2024 to TY2025 split. |
| extra (scope expansion, needs approval) | 28 Form 6744 facsimile pages | Small public-domain set of filled forms in IRS training layout; 10 pages hold two forms. Could serve as a multi-form-page probe. Needs manual gold labels. |

Do not use: the two duplicate Form 6744 copies, `.DS_Store`, and the invoice/AP/GL tables (no tax
content, unknown provenance).

## 6. Open items for CHECKPOINT 0

1. Provenance of `invoice-records.csv`, `Accounts-Payable.xlsx`, `General-Ledger.xlsx`. I propose excluding them.
2. cross_border tier: choose (a), (b) or (c).
3. open_set: approve FATURA as a negative pool, and name a source for state forms and letters.
4. Approve or reject the Form 6744 facsimile set and the forward revision split.
5. Approve installing Tesseract (Homebrew) for the degraded tier and FATURA OCR.

## 7. Decisions after CHECKPOINT 0 (approved 2026-10-01)

**Excluded from every corpus tier.** Reason for all three: no provenance record, and none is a tax document.

| File | md5 | Rows |
|---|---|---:|
| invoice-records.csv | `85c503d12f669352f33ea9b20fc00693` | 200 |
| Accounts-Payable.xlsx | `4b47fff47f6b34fa5e6cf6980d1fa238` | 800 |
| General-Ledger.xlsx | `e065fe169b97a45e0c0407522daa63eb` | 2,000 |

Also excluded: `f6744 k.pdf` and `f6744 (samples with qna).pdf` (byte-identical duplicates of `f6744.pdf`),
`.DS_Store`.

**Other decisions.**
1. cross_border: synthetic Form 16, 26AS and AIS generated from published Indian tax-department formats,
   every file marked synthetic. The generator is committed and frozen before any classifier tuning.
   At least 3 layout variants per document type; 1 variant per type is held out for test only. The manifest
   keeps a slot for a later real, consented, redacted set (`source=real`), reported separately.
2. open_set (gold `not_in_this_list`): FATURA invoices after licence confirmation in the manifest; blank state
   forms from official agency sites (CA 540, IL-1040, NY IT-201, VA 760) with URL and download date;
   synthetic IRS-style notices and CPA engagement letters marked synthetic.
3. vita_samples: the 28 Form 6744 pages with an OMB number form their own tier. Two people label
   independently using `data/vita_samples/labels_template.csv`; Cohen's kappa is computed once both files exist.
4. revision_split: backward split only (TY2024 criteria, TY2025 test). The forward Rev. 12-2026 split is not added.
5. Tesseract installed with Homebrew; versions in `results/environment.md`.

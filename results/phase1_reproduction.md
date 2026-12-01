# Phase 1: reproduction of prior findings

No paid API calls. Cost: $0.00. Vendor repos are unmodified (`git status` clean after every run).

| Repo | Commit | Licence |
|---|---|---|
| column-tax/tax-calc-bench | `b933af157480fa690d018a5b47020da009dbb825` | MIT |
| kyotofin/tax-doc-classifier | `3e95a77f763c6becb78472f8b2ce2f54237f9214` | Apache-2.0 |

Authoritative runs (`results/run_log.jsonl`; earlier entries for the same step are superseded drafts). The kyotofin
findings (2, 3, 4) moved to `scripts/audit/` under the audit rule; the moved scripts reproduce the earlier outputs
exactly, and their outputs now live in `results/audit/`:

| Finding | Script | Commit | Finished (UTC) |
|---|---|---|---|
| 1 | `scripts/phase1_finding1_regex.py` | `a8a800c` | 2026-10-01T08:14:47 |
| 2 | `scripts/audit/kyotofin_bench_mapper.py` | `c8d6e2e` | 2026-10-01T08:31:13 |
| 3 | `scripts/audit/kyotofin_criteria_leakage.py` | `c8d6e2e` | 2026-10-01T08:31:38 |
| 4 | `scripts/audit/kyotofin_request_size.py` | `c8d6e2e` | 2026-10-01T08:31:51 |
| 5 | `scripts/phase1_finding5_va_split.py` | `a8a800c` | 2026-10-01T08:14:49 |
| 5 (documents) | `scripts/phase1_finding5_docs.py` | `d1fa2d0` | 2026-10-01T08:17:29 |

TaxCalcBench TY25 inputs at the pinned commit: 50 cases, 264 PDFs, 314 pages, 15 form-type prefixes.
All three match the stated counts.

## Summary

| # | Claim | Result |
|---|---|---|
| 1 | A "Form <id>" regex classifies every TY25 page from the footer and header; ablations without the footer and with the body only | Full page **314/314** reproduces (bottom-up; 264 top-down). Ablations under the geometric definition (15% band, pre-registered): footer removed **190** (bottom-up) / **169** (top-down), body only **48**. The originally stated ablation figures did not reproduce and are not used. |
| 2 | run.ts throws "no id for bench file" on 15 files | **Reproduces.** 15 files, 13 distinct names. |
| 3 | criteria.json built from the blank-eval PDFs | **Reproduces** in code and in data. |
| 4 | About 27k input tokens per page | **Reproduces**: 27,298 (from $0.36 / 314) or 27,381 (from $0.00115). |
| 5 | GPT-6 Astra, Opus 5.5, Fable 5.1 split VA withholding wrongly with correct totals | **Reproduces**, with a narrower cause: every split error is on a jointly owned 1099 whose owner is stated only in `remaining_data.json`. |

## Finding 1: regex baseline

Script: `scripts/finding1_regex_geometric.py` (v2, commit `f62d359`; the script docstring explains why v1 is
superseded). Definition, fixed before the first run (CHECKPOINT 1 decision 1, accepted at CHECKPOINT 2):
- regex `\bForm\s+(W-2G|W-2|W-\d+[A-Z]*|SSA-1099|RRB-1099(?:-R)?|\d{3,4}(?:-[A-Z]{1,4})?)\b`, normalised to
  kyotofin ids (`form-1099-misc`);
- gold labels from the TaxCalcBench filename prefix via the fixed mapper;
- words and coordinates from `pdftotext -bbox`, rows formed by vertical overlap;
- header and footer = top and bottom 15% of the page's content height, body = the rest.

| Condition | Bottom-up | Top-down |
|---|---:|---:|
| full: footer, then header | **314** | **264** |
| footer removed: header only | **190** | **169** |
| body only | **48** | **48** |

Where it fails:
- Top-down on the full page misses page 1 of all 50 `1040_2024.pdf` files: Form 1040 line 13 cites "Form 8995"
  in the footer band, above the true footer "Form 1040 (2024)".
- W-2 (56 pages) prints "Form W-2" only in its bottom band, so header-only and body-only find nothing.
- Five form types print their "Form" line mid-page on these single-copy layouts: 1099-R, 1099-NEC, 1098-T,
  1098-E and 1099-SA. These 48 pages are the body-only hits.
- On page 1 of the 1040, the body cites Form 8919 and Form 8888 before any "Form 1040" text.

The band sweep is in Appendix A. Outputs: `results/phase1/finding1_geometric_pages.csv`,
`finding1_geometric_band_grid.csv`, `finding1_geometric_summary.json`. The earlier line-split runs remain in
`run_log.jsonl` and `results/phase1/finding1_regex_*` as superseded history.

## Finding 2: kyotofin filename mapping

`tsx eval/run.ts --corpus=bench --dir=<TY25>` (vendor code, unmodified, `TYPESAFE_API_KEY` removed from the
environment) exits with code 1:
`Error: no id for bench file 1099misc_1_schedule-c-2-accounting.pdf`. `benchJobs()` runs before `jevBackend()`
is constructed, so no request is possible.

run.ts stops at the first failure. A transcription of its stem logic (`replace(/_\d+$/, '')`, then
`replace('_2024', '')`) fails on 15 of 264 files. These are 13 distinct names; two names occur in two cases each. Every
failure is a 1099-K, 1099-MISC or 1099-NEC whose name ends in a Schedule C business slug, such as
`1099nec_2_schedule-c-1-abc.pdf`.

Fixed mapper (`src/common/tcb.py: gold_label`): parses `<prefix>_<n>[_<slug>].pdf` and `1040_<year>.pdf`, keeps
the slug as `linked_schedule`, and raises on any unknown prefix. Result: 264/264 files mapped. On the 249 files
kyotofin does map, the two mappers agree on all 249.

Outputs: `results/audit/kyotofin_bench_mapper_files.csv`, `kyotofin_bench_mapper_summary.json`.

## Finding 3: criteria/eval leakage

Code path: `scripts/build-criteria.ts` downloads each IRS PDF to `eval/corpus/blank/<id>.pdf` and, in the same
loop, extracts the criteria entry (title from the first 8 lines, up to 8 box labels) and the eval manifest row.
`eval/download.ts` fetches the manifest URLs back into the same directory for the blank eval. Criteria and
test pages are therefore the same files.

Data: I downloaded the 261 manifest URLs from irs.gov on 2026-10-01 (46 MB, `data/raw/kyotofin_blank/`, git-ignored,
`Last-Modified` per file in `.meta.json`). 257 of 261 still match the manifest page count; the other 4 (5713,
5713 Schedule A, 8609-A, 8873) were excluded because IRS has revised them. On the 257:

- box labels found verbatim in the eval PDF text: **305 of 305** (45 forms carry box labels);
- every title token present in the eval PDF: 255 of 257 (mean token share 0.997). The two exceptions, 1098 and
  1098-E, have hand-written titles (`TITLE_FIX` in build-criteria.ts).

Side findings: `eval/manifest.json` lists `form-1042-s` twice and omits `form-1040-schedule-lep`, which is in
`criteria.json`. The blank eval therefore never tests Schedule LEP.

Outputs: `results/audit/kyotofin_criteria_leakage_forms.csv`, `kyotofin_criteria_leakage_summary.json`.

## Finding 4: implied tokens per page

Inputs parsed from the vendor repo: README bench row (314 pages, 15 forms, $0.36), README per-page Jev cost
($0.00115) and `src/score.ts` default price ($0.042 per million input tokens).

| Derivation | Input tokens per page |
|---|---:|
| $0.36 / 314 pages / $0.042 per M | 27,298 (±379 from rounding $0.36 to cents) |
| $0.00115 / $0.042 per M | 27,381 |

Measured request size, built locally with kyotofin's own `buildState` and `firstListCriteria` and never sent:
mean body 67,542 bytes per page (min 65,608, max 67,940). Of that, 62,589 bytes (92.7%) is the fixed question
block repeated on every call; the page text averages 4,909 bytes. I report bytes only; converting them to tokens
needs Jev's tokenizer, which I do not have.

Option count: the first question carries **232** options: 231 forms plus `not_in_this_list`, counted in Python
and in the TS payload separately. The README says "230 first-list options" plus `not_in_this_list`. The figure
"231 first-level options" in our context is the form count without `not_in_this_list`.

The $0.042 per million price is a constant in `score.ts`. I have not checked it against TypeSafe's price list.

Output: `results/audit/kyotofin_request_size_summary.json`.

## Finding 5: VA withholding split

Saved results at the pinned commit: 20 models, 10 VA cases, 1,660 VA evaluation files. Four cases are married
filing jointly (va-004 to va-007). split_error means line 19a or 19b is wrong while actual 19a + 19b equals
expected 19a + 19b.

| Model | MFJ runs with split error | va-004 | va-005 | va-006 | va-007 |
|---|---:|---:|---:|---:|---:|
| openai/gpt-6-astra | 24 / 32 | 0/8 | 8/8 | 8/8 | 8/8 |
| anthropic/claude-opus-5-5 | 30 / 40 | 0/10 | 10/10 | 10/10 | 10/10 |
| anthropic/claude-fable-5-1 | 30 / 40 | 0/10 | 10/10 | 10/10 | 10/10 |

The rate is 3 of 4 MFJ runs in every reasoning and web-search configuration of all three models. For these
three models, every 19a/19b error is a split error. All 20 models make split errors, and only in va-005, va-006
and va-007 (per-model table in `finding5_va_summary.json`).

Cause, from `finding5_va_documents_summary.json`:

| Case | Expected 19a / 19b | Split implied by the name printed on each form | Modal model answer (all 20 models) |
|---|---|---|---|
| va-004 | 430 / 583 | 430 / 583 | 430 / 583 (165/165) |
| va-005 | 62 / 74 | 74 / 62 | 74 / 62 (140/167) |
| va-006 | 593 / 251 | 605 / 239 | 605 / 239 (146/165) |
| va-007 | 13 / 251 | 25 / 239 | 25 / 239 (147/165) |

`remaining_data.json` gives an explicit owner (`who_applies_to`: taxpayer, spouse or joint) for each 1099-B,
1099-INT, 1099-DIV and 1099-G. Some forms are marked joint although only the taxpayer's name is printed on them.
TaxCalcBench's expected values equal this rule in all 4 MFJ cases: owner from `remaining_data.json`, the surname
on the form otherwise, joint amounts split 50/50 with the odd dollar to the taxpayer. The joint forms that carry
VA withholding are `1099div_3` and `1099int_3` in va-005 and `1099int_1` in va-006 and va-007. The models'
modal answer follows the printed name and ignores the joint flag.

Implication: the owner of a jointly held 1099 cannot be read from the page. A document classifier that predicts
owner from page text will reproduce exactly this error.

Outputs: `results/phase1/finding5_va_runs.csv`, `finding5_va_summary.json`, `finding5_va_documents.csv`,
`finding5_va_documents_summary.json`.

## Observations that affect later phases

1. **kyotofin cannot output `not_in_this_list`.** `classifyPage` takes the argmax with `best(formA, NOT_IN_LIST)`,
   which excludes that option. Run as published, it will score 0 on the open_set tier.
2. **kyotofin defaults to `jev-latest`.** Our baselines must pass a versioned Jev model ID, which I still need to
   resolve from TypeSafe.
3. **Owner labels need a `joint` value.** The Phase 2 schema lists taxpayer | spouse | unknown. TaxCalcBench gold
   uses taxpayer, spouse and joint, and the joint case is where models fail.

## Addendum after the context update (2026-10-01)

**Key drift** (`scripts/key_drift.py`, commit `866d587`): upstream HEAD equals the pin `b933af1`; 0 TY25 keys
and 0 TY25 inputs changed. One open PR proposes key revisions: #139 changes 20 values in the ty25-ca-007 key
(including `SEPSimpleQualifiedPlans` 605 -> 1270) and edits `remaining_data.json` for ca-007 and ca-008. No
input PDF changes, so no page in the clean tier would change. Report: `results/key_drift/latest.md`.

**Leaderboard at named commits** (`scripts/tcb_leaderboard.py`, commit `54d4051`), README headline, strict, web search:

| README at | GPT-6 Sol | Opus 5.5 | GPT-6 Astra | Fable 5.1 |
|---|---:|---:|---:|---:|
| `483d94e` (last commit before 2026-09-24) | 64.00% | 62.00% | 60.00% | 46.00% |
| `1063c8d` (2026-09-24, #138) and `b933af1` (pin) | 66.00% | 64.00% | 62.00% | 48.00% |

The +2-point shift between `483d94e` and `b933af1` comes from one commit: `1063c8d` (#138), which changes the
ty25-us-008 `output.xml` and `remaining_data.json`. It is the only commit in that window that changes a TY25 key.

**kyotofin audit.** 7 findings, each with a script in `scripts/audit/`. New since the Phase 1 report:
- `eval/manifest.json` lists `form-1042-s` twice (same URL), so its 7 pages are scored twice in the blank eval.
- README says 230 first-list options and 35 absorbed schedules. The code builds 231 + `not_in_this_list` and 30
  schedules (35 including the 5 parents).
- `eval/run.ts` cannot set a model and does not record one in its results file.

## Appendix A: finding 1 band sweep

Same script and run as finding 1. Only the band size changes; 15% is the pre-registered primary.

| Band | full, bottom-up | header only, bottom-up | header only, top-down | body only |
|---:|---:|---:|---:|---:|
| 10% | 314 | 105 | 105 | 133 |
| 15% (primary) | 314 | 190 | 169 | 48 |
| 20% | 314 | 204 | 183 | 34 |
| 25% | 314 | 222 | 201 | 16 |

# LumeoTaxDoc-Bench

From the paper **Beyond the Form Number: A Cost-Aware Tiered Classifier and Benchmark for US and Indian Tax
Documents**, Arpan Mondal, OpenLumeo. Paper: https://www.researchgate.net/publication/418656672_Beyond_the_Form_Number_A_Cost-Aware_Tiered_Classifier_and_Benchmark_for_US_and_Indian_Tax_Documents

```bibtex
@misc{mondal2026beyond,
  title        = {Beyond the Form Number: A Cost-Aware Tiered Classifier and Benchmark for {US} and {Indian} Tax Documents},
  author       = {Mondal, Arpan},
  year         = {2026},
  organization = {OpenLumeo},
  howpublished = {\url{https://www.researchgate.net/publication/418656672_Beyond_the_Form_Number_A_Cost-Aware_Tiered_Classifier_and_Benchmark_for_US_and_Indian_Tax_Documents}},
  note         = {Benchmark and per-page predictions: \url{https://github.com/openlumeo/lumeo-taxdoc-bench}}
}
```

Contact: arpan@openlumeo.com

A benchmark for classifying the pages of taxpayer document packets: which form a page is, whose document it is, and
which jurisdiction issued it. It ships the page texts, gold labels, a 263-form registry, a frozen held-out
confirmation set, and per-page predictions and logs for every evaluated system, so every table can be re-scored
without an API key.

| | |
|---|---|
| Benchmark pages | 2,055 in eight tiers (train 1,062 / dev 349 / test 644) |
| Confirmation set | 365 frozen held-out pages, 308 with gold labels |
| Form registry | 263 forms plus `not_in_this_list` (`data/registry/registry_main.json`; `registry_ty2024.json` for revision_split) |
| Systems scored on test | 16 (frontier LLMs, decision models, kyotofin, Laya, regex, the OpenLumeo tiered classifier) |
| Real taxpayer data | None. Pages are synthetic or official blank forms (`data/DATA_CARD.md`) |

## Results

Accuracy is form-id accuracy per page. The 95% CIs come from a document-level bootstrap (2,000 resamples, seed
20261001). Configurations were pre-registered before any test page ran; the timeline is in `results/decisions_public.md`.

**Test split** (616 labelled pages; the 28 vita_samples pages wait for labels). Full table with cost, latency,
calibration and per-tier numbers: [`results/phase4_results.md`](results/phase4_results.md).

| System | Accuracy | 95% CI | Steady-state cost / page |
|---|---:|---|---:|
| Claude Opus 5.5 (low) | 0.9708 | [0.9585, 0.9827] | $0.00713 |
| Claude Fable 5.1 (low) | 0.9708 | [0.9589, 0.9813] | $0.01457 |
| GPT-6 Astra (low) | 0.9643 | [0.9532, 0.9760] | $0.01502 |
| Gemini 3.1 Pro preview (low) | 0.9627 | [0.9488, 0.9775] | $0.00555 |
| T1 alone | 0.9562 | [0.9395, 0.9717] | $0.0000000 |
| Cascade P2 (accuracy-matched) | 0.9529 | [0.9321, 0.9721] | $0.0001430 |
| Cascade P1 (cheapest) | 0.9497 | [0.9294, 0.9684] | $0.0000039 |
| Jev, 231 options | 0.8182 | [0.7526, 0.8620] | $0.0007765 |
| kyotofin, rejection enabled | 0.8182 | [0.7489, 0.8657] | $0.00112 |
| pplx-decider-v1-27b, 231 options | 0.8166 | [0.7520, 0.8612] | $0.0006020 |
| Clef, 231 options | 0.7435 | [0.6818, 0.7854] | $0.00391 |
| Clef-flash, 231 options | 0.7143 | [0.6585, 0.7561] | $0.00147 |
| Regex only | 0.6623 | [0.6207, 0.7119] | $0.0000000 |
| kyotofin, as published | 0.6201 | [0.4744, 0.7227] | $0.00112 |
| Laya, BM25 top-10 | 0.3588 | [0.3169, 0.4004] | $0.0000000 |
| T0 alone (abstains) | 0.3328 | [0.2823, 0.3775] | $0.0000000 |

Systems that answer from kyotofin's 231-form list score 0 on the 91 cross_border pages (Indian forms) by
construction; `results/phase4_results.md` also reports accuracy with that tier excluded. The cascade's pre-registered
objective (within 1.0 point of the best single system) was not met on test: P1 is 2.11 points below Opus 5.5
[-3.42, -0.99] and P2 is 1.79 points below [-3.05, -0.74]. What held was cost: P1 costs 1,813 times less per page
than Opus 5.5, and the local stage answered 93.8% of test pages without a paid call.

**Confirmation set** (308 pages with gold). Full report: [`results/phase5_confirmation.md`](results/phase5_confirmation.md).

| System | Accuracy | 95% CI |
|---|---:|---|
| Opus 5.5 (low) | 0.9805 | [0.9636, 0.9940] |
| GPT-6 Astra (low) | 0.9805 | [0.9643, 0.9935] |
| Cascade V1 | 0.9351 | [0.8864, 0.9726] |
| Cascade V2 | 0.9351 | [0.8842, 0.9719] |
| T1 alone | 0.8247 | [0.7500, 0.8809] |
| Jev-231 | 0.8182 | [0.7312, 0.8844] |
| pplx-decider-231 | 0.8182 | [0.7300, 0.8843] |

Primary pre-registered pair: V1 minus Opus 5.5 is -4.55 points [-9.74, -1.00]. Owner accuracy and selective
accuracy (risk-coverage) are in [`results/paper_numbers.md`](results/paper_numbers.md).

## Quick start: reproduce the tables

Scoring needs only Python 3.11 and its standard library.

```bash
git clone https://github.com/openlumeo/lumeo-taxdoc-bench.git
cd lumeo-taxdoc-bench
python3.11 scripts/score_test.py            # test split: results/phase4/e1_e2_summary.json, e1_e2_table.md
python3.11 scripts/phase4_analysis.py       # paired differences, test floor: results/phase4/analysis.json
python3.11 scripts/write_phase4_results.py  # results/phase4_results.md
python3.11 scripts/score_confirmation.py    # results/phase5_confirmation.md
python3.11 scripts/write_paper_numbers.py   # results/paper_numbers.md
```

These scripts rewrite the files under `results/` and add an entry to `results/run_log.jsonl`. On a clean clone the
regenerated reports and summaries match the released ones byte for byte. Run `git checkout -- results && rm -rf paper`
to go back.

## Score your own system

1. Read the pages. Each row of `data/manifest.csv` is one page: `item_id`, `tier`, `split`, `group_id` (the
   document packet, used as the bootstrap unit), `gold_form_id`, `owner`, `jurisdiction` and `text_path`. Use the
   `train` and `dev` splits for development and run on `test` once.
2. Answer from the registry. Valid answers are the keys of `data/registry/registry_main.json["entries"]` (for
   example `form-1040`, `form-w-2`, `in-form-16`) or `not_in_this_list`. Use `registry_ty2024.json` for the
   revision_split tier. Each entry has a label, title, revision, OMB numbers and box names you can show a model.
3. Write one JSON line per test page to `<dir>/<your_system>.jsonl`:

   ```json
   {"item_id": "clean/ty25-ca-001/1040_2024/p1", "tier": "clean", "group_id": "ty25-ca-001",
    "gold": "form-1040", "form_id": "form-1040", "confidence": 0.93, "owner": "taxpayer",
    "cost_usd": 0.0004, "latency_ms": 812}
   ```

   `item_id`, `tier`, `group_id` and `gold` (copied from `gold_form_id`) are required. `form_id` is your answer;
   an empty or missing one is scored wrong. `confidence` (0 to 1) enables ECE and risk-coverage; `owner`, `cost_usd`
   and `latency_ms` fill the owner, cost and latency columns. Pages with an empty `gold` are skipped. If a page holds
   several forms, `gold` lists them joined by `;` and any one counts as correct. When an `item_id` appears more than
   once, the last line wins.
4. Score it on its own, or copy in a released system to compare against:

   ```bash
   mkdir -p my_runs
   cp results/phase4/test_pages/llm_claude-opus-5-5.jsonl my_runs/   # optional reference row
   python3.11 scripts/score_test.py --dry-run-dir my_runs
   ```

   The table prints to the terminal and is written to `my_runs/e1_e2_table.md`, with per-tier, owner and
   calibration detail in `my_runs/e1_e2_summary.json`. The released results are not changed; the scorer only adds
   a `score_test_dryrun` entry to `results/run_log.jsonl`.

The confirmation set (`data/confirmation/`) is held out. Its scorer only scores the systems registered in
`scripts/score_confirmation.py` (`NAMES`), and it refuses to run if any present text file differs from the freeze
hashes. Use it once, after your system is final.

## Re-run the published baselines

`scripts/bench_runner.py` re-runs every released baseline with the same request shapes, error policy, budget guard
(default $25 per step, $100 cumulative) and resumable per-page outputs used for the published runs.

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/restricted_pages.py --fetch      # restore the page texts that are not redistributed
.venv/bin/python scripts/bench_runner.py --step 3 --only llm_claude-opus-5-5 --split dev
```

| Step | Systems | Keys (environment variables only) |
|---|---|---|
| 2 | `jev_all_232`, `kyotofin` | `TYPESAFE_API_KEY` (kyotofin also needs Node.js, `tools/node`, and the repo at `3e95a77` in `vendor/`) |
| 3 | `llm_claude-opus-5-5`, `llm_claude-fable-5-1` | `ANTHROPIC_API_KEY` |
| 4 | `llm_gpt-6-astra`, `llm_gemini-3.1-pro-preview` | `OPENAI_API_KEY`, `GEMINI_API_KEY` |
| 5 | `regex_only`, `laya_bm25_k10` | none (Laya server on 127.0.0.1:8088, `laya[serve]==0.3.22`) |
| 6 | `pplx_decider_all_231`, `clef_all_231`, `clef_flash_all_231` | `PERPLEXITY_API_KEY`; `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` |
| 8 | `jev_all_232`, `pplx_decider_all_231`, `llm_claude-opus-5-5`, `llm_gpt-6-astra` on the confirmation set (`--split confirmation`) | as above |

Outputs go to `results/phase4/test_pages/<system>.jsonl` and add a row to `results/cost_ledger.csv` and an entry
to `results/run_log.jsonl`. A run stops before a call that would pass its cap, or when the provider reports a
different model id. Without `restricted_pages.py --fetch`, 14 manifest pages (2 of them in test) and 47
confirmation pages have no text file and the runner cannot load them. Re-extracted pages may differ byte for byte
with other poppler or Tesseract versions; the published scores come from the released predictions.

## Repository layout

```
data/
  manifest.csv              one row per benchmark page (schema: src/corpus/schema.py)
  text/                     page texts, one file per page
  registry/                 form registries (main, ty2024)
  confirmation/             frozen held-out set: manifest, hashes, texts, label template
  DATA_CARD.md              sources, licences, tiers, labelling rules
results/
  phase4/test_pages/        per-page predictions on test, one file per system
  phase5/confirmation_pages/ per-page predictions on the confirmation set
  phase4_results.md         test results (E1 accuracy, E2 cost)
  phase5_confirmation.md    confirmation results
  paper_numbers.md          owner accuracy, risk-coverage, further rows
  decisions_public.md       pre-registration timeline: what was fixed before the test and confirmation runs
  run_log.jsonl             one entry per logged run (commit, script hash, models, cost)
  cost_ledger.csv           every paid call, by step
scripts/                    scorers, baseline runner, corpus and download scripts
src/bench/                  request builders, registry access, provider clients, regex baseline
src/baselines/              baseline implementations
```

## What is not included

- **Classifier code and settings.** The OpenLumeo tiered classifier behind P1, P2, V1 and V2 (its rules, model
  training, candidate selection, routing logic and settings) is proprietary and not released. Its per-page answers,
  confidences, owners, jurisdictions, costs and latencies ship as data and are scored like any other system; its
  steady-state cost per page ships as an aggregate (`results/phase4/cascade_cost_summary.json`).
- **61 page texts** whose sources may not be redistributed (state forms, university and TRACES samples).
  `scripts/restricted_pages.py --fetch` downloads and re-extracts them and checks each against
  `data/restricted_text_hashes.csv`. Scoring does not need them.
- **vita_samples and D1 labels.** Both wait for two independent labellers; until then those pages are excluded
  from scoring. See `RELEASE_NOTES.md` for the D1 licence note.

## Licences

Code: Apache-2.0 (`LICENSE`). OpenLumeo-generated pages, predictions and logs: CC-BY-4.0 (`LICENSE-DATA`). Third-party
material and attributions: `NOTICE` and `data/DATA_CARD.md`.

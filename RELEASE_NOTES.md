# Release notes

## v1.0

Accompanies the paper "Beyond the Form Number: A Cost-Aware Tiered Classifier and Benchmark for US and Indian Tax
Documents" (Arpan Mondal, OpenLumeo; https://www.researchgate.net/publication/418656672_Beyond_the_Form_Number_A_Cost-Aware_Tiered_Classifier_and_Benchmark_for_US_and_Indian_Tax_Documents). Repository:
https://github.com/openlumeo/lumeo-taxdoc-bench. Contact: arpan@openlumeo.com.

- Code: Apache-2.0 (`LICENSE`). OpenLumeo-generated pages and all per-page predictions and logs: CC-BY-4.0
  (`LICENSE-DATA`). Third-party material: `NOTICE`.
- History starts here; the research history is kept in a separate private repository.
- **Confirmation set, part D1.** The 36 IRS pages of D1 (IRS Understanding Taxes fictional forms and Form 6744
  Rev. 10-2026 facsimile pages) are included because IRS works are in the public domain. The frozen confirmation
  manifest (`data/confirmation/manifest.csv`, freeze commit recorded in `results/decisions_public.md`) lists the licence of
  every D1 row as "not redistributed"; that file is left unchanged so its freeze hash stays valid, and this note
  overrides it for the IRS rows only. The 21 university and TRACES pages of D1 are not included.
- **Not included, re-created locally:** 61 page-text files (14 state-form pages in the test corpus, 26 state-form pages
  and 21 university/TRACES sample pages in the confirmation set). Run `python scripts/restricted_pages.py --fetch`
  to download the sources and re-extract them; the script checks each page against `data/restricted_text_hashes.csv`.
  Scoring does not need these files: the scorers verify the hashes of the text files that are present and score every
  page from the released predictions and gold labels.
- **Classifier.** The OpenLumeo tiered classifier's code and settings (rules, model training, candidate selection,
  routing logic) are proprietary and not released. Its per-page outputs ship as data with the fields `item_id`,
  `system`, `tier`, `group_id`, `gold`, `form_id`, `confidence`, `owner`, `jurisdiction`, `cost_usd` and `latency_ms`
  (`results/phase4/test_pages/cascade_P1.jsonl`, `cascade_P2.jsonl`, `t0_only.jsonl`, `t1_only.jsonl`;
  `results/phase5/confirmation_pages/cascade_V1.jsonl`, `cascade_V2.jsonl`, `t1_only.jsonl`). Development-split
  components, sweeps and per-call records are not released. The steady-state cost per page of P1 and P2 ships as an
  aggregate in `results/phase4/cascade_cost_summary.json`, which `scripts/score_test.py` reads.
- **regex_only.** `src/bench/regex_baseline.py` reproduces the released regex_only labels on all 644 test pages; the
  released confidences (1.0 or 0.5) come from the classifier's identifier rules and ship as data.
- **Laya.** The per-page BM25 top-10 shortlists Laya answered from are in `results/phase4/laya_shortlists.jsonl`;
  `scripts/bench_runner.py --step 5 --only laya_bm25_k10` re-runs Laya on them.

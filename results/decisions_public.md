# Pre-registration timeline (public)

This file records what was fixed, and when, before the held-out test split and the confirmation set were evaluated.
It replaces the internal decisions log, which also holds the classifier's settings; those settings are proprietary and
are not part of this release. Times are UTC. Commit hashes refer to the authors' private development repository; the
public repository has a fresh history, so the hashes here cannot be checked out from it. Every run in
`results/run_log.jsonl` carries the commit it ran at.

## Objective (fixed 2026-10-01 10:19, commit `6c45fd6`, before any test data was used)

The classifier's configuration is chosen on the dev split (349 pages) only. The objective: the lowest mean cost per
page on dev, subject to dev form accuracy within 1.0 percentage point of the best single system's dev accuracy. The
full cost-accuracy curve of the dev sweep is kept. The chosen configuration is written down and committed before any
test page is run, and the test split is run once at that configuration, with no re-tuning after any test result.

A second configuration was added before the test run: the lowest-cost dev configuration that reaches the best dev
accuracy in the sweep ("accuracy-matched"). Both are reported on test whatever the outcome.

## Before the test run

| When (UTC) | Commit | What was fixed |
|---|---|---|
| 2026-10-01 10:19 | `6c45fd6` | Objective above; owner accuracy headline on degraded and substitute pages (clean pages are a consistency check); low effort for every direct LLM baseline. |
| 2026-10-01 10:40 | `558b9b6` | Five-step run plan with a $25 budget guard per step; one test run at the pre-registered configuration. |
| 2026-10-01 10:53 | `c09abd6` | P1 ("cheapest") chosen on dev and committed. Dev accuracy 0.9857 against a floor of 0.9843 (best single system on dev: Claude Opus 5.5, 0.9943). |
| 2026-10-01 11:10 | `e368740` | P2 ("accuracy-matched") committed, dev accuracy 0.9943. Cost accounting fixed: measured and steady-state columns, one serial cache-warming call per model and registry prefix. Gemini 3.1 Pro preview added as a baseline row. |
| 2026-10-01 17:50 | `861ae01` | First test call (step 2). |

Later changes that did not touch the classifier: Gemini 2.5 Pro was dropped because its API returned HTTP 404 for
new users on every page (2026-10-01, `e526160`); the order of the remaining steps changed so that P1, P2 and the free
systems ran before the Gemini row completed (2026-10-01, `74ea61f`). Three decision models (pplx-decider-v1-27b, Clef,
Clef-flash) were added as untuned baselines on 2026-10-05 (`945d134`); the test split had been scored by then, but
these baselines have no settings to tune.

## Before the confirmation run

| When (UTC) | Commit | What was fixed |
|---|---|---|
| 2026-10-05 07:35 | `945d134` | A later design (V1, V2) may be tuned on dev only and is never evaluated on the test split, whose results were known. Its confirmation is a new held-out set. V1 and V2 are chosen with the same objective as P1 and P2. |
| 2026-10-05 08:29 | `7553fd9` | V1 and V2 chosen on dev and committed (V1 dev 0.9857, V2 dev 0.9943). |
| 2026-10-05 12:44 | `9302298` | Purpose and primary analysis of the confirmation set: a check for large regressions on unseen material, analysed as paired differences on identical pages with document-level bootstrap 95% CIs (V1 and V2 against Claude Opus 5.5 and Jev-231, V1 against T1 alone); absolute accuracy second. Expected CI widths logged before evaluation. |
| 2026-10-05 12:48 | `342339b` | Generator for the new synthetic layouts (part D2) frozen. |
| 2026-10-05 12:49 | `17d8114` | Confirmation set frozen: 365 pages; `data/confirmation/manifest.csv` SHA-256 `25a75be6048406929efc79d850ab600bf8629e7381c84a8ebc275d732c84b523`; per-file SHA-256 in `data/confirmation/hashes.csv`. Nothing after this commit changed the frozen pages. |
| 2026-10-05 12:49 | `c7b9b52` | First confirmation call. Every system ran once on the frozen pages. |

308 of the 365 frozen pages have gold labels. The 57 public sample pages (part D1) are scored only when two human
labellers' files exist; the 28 vita_samples pages wait for labels in the same way.

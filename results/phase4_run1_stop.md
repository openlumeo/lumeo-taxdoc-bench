# Test run 1 (steps 2-5): stopped on provider account errors (2026-10-01)

No budget or model-id guard fired. Steps 2-4 ran to the end of their page lists, but three providers rejected calls
for account reasons, and the runner (`scripts/test_run.py` as of `861ae01`) recorded those as failed pages instead of
stopping. Step 5 was not started (the run script was stopped by hand after step 3's Anthropic errors were found).

| Step | System | Done | Not run | Cause (first error) | Spent (ledger) |
|---|---|---:|---:|---|---:|
| 2 | jev_all_232, kyotofin | 644, 644 | 0 | none | $1.2198 |
| 3 | Claude Opus 5.5 | 644 | 0 | none | $7.4788 (step) |
| 3 | Claude Fable 5.1 | 138 | 506 | HTTP 400 "credit balance is too low" (Anthropic) | |
| 4 | GPT-6 Astra | 564 | 80 | HTTP 429 tokens-per-minute limit (500k TPM), 6 workers | $9.2308 (step) |
| 4 | gemini-2.5-pro | 0 | 644 | HTTP 404 "no longer available to new users" | |
| 4 | gemini-3.1-pro-preview | 73 | 571 | HTTP 429 RESOURCE_EXHAUSTED quota (566), 503 (5) | |
| 5 | cascade P1/P2, free systems | 0 | 644 | not started | $0 |

Rejected calls are not billed; the ledger counts successful calls only. Cumulative ledger: $23.0485.
The Gemini model list on this key still names `models/gemini-2.5-pro` (`scripts/select_gemini.py`), but every
generateContent call to it returns 404. gemini-3.1-pro-preview reported its version as `gemini-3.1-pro-preview`
(no dated suffix).

Runner changes before any resume (commit below): account errors (billing, quota, 401/403/404) stop the step with no
page row written; rate-limit and 5xx errors retry with backoff (5 to 90 s, 5 retries) and stop the step if still
failing; workers per provider: Anthropic 6, OpenAI 3, Gemini 2; the $25 cap counts earlier ledger rows of the same
step; a resume checks the model id against the first stored answer. The scorer marks a system INCOMPLETE while any
page has an account or capacity error. Resume cost estimate: `results/phase4/resume_estimate.json`
(`scripts/estimate_resume.py`).

## Resume sessions (2026-10-01 UTC)

- Resume 1 (18:23 to 18:36): key presence check passed for all four providers. Fable 5.1 finished its 506 pages and
  GPT-6 Astra its 80; every answer in both sessions reports the same model id as the first stored answer
  (`claude-fable-5-1`, `gpt-6-astra`). gemini-3.1-pro-preview ran 48 pages, then the runner stopped on a 429 that
  it wrongly treated as an account error (the message mentions "billing"). A one-line probe succeeded minutes later
  (ledger row `gemini_quota_probe`, $0.0011), so that 429 was a per-minute limit. Fixed in `cf4877d`: Gemini 429s
  retry; 1 Gemini worker.
- Resume 2 (18:39 to 18:50): gemini-3.1-pro-preview ran 106 more pages (227 of 644 done), then failed through all 5
  retries. A probe (rejected, not billed) returned quota `GenerateRequestsPerDayPerProjectPerModel` = 250 for
  `gemini-3.1-pro`, retry delay 18,555 s. Step 5 did not start (stop rule).
- Spent by step (ledger): step 2 $1.2198, step 3 $14.3522, step 4 $11.5071. Cumulative ledger $32.1993.
  Remaining: 417 Gemini pages, estimate $2.10 (`results/phase4/resume_estimate.json`); step 5 estimate $0.03.

## Gemini completion (2026-10-05 UTC)

gemini-3.1-pro-preview finished all 644 pages on 2026-10-05 06:33Z. Pages by UTC date: Oct 1 227, Oct 2 254, Oct 3 16,
Oct 4 127, Oct 5 20; from two keys of one project (keys 2 and 4 produced no pages: key 2 shares the quota; key 4's
project is on the free tier). Every answer reports `gemini-3.1-pro-preview`. Interruptions after Oct 2: machine sleep
(a request hung for hours: 180 s client timeout added), DNS failures after wake (recorded as page failures, then
reclassified as transient and rerun), and HTTP 402 "prepayment credits are depleted" (account stop; user added
credit). Scores: `results/phase4_results.md`.

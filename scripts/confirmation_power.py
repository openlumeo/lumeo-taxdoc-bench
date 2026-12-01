"""Expected 95% CI half-width on the confirmation set, before any evaluation (CHECKPOINT 5b).

Binomial half-width 1.96 * sqrt(p(1-p)/n) at p = 0.95, inflated by the design effect observed on the test split
(ratio of P1's document-bootstrap CI half-width to its binomial half-width, results/phase4/e1_e2_summary.json).
n = pages built so far (data/confirmation/parts/*.csv) plus the proposed D2 (110, results/confirmation_specs.md) and
E (28 vita_samples pages, once labelled). Output: results/phase4/confirmation_power.json.
"""
import csv
import glob
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402


def main():
    started = now()
    parts = {os.path.basename(p)[:-4]: sum(1 for _ in csv.DictReader(open(p)))
             for p in glob.glob(os.path.join(ROOT, "data", "confirmation", "parts", "*.csv"))}
    S = json.load(open(os.path.join(ROOT, "results", "phase4", "e1_e2_summary.json")))["systems"]["cascade_P1"]
    p, n_t = S["accuracy"], S["pages_scored"]
    deff = ((S["accuracy_ci95"][1] - S["accuracy_ci95"][0]) / 2) / (1.96 * math.sqrt(p * (1 - p) / n_t))
    out = {"pages_by_part": parts, "design_effect_from_test": round(deff, 3), "scenarios": {}}
    for name, n in (("A-D1 built", sum(parts.values())), ("A-D (D2 as specified, +110)", sum(parts.values()) + 110),
                    ("A-E (+28 vita)", sum(parts.values()) + 138)):
        hw = 1.96 * math.sqrt(0.95 * 0.05 / n)
        out["scenarios"][name] = {"pages": n, "binomial_half_width_pts": round(100 * hw, 2),
                                  "expected_half_width_pts": round(100 * hw * deff, 2)}
    path = os.path.join(ROOT, "results", "phase4", "confirmation_power.json")
    json.dump(out, open(path, "w"), indent=2)
    log_run("confirmation_power", started, __file__, [os.path.relpath(path, ROOT)])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

"""Cross-fitting folds for E3 (CHECKPOINT 2 decision 2): 5 folds over the 50 TaxCalcBench TY25 cases, stratified by
state (each state's 10 cases are shuffled with a seeded RNG and dealt 2 per fold). Every tuned cascade component
(the classifier's fitted settings) is fit once per fold on the other 4 folds; a case's condition-B labels come
from the model of the fold that holds it. Writes results/folds/case_folds.csv.
"""
import csv
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402
from src.common.tcb import iter_files  # noqa: E402
from src.corpus.splits import SEED, tcb_case_splits  # noqa: E402

K = 5


def main():
    started = now()
    cases = sorted({c for c, _, _ in iter_files()})
    split = tcb_case_splits(cases)
    by_state = {}
    for c in cases:
        by_state.setdefault(c.split("-")[1], []).append(c)
    rows = []
    for st, cs in sorted(by_state.items()):
        cs = cs[:]
        random.Random(f"{SEED}-folds-{st}").shuffle(cs)
        for i, c in enumerate(cs):
            rows.append({"case": c, "state": st, "fold": i % K, "split": split[c]})
    rows.sort(key=lambda r: r["case"])
    os.makedirs(os.path.join(ROOT, "results", "folds"), exist_ok=True)
    out = os.path.join(ROOT, "results", "folds", "case_folds.csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["case", "state", "fold", "split"])
        w.writeheader()
        w.writerows(rows)
    log_run("make_folds", started, __file__, [os.path.relpath(out, ROOT)])
    from collections import Counter
    print(Counter((r["fold"], r["state"]) for r in rows).most_common(3), Counter(r["fold"] for r in rows))


if __name__ == "__main__":
    main()

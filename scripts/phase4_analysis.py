"""Post-hoc analysis of the test outputs (no API calls, no change to any setting or reported metric).

1. Paired bootstrap of accuracy differences (same pages, documents resampled by group_id, 2,000 resamples, seeded
   per pair from 20261001): P1 and P2 against Claude Opus 5.5, Claude Fable 5.1, GPT-6 Astra, Gemini 3.1 Pro preview
   and T1 alone.
2. Paired differences of P1 and P2 against the 231-option decision models with cross_border excluded (those
   models cannot answer Indian forms by construction).
3. Test floor check: the pre-registered objective's floor (best single system - 1.0 pt) evaluated on test, for
   comparison with the dev margin.
4. "Attention:" pages: IRS 1098/1099 PDFs open with a generic notice about Copy A that is the same text for every form;
   the gold labels it with the file's form. Counts of these pages and of errors on them. A sensitivity accuracy without
   these pages is reported as POST-HOC; the pre-registered metric is unchanged.
Output: results/phase4/analysis.json.
"""
import collections
import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402

IN = os.path.join(ROOT, "results", "phase4", "test_pages")
SEED, B = 20261001, 2000
STRONG = ["llm_claude-opus-5-5", "llm_claude-fable-5-1", "llm_gpt-6-astra", "llm_gemini-3.1-pro-preview", "t1_only"]


def load(name):
    d = {}
    for l in open(os.path.join(IN, f"{name}.jsonl")):
        o = json.loads(l)
        d[o["item_id"]] = o
    return d


def ok(o):
    return bool(o.get("form_id")) and o["form_id"] in o["gold"].split(";")


def paired(a, b, ids, rng):
    groups = collections.defaultdict(list)
    for i in ids:
        groups[a[i]["group_id"]].append(ok(a[i]) - ok(b[i]))
    g = list(groups.values())
    obs = sum(map(sum, g)) / len(ids)
    stats = []
    for _ in range(B):
        s = [g[rng.randrange(len(g))] for _ in g]
        stats.append(sum(map(sum, s)) / sum(map(len, s)))
    stats.sort()
    return {"diff_pts": round(100 * obs, 2), "ci95_pts": [round(100 * stats[int(0.025 * B)], 2),
                                                          round(100 * stats[int(0.975 * B) - 1], 2)]}


def main():
    started = now()
    man = {r["item_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "data", "manifest.csv")))}
    sys_ = {n: load(n) for n in ["cascade_P1", "cascade_P2"] + STRONG + ["jev_all_232"]}
    ids = sorted(i for i, o in sys_["cascade_P1"].items() if o["gold"])
    out = {"paired_vs": {}, "test_floor": {}, "attention_pages": {}}
    for p in ("cascade_P1", "cascade_P2"):
        out["paired_vs"][p] = {s: paired(sys_[p], sys_[s], ids, random.Random(f"{SEED}-{p}-{s}")) for s in STRONG}
    # cascade vs the 231-option decision models on the pages they can answer (cross_border excluded: not in their list)
    xcb = [i for i in ids if sys_["cascade_P1"][i]["tier"] != "cross_border"]
    dm = {n: load(n) for n in ("jev_all_232", "pplx_decider_all_231", "clef_all_231", "clef_flash_all_231")}
    out["paired_vs_excl_cross_border"] = {p: {n: paired(sys_[p], dm[n], xcb, random.Random(f"{SEED}-{p}-{n}-xcb"))
                                              for n in dm} for p in ("cascade_P1", "cascade_P2")}
    out["paired_vs_excl_cross_border_pages"] = len(xcb)
    acc = {n: sum(ok(d[i]) for i in ids) / len(ids) for n, d in sys_.items()}
    best = max(STRONG, key=acc.get)
    floor = acc[best] - 0.01
    out["test_floor"] = {"best_single_on_test": best, "best_accuracy": round(acc[best], 4), "floor": round(floor, 4),
                         **{p: {"accuracy": round(acc[p], 4), "margin_pts": round(100 * (acc[p] - floor), 2)}
                            for p in ("cascade_P1", "cascade_P2")},
                         "dev": {"cascade_P1_margin_pts": 0.14}}
    att = [i for i in ids if os.path.exists(os.path.join(ROOT, man[i]["text_path"]))  # absent: not redistributed
           and open(os.path.join(ROOT, man[i]["text_path"]), encoding="utf-8").read().strip().startswith("Attention:")]
    out["attention_pages"]["pages"] = len(att)
    out["attention_pages"]["by_tier"] = dict(collections.Counter(man[i]["tier"] for i in att))
    out["attention_pages"]["errors_on_them"] = {n: sum(not ok(d[i]) for i in att) for n, d in sys_.items()}
    keep = [i for i in ids if i not in set(att)]
    out["attention_pages"]["POSTHOC_accuracy_without_attention_pages"] = {
        n: round(sum(ok(d[i]) for i in keep) / len(keep), 4) for n, d in sys_.items()}
    out["attention_pages"]["note"] = ("POST-HOC sensitivity only; the pre-registered metric scores every page.")
    path = os.path.join(ROOT, "results", "phase4", "analysis.json")
    json.dump(out, open(path, "w"), indent=2)
    log_run("phase4_analysis", started, __file__, [os.path.relpath(path, ROOT)])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

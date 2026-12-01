"""Score the frozen confirmation set (freeze commit in results/decisions_public.md). No API calls.

1. Integrity: every text file's SHA-256 must match data/confirmation/hashes.csv, else stop.
2. Gold: the frozen manifest's gold (parts A, B, C, D2). D1 gold is added only when both labeller files exist
   (data/confirmation/labels_<initials>.csv): a page counts when both labellers give the same form id; disagreements
   are listed and excluded; Cohen's kappa on form_id is reported. Part E (vita_samples) is scored the same way when its
   two label files exist.
3. Primary analysis (pre-registered): paired differences on identical pages with document-level bootstrap 95% CIs
   (2,000 resamples, seeded per pair): V1 - Opus 5.5, V2 - Opus 5.5, V1 - Jev-231, V2 - Jev-231, V1 - T1 alone. Pairs
   with the 231-option systems exclude Indian-form pages (jurisdiction IN), which their list cannot answer.
   Secondary: accuracy per system and per part, with CIs.
Outputs: results/phase5/confirmation_summary.json, results/phase5_confirmation.md.
"""
import collections
import csv
import glob
import hashlib
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402

CONF = os.path.join(ROOT, "data", "confirmation")
IN = os.path.join(ROOT, "results", "phase5", "confirmation_pages")
SEED, B = 20261001, 2000
NAMES = {"cascade_V1": "V1", "cascade_V2": "V2", "t1_only": "T1 alone", "jev_all_232": "Jev-231",
         "pplx_decider_all_231": "pplx-decider-231", "llm_claude-opus-5-5": "Opus 5.5 (low)",
         "llm_gpt-6-astra": "GPT-6 Astra (low)"}
PAIRS = [("cascade_V1", "llm_claude-opus-5-5"), ("cascade_V2", "llm_claude-opus-5-5"), ("cascade_V1", "jev_all_232"),
         ("cascade_V2", "jev_all_232"), ("cascade_V1", "t1_only")]
LIST231 = {"jev_all_232", "pplx_decider_all_231"}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def ok(label, gold):
    return bool(label) and label in gold.split(";")


def boot(groups, rng):
    g = list(groups.values())
    st = sorted(sum(map(sum, s)) / sum(map(len, s)) for s in ([g[rng.randrange(len(g))] for _ in g] for _ in range(B)))
    return [st[int(0.025 * B)], st[int(0.975 * B) - 1]]


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def labels(pattern):
    files = sorted(f for f in glob.glob(pattern) if not f.endswith("labels_template.csv"))
    if len(files) < 2:
        return None, {"label_files": len(files)}
    a, b = ({r["item_id"]: r["form_id"].strip() for r in csv.DictReader(open(f)) if r.get("form_id")} for f in files[:2])
    common = sorted(set(a) & set(b))
    agree = {i: a[i] for i in common if a[i] == b[i]}
    return agree, {"label_files": len(files), "pages_both": len(common), "agree": len(agree),
                   "disagree": [i for i in common if a[i] != b[i]],
                   "kappa_form_id": round(kappa([a[i] for i in common], [b[i] for i in common]), 3) if common else None}


def main():
    started = now()
    man = {r["item_id"]: r for r in csv.DictReader(open(os.path.join(CONF, "manifest.csv")))}
    # verify every text file that is present; files that are not redistributed may be absent (fetch them with
    # scripts/restricted_pages.py); absent pages are still scored from the released predictions and gold
    texts = [r for r in csv.DictReader(open(os.path.join(CONF, "hashes.csv"))) if r["kind"] == "text"]
    present = [r for r in texts if os.path.exists(os.path.join(ROOT, r["path"]))]
    bad = [r["path"] for r in present if sha(os.path.join(ROOT, r["path"])) != r["sha256"]]
    if bad:
        raise SystemExit(f"integrity check failed: {len(bad)} text files differ from the freeze, e.g. {bad[:3]}")
    integrity = (f"{len(present)} of {len(texts)} text files present and matching the freeze hashes"
                 + (f"; {len(texts) - len(present)} not present (not redistributed)" if len(present) < len(texts) else ""))
    gold = {i: r["gold_form_id"] for i, r in man.items() if r["gold_form_id"]}
    d1, d1_info = labels(os.path.join(CONF, "labels_*.csv"))
    if d1:
        gold.update({i: g for i, g in d1.items() if i in man})
    sysout = {}
    for f in sorted(glob.glob(os.path.join(IN, "*.jsonl"))):
        name = os.path.basename(f)[:-6]
        if name not in NAMES:
            continue
        last = {}
        for l in open(f):
            o = json.loads(l)
            last[o["item_id"]] = o
        if len(last) == len(man) and all("error" not in o for o in last.values()):
            sysout[name] = {i: o.get("form_id") for i, o in last.items()}
    out = {"integrity": "all text files match the freeze hashes" if "not present" not in integrity else integrity, "pages_frozen": len(man), "pages_with_gold": len(gold),
           "d1_labels": d1_info, "systems_complete": sorted(sysout), "systems": {}, "pairs": {}}
    for name, pred in sysout.items():
        ids = sorted(gold)
        groups = collections.defaultdict(list)
        for i in ids:
            groups[man[i]["group_id"]].append(ok(pred[i], gold[i]))
        per_part = {}
        for part in sorted({man[i]["tier"] for i in ids}):
            pi = [i for i in ids if man[i]["tier"] == part]
            per_part[part] = {"n": len(pi), "accuracy": round(sum(ok(pred[i], gold[i]) for i in pi) / len(pi), 4)}
        out["systems"][name] = {"accuracy": round(sum(ok(pred[i], gold[i]) for i in ids) / len(ids), 4),
                                "ci95": [round(x, 4) for x in boot(groups, random.Random(f"{SEED}-conf-{name}"))],
                                "pages": len(ids), "per_part": per_part}
    for a, b in PAIRS:
        if a not in sysout or b not in sysout:
            out["pairs"][f"{NAMES[a]} - {NAMES[b]}"] = "pending: system not run yet"
            continue
        ids = [i for i in sorted(gold) if not (b in LIST231 and man[i]["jurisdiction"] == "IN")]
        groups = collections.defaultdict(list)
        for i in ids:
            groups[man[i]["group_id"]].append(ok(sysout[a][i], gold[i]) - ok(sysout[b][i], gold[i]))
        lo, hi = boot(groups, random.Random(f"{SEED}-conf-{a}-{b}"))
        out["pairs"][f"{NAMES[a]} - {NAMES[b]}"] = {
            "pages": len(ids), "diff_pts": round(100 * sum(map(sum, groups.values())) / len(ids), 2),
            "ci95_pts": [round(100 * lo, 2), round(100 * hi, 2)], "excludes_IN_pages": b in LIST231,
            "a_wrong_b_right": sum(1 for i in ids if ok(sysout[b][i], gold[i]) and not ok(sysout[a][i], gold[i])),
            "a_right_b_wrong": sum(1 for i in ids if ok(sysout[a][i], gold[i]) and not ok(sysout[b][i], gold[i]))}
    # where the cascade loses each primary pair: discordant pages (cascade wrong, other right) by part, layout or source,
    # and the cascade's answer
    raw = {}
    for v in ("cascade_V1", "cascade_V2"):
        if os.path.exists(os.path.join(IN, f"{v}.jsonl")):
            raw[v] = {json.loads(l)["item_id"]: json.loads(l) for l in open(os.path.join(IN, f"{v}.jsonl"))}
    out["loss_breakdown"] = {}
    for a, b in PAIRS:
        if a in raw and b in sysout:
            lose = [i for i in sorted(gold) if not (b in LIST231 and man[i]["jurisdiction"] == "IN")
                    and ok(sysout[b][i], gold[i]) and not ok(sysout[a][i], gold[i])]
            out["loss_breakdown"][f"{NAMES[a]} - {NAMES[b]}"] = dict(collections.Counter(
                f"{man[i]['tier']}|{man[i]['variant'] or man[i]['group_id']}|{raw[a][i]['form_id']}"
                for i in lose))
    if "cascade_V1" in sysout and "cascade_V2" in sysout:
        out["v1_v2_same_answer_on_gold_pages"] = sum(sysout["cascade_V1"][i] == sysout["cascade_V2"][i] for i in gold)
    os.makedirs(os.path.join(ROOT, "results", "phase5"), exist_ok=True)
    path = os.path.join(ROOT, "results", "phase5", "confirmation_summary.json")
    json.dump(out, open(path, "w"), indent=2)
    md = ["# Confirmation set results (generated by `scripts/score_confirmation.py`)", "",
          f"Frozen pages {len(man)}; scored pages with gold {len(gold)} (D1 labels: {d1_info}). Integrity: "
          f"{out['integrity']}.", "", "## Primary analysis: paired differences (points, document bootstrap 95% CI)", "",
          "| Pair | Pages | Difference | 95% CI | A wrong, B right | A right, B wrong |", "|---|---:|---:|---|---:|---:|"]
    for k, v in out["pairs"].items():
        md.append(f"| {k} | " + (f"{v['pages']} | {v['diff_pts']:+.2f} | [{v['ci95_pts'][0]:+.2f}, {v['ci95_pts'][1]:+.2f}] | "
                                 f"{v['a_wrong_b_right']} | {v['a_right_b_wrong']} |" if isinstance(v, dict) else f"{v} | | | | |"))
    md += ["", "## Secondary: accuracy", "", "| System | Pages | Accuracy | 95% CI |", "|---|---:|---:|---|"]
    for n, v in out["systems"].items():
        md.append(f"| {NAMES[n]} | {v['pages']} | {v['accuracy']:.4f} | [{v['ci95'][0]:.4f}, {v['ci95'][1]:.4f}] |")
    open(os.path.join(ROOT, "results", "phase5_confirmation.md"), "w").write("\n".join(md) + "\n")
    log_run("score_confirmation", started, __file__, [os.path.relpath(path, ROOT), "results/phase5_confirmation.md"])
    print("\n".join(md))


if __name__ == "__main__":
    main()

"""E1/E2 scoring of the test-split outputs of scripts/test_run.py (no API calls).

Per system, on test pages with a gold label (vita_samples are excluded until both label files exist):
  accuracy with a bootstrap 95% CI (documents resampled by group_id, 2,000 resamples, seed 20261001); per-tier
  accuracy with the same CI; macro-F1 over gold classes; answered share and precision on answered pages; ECE (10 bins,
  pages with a confidence); risk-coverage curve, AURC and accuracy at 90% and 95% coverage (pages ranked by confidence,
  missing confidence ranked last); owner accuracy where the gold owner is known (owner_source page or intake);
  seen-layout slice (layout_seen=true); errors (failed calls, scored wrong).
  Cost per page in two columns (src/common/costs.py): measured, and steady-state; latency p50 and p95.
kyotofin is reported as two systems from the same calls: published (best() skips not_in_this_list) and
rejection-enabled (argmax over all options); both carry the same per-page cost.
The tiered classifier's released per-page files carry no per-call records, so its steady-state cost per page is read
from results/phase4/cascade_cost_summary.json (an aggregate written when the predictions were released); its measured
cost is recomputed from the per-page cost_usd field like every other system.
Outputs: results/phase4/e1_e2_summary.json, results/phase4/e1_e2_table.md.
"""
import collections
import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.costs import prefix_sizes, steady_state_cost  # noqa: E402
from src.common.runlog import ROOT, log_run, now  # noqa: E402

IN = os.path.join(ROOT, "results", "phase4", "test_pages")
SEED, B = 20261001, 2000
CASCADE_COST = os.path.join(ROOT, "results", "phase4", "cascade_cost_summary.json")


NOT_RUN = ("credit balance is too low", "insufficient_quota", "no longer available", "RESOURCE_EXHAUSTED", "429",
           "503", "529", "404 NOT_FOUND", "RateLimitError", "overloaded", "UNAVAILABLE", "ConnectError", "ConnectTimeout", "ReadTimeout", "WriteTimeout", "RemoteProtocolError", "nodename nor servname", "Temporary failure in name resolution", "Network is unreachable")


def not_run(o):
    """Account or capacity errors: the page never reached the model, so the system is incomplete, not wrong."""
    return "error" in o and any(a in o["error"] for a in NOT_RUN)


def ok(o):
    return bool(o.get("form_id")) and o["form_id"] in o["gold"].split(";")


def boot_ci(rows, rng):
    by = collections.defaultdict(list)
    for o in rows:
        by[o["group_id"]].append(ok(o))
    groups = list(by.values())
    if not groups:
        return None
    stats = []
    for _ in range(B):
        s = [groups[rng.randrange(len(groups))] for _ in groups]
        n = sum(len(g) for g in s)
        stats.append(sum(sum(g) for g in s) / n)
    stats.sort()
    return [round(stats[int(0.025 * B)], 4), round(stats[int(0.975 * B) - 1], 4)]


def macro_f1(rows):
    gold = [o["gold"].split(";")[0] for o in rows]
    pred = [(o["gold"].split(";")[0] if ok(o) else (o.get("form_id") or "<none>")) for o in rows]
    f1 = []
    for c in sorted(set(gold)):
        tp = sum(1 for g, p in zip(gold, pred) if g == c and p == c)
        fp = sum(1 for g, p in zip(gold, pred) if g != c and p == c)
        fn = sum(1 for g, p in zip(gold, pred) if g == c and p != c)
        f1.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
    return round(sum(f1) / len(f1), 4)


def ece(rows):
    xs = [(min(1.0, max(0.0, float(o["confidence"]))), ok(o)) for o in rows if o.get("confidence") is not None]
    if not xs:
        return None
    bins = collections.defaultdict(list)
    for c, h in xs:
        bins[min(9, int(c * 10))].append((c, h))
    return round(sum(len(b) / len(xs) * abs(sum(c for c, _ in b) / len(b) - sum(h for _, h in b) / len(b))
                     for b in bins.values()), 4)


def risk_coverage(rows):
    rk = sorted(rows, key=lambda o: -(float(o["confidence"]) if o.get("confidence") is not None else -1.0))
    n, correct, curve = len(rk), 0, []
    for i, o in enumerate(rk, 1):
        correct += ok(o)
        curve.append((i / n, correct / i))
    aurc = sum(1 - a for _, a in curve) / n
    at = {}
    for cov in (0.9, 0.95):
        k = max(1, int(round(cov * n)))
        at[f"accuracy_at_{int(cov * 100)}pct_coverage"] = round(curve[k - 1][1], 4)
    return round(aurc, 4), at


def pct(xs, q):
    xs = sorted(xs)
    return xs[max(0, int(q * len(xs)) - 1)] if xs else None


def load_system(name):
    last = {}
    for l in open(os.path.join(IN, f"{name}.jsonl")):
        o = json.loads(l)
        last[o["item_id"]] = o
    return list(last.values())


def calls_of(o):
    if o.get("model") and o.get("input_tokens") is not None:
        return [{k: o.get(k) for k in ("model", "prefix", "input_tokens", "output_tokens", "cache_read", "cache_write",
                                       "cost_usd")}]
    return []


def main():
    global IN
    started = now()
    out_dir = os.path.join(ROOT, "results", "phase4")
    if len(sys.argv) == 3 and sys.argv[1] == "--dry-run-dir":  # code check on dry-run outputs; writes there, not to results
        IN = out_dir = os.path.abspath(sys.argv[2])
    man = {r["item_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "data", "manifest.csv")))}
    cascade_cost = json.load(open(CASCADE_COST)) if os.path.exists(CASCADE_COST) else {}
    systems = {}
    for f in sorted(os.listdir(IN)):
        name = f[:-6]
        if not f.endswith(".jsonl"):
            continue
        rows = load_system(name)
        if name == "kyotofin":
            for v in ("published", "rejection"):
                systems[f"kyotofin_{v}"] = [{**o, "form_id": o.get(f"form_id_{v}"),
                                              "confidence": o.get("published_confidence" if v == "published" else "rejection_p")}
                                             for o in rows]
        else:
            systems[name] = rows
    out = {}
    for name, rows in systems.items():
        sizes = prefix_sizes(c for o in rows for c in calls_of(o) if c.get("model"))
        for o in rows:
            cs = [c for c in calls_of(o) if c.get("model")]
            o["_ss"] = sum(steady_state_cost(c, sizes) for c in cs) if cs else (o.get("cost_usd") or 0.0)
        missing = sum(1 for o in rows if not_run(o))
        lab = [o for o in rows if o["gold"]]
        xcb = [o for o in lab if o["tier"] != "cross_border"]  # second column: 231-option lists hold no Indian forms
        pending = len(rows) - len(lab)
        tiers = sorted({o["tier"] for o in lab})
        aurc, at = risk_coverage(lab)
        own = [o for o in lab if man[o["item_id"]]["owner_source"] in ("page", "intake") and o.get("owner")]
        seen = [o for o in lab if man[o["item_id"]]["layout_seen"] == "true"]
        answered = [o for o in lab if o.get("form_id")]
        lat = [o["latency_ms"] for o in rows if o.get("latency_ms") is not None and "error" not in o
               and not o.get("warmup_call")]  # warm-up calls excluded (CHECKPOINT 5)
        out[name] = {
            "pages_scored": len(lab), "pages_unlabelled_pending": pending, "pages_not_run": missing,
            "complete": missing == 0, "errors": sum(1 for o in lab if "error" in o),
            "accuracy": round(sum(map(ok, lab)) / len(lab), 4), "accuracy_ci95": boot_ci(lab, random.Random(f"{SEED}-{name}")),
            "accuracy_excl_cross_border": round(sum(map(ok, xcb)) / len(xcb), 4) if xcb else None,
            "accuracy_excl_cross_border_ci95": boot_ci(xcb, random.Random(f"{SEED}-{name}-xcb")) if xcb else None,
            "macro_f1": macro_f1(lab), "answered_share": round(len(answered) / len(lab), 4),
            "precision_on_answered": round(sum(map(ok, answered)) / len(answered), 4) if answered else None,
            "ece": ece(lab), "aurc": aurc, **at,
            "per_tier": {t: {"n": len(tr), "accuracy": round(sum(map(ok, tr)) / len(tr), 4), "ci95": boot_ci(tr, random.Random(f"{SEED}-{name}-{t}"))}
                         for t in tiers for tr in [[o for o in lab if o["tier"] == t]]},
            "seen_layout_slice": {"n": len(seen), "accuracy": round(sum(map(ok, seen)) / len(seen), 4) if seen else None},
            "owner_accuracy": {"n": len(own), "accuracy": round(sum(o["owner"] == man[o["item_id"]]["owner"] for o in own)
                                                                 / len(own), 4) if own else None},
            "cost_per_page_measured": sum(o.get("cost_usd") or 0.0 for o in rows) / len(rows),
            "cost_per_page_steady_state": sum(o["_ss"] for o in rows) / len(rows),
            "cost_total_measured": round(sum(o.get("cost_usd") or 0.0 for o in rows), 4),
            "prefix_tokens": {f"{m}|{p}": v for (m, p), v in sizes.items()},
            "no_cache_hit_observed": [f"{m}|{p}" for (m, p), v in sizes.items() if not v],
            "latency_ms_p50": pct(lat, 0.5), "latency_ms_p95": pct(lat, 0.95),
            "resolved_models": sorted({str(o.get("resolved_model")) for o in rows if o.get("resolved_model")})}
        if name.startswith("cascade_"):  # share of pages answered by the local stage alone (no paid call, cost 0)
            out[name]["resolved_without_paid_call_share"] = round(
                sum(1 for o in rows if not (o.get("cost_usd") or 0.0)) / len(rows), 4)
        if name in cascade_cost:  # no per-call records in the released files: aggregate steady-state cost
            out[name]["cost_per_page_steady_state"] = cascade_cost[name]["cost_per_page_steady_state"]
    path = os.path.join(out_dir, "e1_e2_summary.json")
    json.dump({"bootstrap": {"unit": "group_id", "resamples": B, "seed": SEED}, "systems": out}, open(path, "w"), indent=2)
    md = ["| System | Pages | Accuracy | 95% CI | Macro-F1 | ECE | AURC | Cost/page steady-state | Cost/page measured | p50 ms |",
          "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|"]
    for n, v in sorted(out.items(), key=lambda kv: -kv[1]["accuracy"]):
        md.append(f"| {n}{'' if v['complete'] else ' (INCOMPLETE: ' + str(v['pages_not_run']) + ' pages not run)'} | {v['pages_scored']} | {v['accuracy']:.4f} | {v['accuracy_ci95']} | {v['macro_f1']} | {v['ece']} | "
                  f"{v['aurc']} | {v['cost_per_page_steady_state']:.7f} | {v['cost_per_page_measured']:.7f} | {v['latency_ms_p50']} |")
    open(os.path.join(out_dir, "e1_e2_table.md"), "w").write("\n".join(md) + "\n")
    log_run("score_test" + ("_dryrun" if IN != os.path.join(ROOT, "results", "phase4", "test_pages") else ""), started,
            __file__, [os.path.relpath(path, ROOT), os.path.relpath(os.path.join(out_dir, "e1_e2_table.md"), ROOT)])
    print("\n".join(md))


if __name__ == "__main__":
    main()

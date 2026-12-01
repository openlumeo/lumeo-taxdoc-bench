"""Finding 5: VA Form 760 withholding split (line 19a taxpayer, 19b spouse) in TaxCalcBench TY25 saved results.

Reads every results/ty25-va-*/<provider>/<model>/evaluation_result_<config>_<run>.md at the pinned commit.
split_error = (19a wrong or 19b wrong) and actual19a + actual19b == expected19a + expected19b.
"""
import csv
import glob
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402

RES = os.path.join(ROOT, "vendor", "tax-calc-bench", "tax_calc_bench", "ty25", "results")
TD = os.path.join(ROOT, "vendor", "tax-calc-bench", "tax_calc_bench", "ty25", "test_data")
LINE_RE = re.compile(r"^Line (\w+):.*?: (✓ correct|✗ incorrect), expected: ([-\d.]+), actual: ([-\d.]+|None)", re.M)
FOCUS = ["openai/gpt-6-astra", "anthropic/claude-opus-5-5", "anthropic/claude-fable-5-1"]


def fnum(s):
    try:
        return float(s)
    except ValueError:
        return None


def main():
    started = now()
    out_dir = os.path.join(ROOT, "results", "phase1")
    rows = []
    for path in sorted(glob.glob(os.path.join(RES, "ty25-va-*", "*", "*", "evaluation_result_*.md"))):
        rel = os.path.relpath(path, RES).split(os.sep)
        case, provider, model, fname = rel
        m = re.match(r"evaluation_result_(.+)_(\d+)\.md$", fname)
        config, run = m.group(1), int(m.group(2))
        text = open(path, encoding="utf-8").read()
        lines = {l: (ok.startswith("✓"), fnum(e), fnum(a)) for l, ok, e, a in LINE_RE.findall(text)}
        status = re.search(r"<FilingStatus>(\d)", open(os.path.join(TD, case, "output.xml")).read()).group(1)
        r = {"case": case, "filing_status": status, "model": f"{provider}/{model}", "config": config, "run": run,
             "has_19a": "19a" in lines, "has_19b": "19b" in lines}
        if "19a" in lines:
            a_ok, a_e, a_a = lines["19a"]
            b_ok, b_e, b_a = lines.get("19b", (True, 0.0, 0.0))
            r.update(ok_19a=int(a_ok), ok_19b=int(b_ok), exp_19a=a_e, exp_19b=b_e, act_19a=a_a, act_19b=b_a)
            tot_ok = None not in (a_a, b_a) and abs((a_a + b_a) - (a_e + b_e)) < 0.5
            r["sum_matches"] = int(tot_ok)
            r["split_error"] = int((not a_ok or not b_ok) and tot_ok)
            r["any_19ab_error"] = int(not a_ok or not b_ok)
            if "26" in lines:
                r["ok_26"] = int(lines["26"][0])
        rows.append(r)

    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(os.path.join(out_dir, "finding5_va_runs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows(rows)

    def agg(sel):
        s = [r for r in sel if "split_error" in r]
        return {"runs": len(s), "split_error": sum(r["split_error"] for r in s),
                "any_19ab_error": sum(r["any_19ab_error"] for r in s),
                "split_error_cases": sorted({r["case"] for r in s if r["split_error"]})}

    summary = {"eval_files": len(rows), "mfj_cases": sorted({r["case"] for r in rows if r["filing_status"] == "2"}),
               "by_model": {}, "focus_by_model_config": defaultdict(dict), "focus_by_case": defaultdict(dict)}
    for mdl in sorted({r["model"] for r in rows}):
        summary["by_model"][mdl] = {"all_va": agg([r for r in rows if r["model"] == mdl]),
                                    "mfj_only": agg([r for r in rows if r["model"] == mdl and r["filing_status"] == "2"])}
    for mdl in FOCUS:
        for cfg in sorted({r["config"] for r in rows if r["model"] == mdl}):
            summary["focus_by_model_config"][mdl][cfg] = agg([r for r in rows if r["model"] == mdl and r["config"] == cfg
                                                              and r["filing_status"] == "2"])
        for case in summary["mfj_cases"]:
            summary["focus_by_case"][mdl][case] = agg([r for r in rows if r["model"] == mdl and r["case"] == case])
    json.dump(summary, open(os.path.join(out_dir, "finding5_va_summary.json"), "w"), indent=2)
    log_run("phase1_finding5_va_split", started, __file__,
            ["results/phase1/finding5_va_runs.csv", "results/phase1/finding5_va_summary.json"])
    for mdl, v in summary["by_model"].items():
        print(f"{mdl:40s} all_va {v['all_va']['split_error']:3d}/{v['all_va']['runs']:3d}  mfj {v['mfj_only']['split_error']:3d}/{v['mfj_only']['runs']:3d} any19ab_err(mfj) {v['mfj_only']['any_19ab_error']}  cases {v['mfj_only']['split_error_cases']}")


if __name__ == "__main__":
    main()

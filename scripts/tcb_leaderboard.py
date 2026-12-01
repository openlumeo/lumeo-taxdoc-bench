"""Parse the TaxCalcBench README headline leaderboard at given commits (from the cache/ bare clone).

Usage: .venv/bin/python scripts/tcb_leaderboard.py <rev-or-date> [...]
A date (YYYY-MM-DD) resolves to the last upstream commit with committer date on or before that day's end
(UTC-07:00, the repo's commit timezone), and to the last commit before that day, so both readings are shown.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402

REPO = os.path.join(ROOT, "cache", "tax-calc-bench.git")


def g(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, check=True).stdout


def headline(rev):
    lines = g("show", f"{rev}:README.md").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("|") and "Correct returns (strict)" in l)
    hdr = [c.strip(" *") for c in lines[start].strip().strip("|").split("|")]
    rows = []
    for l in lines[start + 2:]:
        if not l.startswith("|"):
            break
        cells = [c.strip(" *") for c in l.strip().strip("|").split("|")]
        rows.append(dict(zip(hdr, cells)))
    return rows


def resolve(arg):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", arg):
        on = g("rev-list", "-1", f"--before={arg}T23:59:59-07:00", "HEAD").strip()
        before = g("rev-list", "-1", f"--before={arg}T00:00:00-07:00", "HEAD").strip()
        return [(f"{arg} end of day", on), (f"{arg} start of day", before)]
    return [(arg, g("rev-parse", arg).strip())]


def main():
    started = now()
    out = {}
    for arg in sys.argv[1:]:
        for label, sha in resolve(arg):
            info = g("log", "-1", "--format=%ci %s", sha).strip()
            out[label] = {"commit": sha, "commit_info": info, "headline": headline(sha)}
    path = os.path.join(ROOT, "results", "tcb_leaderboard.json")
    json.dump(out, open(path, "w"), indent=2)
    log_run("tcb_leaderboard", started, __file__, ["results/tcb_leaderboard.json"])
    focus = ["GPT-6 Sol w/ Web Search", "Claude Opus 5.5 w/ Web Search", "GPT-6 Astra w/ Web Search",
             "Claude Fable 5.1 w/ Web Search"]
    for label, v in out.items():
        m = {r["Model"]: r["Correct returns (strict)"] for r in v["headline"]}
        print(f"{label:22s} {v['commit'][:7]} {v['commit_info'][:60]}")
        print("   " + "  ".join(f"{f.replace(' w/ Web Search', '')}={m.get(f, 'absent')}" for f in focus))


if __name__ == "__main__":
    main()

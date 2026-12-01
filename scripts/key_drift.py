"""Key drift: diff every TaxCalcBench TY25 output.xml between the pinned commit and upstream HEAD.

Run at the start of every phase. Uses a bare clone in cache/ so vendor/ is never touched.

Reports, per changed case, every XML leaf whose value changed (path, old, new). Also reports, as a
separate "pending" section, open upstream pull requests that change a TY25 output.xml (key revisions
proposed but not merged), and, separately, changed TY25 input files.

Usage: .venv/bin/python scripts/key_drift.py [--pin b933af1] [--no-prs]
"""
import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402

UPSTREAM = "https://github.com/column-tax/tax-calc-bench.git"
REPO = os.path.join(ROOT, "cache", "tax-calc-bench.git")
TD = "tax_calc_bench/ty25/test_data"


def g(*args, check=True):
    p = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout


def leaves(xml_text):
    """Map of leaf path -> text. Repeated siblings get an index so order changes show up."""
    out = {}

    def walk(el, path):
        tag = el.tag.split("}")[-1]
        kids = list(el)
        if not kids:
            out[path] = (el.text or "").strip()
            return
        seen = {}
        for k in kids:
            t = k.tag.split("}")[-1]
            seen[t] = seen.get(t, 0) + 1
        idx = {}
        for k in kids:
            t = k.tag.split("}")[-1]
            idx[t] = idx.get(t, 0) + 1
            walk(k, f"{path}/{t}" + (f"[{idx[t]}]" if seen[t] > 1 else ""))

    root = ET.fromstring(xml_text)
    walk(root, root.tag.split("}")[-1])
    return out


def diff_tree(base, target):
    names = g("diff", "--name-status", base, target, "--", TD).splitlines()
    keys, inputs = {}, []
    for line in names:
        status, path = line.split("\t", 1)[0], line.split("\t")[-1]
        case = path.split("/")[3]
        if path.endswith("/output.xml"):
            old = leaves(g("show", f"{base}:{path}")) if status != "A" else {}
            new = leaves(g("show", f"{target}:{path}")) if status != "D" else {}
            changes = [{"path": k, "old": old.get(k), "new": new.get(k)}
                       for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)]
            keys[case] = {"status": status, "n_changed_leaves": len(changes), "changes": changes}
        elif "/input/" in path:
            inputs.append({"status": status, "path": path})
    return keys, inputs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pin", default="b933af1")
    ap.add_argument("--no-prs", action="store_true")
    a = ap.parse_args()
    started = now()

    if not os.path.isdir(REPO):
        subprocess.run(["git", "clone", "-q", "--bare", UPSTREAM, REPO], check=True)
    g("fetch", "-q", "origin", "+refs/heads/*:refs/heads/*")
    pin = g("rev-parse", a.pin).strip()
    head = g("rev-parse", "HEAD").strip()
    head_info = g("log", "-1", "--format=%ci %s", head).strip()
    keys, inputs = diff_tree(pin, head)
    result = {
        "pin": pin, "upstream_head": head, "upstream_head_info": head_info,
        "commits_ahead": int(g("rev-list", "--count", f"{pin}..{head}").strip()),
        "changed_cases": sorted(keys), "key_changes": keys, "changed_input_files": inputs,
        "pending_prs": [],
    }

    if not a.no_prs:
        p = subprocess.run(["gh", "pr", "list", "-R", "column-tax/tax-calc-bench", "--state", "open",
                            "--limit", "100", "--json", "number,title,headRefOid,updatedAt,url"],
                           capture_output=True, text=True)
        if p.returncode != 0:
            result["pending_prs_error"] = p.stderr.strip()[:300]
        else:
            for pr in json.loads(p.stdout):
                ref = f"refs/pr/{pr['number']}"
                g("fetch", "-q", "origin", f"+pull/{pr['number']}/head:{ref}")
                base = g("merge-base", pin, ref).strip()
                pk, pi = diff_tree(base, ref)
                if pk or pi:
                    result["pending_prs"].append({
                        "number": pr["number"], "title": pr["title"], "url": pr["url"], "head": pr["headRefOid"],
                        "updated": pr["updatedAt"], "merge_base": base, "merge_base_is_pin": base == pin,
                        "changed_cases": sorted(pk), "key_changes": pk, "changed_input_files": pi})

    out_dir = os.path.join(ROOT, "results", "key_drift")
    os.makedirs(out_dir, exist_ok=True)
    stamp = started[:19].replace(":", "").replace("-", "")
    out = os.path.join(out_dir, f"key_drift_{stamp}Z.json")
    json.dump(result, open(out, "w"), indent=2)

    md = [f"# Key drift {started[:19]}Z", "",
          f"Pin `{pin}`. Upstream HEAD `{head}` ({head_info}), {result['commits_ahead']} commits ahead.", "",
          f"Changed TY25 keys at HEAD: {len(keys)} case(s) {sorted(keys) or ''}. Changed TY25 input files: {len(inputs)}.", ""]
    for c, v in keys.items():
        md.append(f"- {c}: {v['n_changed_leaves']} leaf change(s)")
        md += [f"  - `{x['path']}`: {x['old']} -> {x['new']}" for x in v["changes"]]
    md += ["", f"Pending (open PRs changing TY25 keys or inputs): {len(result['pending_prs'])}", ""]
    for pr in result["pending_prs"]:
        md.append(f"- #{pr['number']} {pr['title']} ({pr['url']}), head `{pr['head'][:7]}`, updated {pr['updated'][:10]}")
        for c, v in pr["key_changes"].items():
            md.append(f"  - {c}: {v['n_changed_leaves']} leaf change(s)")
            md += [f"    - `{x['path']}`: {x['old']} -> {x['new']}" for x in v["changes"]]
        if pr["changed_input_files"]:
            md.append(f"  - input files changed: {len(pr['changed_input_files'])}")
    open(os.path.join(out_dir, "latest.md"), "w").write("\n".join(md) + "\n")

    log_run("key_drift", started, __file__, [os.path.relpath(out, ROOT), "results/key_drift/latest.md"],
            extra={"pin": pin, "upstream_head": head, "changed_cases": sorted(keys),
                   "pending_prs": [p["number"] for p in result["pending_prs"]]})
    print("\n".join(md))
    return 1 if keys else 0


if __name__ == "__main__":
    sys.exit(main())

"""Append-only run log. Every reported number must trace to an entry here."""
import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG = os.path.join(ROOT, "results", "run_log.jsonl")


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def git(*args, cwd=ROOT):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True).stdout.strip()


def log_run(step, started, script_path, outputs, model_ids=(), api_calls=0, cost_usd=0.0, extra=None):
    rec = {
        "step": step,
        "started_utc": started,
        "finished_utc": now(),
        "command": " ".join([os.path.relpath(sys.executable, ROOT), os.path.relpath(script_path, ROOT), *sys.argv[1:]]),
        "commit": git("rev-parse", "HEAD") or None,
        "tree_dirty": bool(git("status", "--porcelain", "src", "scripts")),
        "script_sha256": hashlib.sha256(open(script_path, "rb").read()).hexdigest(),
        "vendor_commits": {
            name: git("rev-parse", "HEAD", cwd=os.path.join(ROOT, "vendor", name))
            for name in ("tax-calc-bench", "tax-doc-classifier")
            if os.path.isdir(os.path.join(ROOT, "vendor", name))
        },
        "model_ids": list(model_ids),
        "api_calls": api_calls,
        "cost_usd": cost_usd,
        "python": platform.python_version(),
        "outputs": outputs,
    }
    if extra:
        rec.update(extra)
    with open(LOG, "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec

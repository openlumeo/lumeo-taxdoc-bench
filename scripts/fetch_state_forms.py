"""Download the four blank state forms used in open_set (not redistributed; CHECKPOINT 2 decision 6) and verify
them against the SHA-256 recorded when the benchmark was built (data/state_forms/sources.json).

Usage: .venv/bin/python scripts/fetch_state_forms.py [--dest data/raw/state_forms]
Exit code 1 if any download fails or a checksum differs (the agency may have revised the PDF).
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=os.path.join(ROOT, "data", "raw", "state_forms"))
    a = ap.parse_args()
    os.makedirs(a.dest, exist_ok=True)
    bad = 0
    for s in json.load(open(os.path.join(ROOT, "data", "state_forms", "sources.json"))):
        out = os.path.join(a.dest, s["file"])
        if not os.path.exists(out):
            req = urllib.request.Request(s["url"], headers={"User-Agent": "Mozilla/5.0 lumeo-taxdoc-bench"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    open(out, "wb").write(r.read())
            except Exception as e:  # noqa: BLE001
                print(f"FAIL {s['file']}: {e}")
                bad += 1
                continue
        h = hashlib.sha256(open(out, "rb").read()).hexdigest()
        ok = h == s["sha256"]
        bad += not ok
        print(f"{'OK  ' if ok else 'DIFF'} {s['file']} sha256={h[:16]}... (recorded {s['sha256'][:16]}..., downloaded {s['downloaded_utc']})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

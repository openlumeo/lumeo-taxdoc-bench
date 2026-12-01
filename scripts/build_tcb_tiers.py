"""Phase 2: build clean, id_masked and degraded tiers from TaxCalcBench TY25 (pinned b933af1).

Writes data/text/<tier>/<case>/<stem>_p<n>.txt, data/images/degraded/... (git-ignored) and
data/manifest_parts/tcb_tiers.csv. Gold form id from the fixed filename mapper; owner from src/corpus/tcb_owner.
"""
import concurrent.futures as cf
import csv
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, git, log_run, now  # noqa: E402
from src.common.tcb import TY25, iter_files, pdf_pages  # noqa: E402
from src.corpus.schema import COLUMNS  # noqa: E402
from src.corpus.splits import tcb_case_splits  # noqa: E402
from src.corpus.tcb_owner import owner_label  # noqa: E402
from src.corpus.text_tiers import degrade_page, mask_text  # noqa: E402

DATA = os.path.join(ROOT, "data")


def page_text(path, p):
    return subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), path, "-"],
                          capture_output=True, text=True, errors="replace").stdout


def write(rel, text):
    full = os.path.join(DATA, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(text)
    return os.path.join("data", rel)


def degrade_job(args):
    path, p, item_id, png_rel, txt_rel = args
    ocr, params = degrade_page(path, p, item_id, os.path.join(DATA, png_rel))
    return item_id, write(txt_rel, ocr), os.path.join("data", png_rel), params


def main():
    started = now()
    tcb_commit = git("rev-parse", "HEAD", cwd=os.path.join(ROOT, "vendor", "tax-calc-bench"))
    files = list(iter_files())
    splits = tcb_case_splits({c for c, _, _ in files})
    rows, jobs, mask_totals = [], [], {}
    for case, f, path in files:
        from src.common.tcb import gold_label
        g = gold_label(f)
        whole = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout
        own = owner_label(case, f, whole)
        n = pdf_pages(path)
        stem = f[:-4]
        for p in range(1, n + 1):
            t = page_text(path, p)
            base = {"split": splits[case], "group_id": case, "file": f"{case}/{f}", "page": p, "page_count": n,
                    "gold_form_id": g["form_id"], **own, "jurisdiction": "US-federal", "source": "taxcalcbench",
                    "source_path": os.path.relpath(path, ROOT), "license": "MIT", "synthetic": "synthetic",
                    "data_origin": "synthetic", "generator": "", "generator_commit": "", "variant": "",
                    "image_path": "", "notes": f"tcb_commit={tcb_commit[:7]}" + (f"; linked_schedule={g['linked_schedule']}" if g["linked_schedule"] else "")
                    + ("; prior-year return (TY2024)" if g["prefix"] == "1040" else "")}
            clean_id = f"clean/{case}/{stem}/p{p}"
            rows.append({**base, "item_id": clean_id, "tier": "clean", "derived_from": "",
                         "text_path": write(f"text/clean/{case}/{stem}_p{p}.txt", t)})
            m, c = mask_text(t)
            for k, v in c.items():
                mask_totals[k] = mask_totals.get(k, 0) + v
            rows.append({**base, "item_id": f"id_masked/{case}/{stem}/p{p}", "tier": "id_masked", "derived_from": clean_id,
                         "text_path": write(f"text/id_masked/{case}/{stem}_p{p}.txt", m),
                         "notes": base["notes"] + "; masked=" + ",".join(f"{k}:{v}" for k, v in c.items() if v)})
            did = f"degraded/{case}/{stem}/p{p}"
            rows.append({**base, "item_id": did, "tier": "degraded", "derived_from": clean_id, "text_path": "",
                         "image_path": ""})
            jobs.append((path, p, did, f"images/degraded/{case}/{stem}_p{p}.png", f"text/degraded/{case}/{stem}_p{p}.txt"))

    by_id = {r["item_id"]: r for r in rows}
    with cf.ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as ex:
        for item_id, txt, png, params in ex.map(degrade_job, jobs):
            r = by_id[item_id]
            r["text_path"], r["image_path"] = txt, png
            r["notes"] += "; " + ",".join(f"{k}={v}" for k, v in params.items())

    os.makedirs(os.path.join(DATA, "manifest_parts"), exist_ok=True)
    out = os.path.join(DATA, "manifest_parts", "tcb_tiers.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    summary = {"rows": len(rows), "mask_spans_removed": mask_totals,
               "cases_by_split": {s: sum(1 for v in splits.values() if v == s) for s in ("train", "dev", "test")}}
    log_run("phase2_build_tcb_tiers", started, __file__, ["data/manifest_parts/tcb_tiers.csv", "data/text/{clean,id_masked,degraded}"],
            extra={"tesseract": subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.split()[1],
                   "summary": summary})
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()

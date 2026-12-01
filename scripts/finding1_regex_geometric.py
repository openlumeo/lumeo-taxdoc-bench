"""Finding 1 (geometric definition): regex on "Form <id>" over TaxCalcBench TY25 pages, with region ablations.

Definition, fixed before the first run (decision CHECKPOINT 1 #1):
- Words and coordinates come from `pdftotext -bbox` (no line-split heuristic).
- Words are grouped into visual rows: a word joins a row when its vertical span overlaps the row's span by at
  least half the smaller of the two heights; rows are sorted top to bottom, words left to right.
  (v1 of this script grouped by baseline within 2 pt. That split mixed-size text such as the W-2 footer, where
  "Form" sits at baseline 360.5 and the large "W-2" at 364.7, so no "Form W-2" row existed. v1's run is in
  run_log.jsonl and is superseded.)
- Content box: min(yMin) to max(yMax) over all words on the page.
- A row's vertical position is its centre. Header = rows in the top BAND of the content height,
  footer = rows in the bottom BAND, body = the rest. Primary BAND = 0.15.
- Conditions: full = footer, then header; no footer = header only; body only = body.
- Inside a region, "bottom-up" takes the match on the lowest row (rightmost on ties), "top-down" the match on
  the highest row (leftmost on ties). A page with no match counts as wrong.
A grid over BAND in {0.10, 0.15, 0.20, 0.25} is written for transparency; the primary result is BAND = 0.15.
"""
import csv
import html
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402
from src.common.tcb import iter_pages  # noqa: E402

FORM_RE = re.compile(r"\bForm\s+(W-2G|W-2|W-\d+[A-Z]*|SSA-1099|RRB-1099(?:-R)?|\d{3,4}(?:-[A-Z]{1,4})?)\b")
ROW_OVERLAP = 0.5
PRIMARY_BAND = 0.15
BANDS = (0.10, 0.15, 0.20, 0.25)
WORD_RE = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def words(path, page):
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), path, "-"],
                         capture_output=True, text=True, errors="replace").stdout
    return [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in WORD_RE.findall(out)]


def rows_of(ws):
    rows = []
    for w in sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        h = w[3] - w[1]
        for r in reversed(rows[-6:]):
            ov = min(w[3], r["ymax"]) - max(w[1], r["ymin"])
            if ov >= ROW_OVERLAP * min(h, r["ymax"] - r["ymin"]):
                r["words"].append(w)
                r["ymin"], r["ymax"] = min(r["ymin"], w[1]), max(r["ymax"], w[3])
                break
        else:
            rows.append({"ymin": w[1], "ymax": w[3], "words": [w]})
    out = []
    for r in sorted(rows, key=lambda r: r["ymin"]):
        r["words"].sort(key=lambda w: w[0])
        out.append({"ymin": r["ymin"], "ymax": r["ymax"], "xmin": r["words"][0][0],
                    "text": " ".join(w[4] for w in r["words"])})
    return out


def regions(rows, band):
    if not rows:
        return {"header": [], "body": [], "footer": []}
    top, bot = min(r["ymin"] for r in rows), max(r["ymax"] for r in rows)
    h = bot - top
    reg = {"header": [], "body": [], "footer": []}
    for r in rows:
        c = (r["ymin"] + r["ymax"]) / 2
        reg["header" if c <= top + band * h else "footer" if c >= bot - band * h else "body"].append(r)
    return reg


def find(rows, order):
    hits = []
    for r in rows:
        for m in FORM_RE.finditer(r["text"]):
            hits.append((r["ymax"], m.start(), "form-" + m.group(1).lower()))
    if not hits:
        return None
    return (max(hits) if order == "bottom-up" else min(hits))[2]


CONDITIONS = {"full: footer>header": ["footer", "header"], "no footer: header": ["header"],
              "body only": ["body"]}


def classify(reg, regs, order):
    for r in regs:
        p = find(reg[r], order)
        if p:
            return p, r
    return None, ""


def main():
    started = now()
    out_dir = os.path.join(ROOT, "results", "phase1")
    pages, rows_out = [], []
    for pg in iter_pages():
        rows = rows_of(words(pg.path, pg.page))
        pages.append((pg, rows))
    grid = []
    for band in BANDS:
        counts = {}
        for order in ("bottom-up", "top-down"):
            for name, regs in CONDITIONS.items():
                counts[f"{name} | {order}"] = {"correct": 0, "wrong_label": 0, "no_match": 0}
        for pg, rows in pages:
            reg = regions(rows, band)
            row = {"case": pg.case, "file": pg.file, "page": pg.page, "gold": pg.gold["form_id"], "band": band,
                   "rows": len(rows), "header_rows": len(reg["header"]), "footer_rows": len(reg["footer"])}
            for order in ("bottom-up", "top-down"):
                for name, regs in CONDITIONS.items():
                    pred, where = classify(reg, regs, order)
                    k = f"{name} | {order}"
                    c = counts[k]
                    c["correct" if pred == pg.gold["form_id"] else "no_match" if pred is None else "wrong_label"] += 1
                    row[f"pred[{k}]"], row[f"region[{k}]"] = pred or "", where
            if band == PRIMARY_BAND:
                rows_out.append(row)
        grid.append({"band": band, **{k: v["correct"] for k, v in counts.items()}})
        if band == PRIMARY_BAND:
            primary = counts

    with open(os.path.join(out_dir, "finding1_geometric_pages.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0]))
        w.writeheader()
        w.writerows(rows_out)
    with open(os.path.join(out_dir, "finding1_geometric_band_grid.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(grid[0]))
        w.writeheader()
        w.writerows(grid)
    summary = {"pages": len(pages), "definition": {"row_rule": "vertical overlap >= 0.5 x smaller height", "primary_band": PRIMARY_BAND,
                                                   "source": "pdftotext -bbox"},
               "primary": primary, "band_grid_correct": grid}
    json.dump(summary, open(os.path.join(out_dir, "finding1_geometric_summary.json"), "w"), indent=2)
    log_run("finding1_regex_geometric", started, __file__,
            ["results/phase1/finding1_geometric_pages.csv", "results/phase1/finding1_geometric_band_grid.csv",
             "results/phase1/finding1_geometric_summary.json"])
    print(json.dumps(summary["primary"], indent=1))
    for g in grid:
        print(g)


if __name__ == "__main__":
    main()

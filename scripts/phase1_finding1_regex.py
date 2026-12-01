"""Finding 1: regex on "Form <id>" over TaxCalcBench TY25 pages, with region ablations.

Primary definition: kyotofin buildState regions (header = first 12 non-empty pdftotext -layout lines,
footer = last 6 lines when the page has more than 18, body = the rest). Regions are tried in the
listed order; inside a region the match closest to the page bottom wins ("last") or the first in
reading order wins ("first"). A page with no match counts as wrong.

A sensitivity grid over footer size, header size and match order is written alongside, because the
original finding did not define these.
"""
import csv
import itertools
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402
from src.common.tcb import iter_pages, page_lines, split_state  # noqa: E402

FORM_RE = re.compile(r"\bForm\s+(W-2G|W-2|W-\d+[A-Z]*|SSA-1099|RRB-1099(?:-R)?|\d{3,4}(?:-[A-Z]{1,4})?)\b")

CONDITIONS = {
    "full: footer>header": ["footer", "header"],
    "no_footer: header": ["header"],
    "no_footer: header>body": ["header", "body"],
    "body_only (kyotofin 2500-char body)": ["body"],
    "body_only (full body)": ["body_full"],
}


def find_form(text, order):
    m = FORM_RE.findall(text)
    if not m:
        return None
    return "form-" + (m[-1] if order == "last" else m[0]).lower()


def classify(st, regions, order):
    for r in regions:
        p = find_form(st[r], order)
        if p:
            return p, r
    return None, ""


def main():
    started = now()
    out_dir = os.path.join(ROOT, "results", "phase1")
    os.makedirs(out_dir, exist_ok=True)
    rows, pages = [], []
    for pg in iter_pages():
        lines = page_lines(pg.path, pg.page)
        pages.append((pg.gold["form_id"], lines))
        st = split_state(lines)
        row = {"case": pg.case, "file": pg.file, "page": pg.page, "gold": pg.gold["form_id"],
               "n_lines": len(lines), "has_footer_region": int(len(lines) > 18)}
        for order in ("last", "first"):
            for name, regions in CONDITIONS.items():
                pred, where = classify(st, regions, order)
                key = f"{name} | {order}"
                row[f"pred[{key}]"] = pred or ""
                row[f"region[{key}]"] = where
                row[f"correct[{key}]"] = int(pred == pg.gold["form_id"])
        rows.append(row)

    with open(os.path.join(out_dir, "finding1_regex_pages.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    summary = {"pages": len(rows), "files": len({(r["case"], r["file"]) for r in rows}),
               "pages_with_footer_region": sum(r["has_footer_region"] for r in rows), "conditions": {}}
    for order in ("last", "first"):
        for name in CONDITIONS:
            key = f"{name} | {order}"
            correct = sum(r[f"correct[{key}]"] for r in rows)
            nomatch = sum(1 for r in rows if not r[f"pred[{key}]"])
            summary["conditions"][key] = {"correct": correct, "wrong_label": len(rows) - correct - nomatch,
                                          "no_match": nomatch}

    # Sensitivity grid: footer = last k lines, header = first h lines, footer removed = drop last k lines.
    grid = []
    for k, h, order in itertools.product((1, 2, 3, 6), (6, 8, 12), ("last", "first")):
        full = no_footer_hdr = no_footer_rerun = 0
        for gold, L in pages:
            foot, head, rest = "\n".join(L[-k:]), "\n".join(L[:h]), L[:-k]
            full += (find_form(foot, order) or find_form(head, order)) == gold
            no_footer_hdr += find_form("\n".join(rest[:h]), order) == gold
            no_footer_rerun += (find_form("\n".join(rest[-k:]), order) or find_form("\n".join(rest[:h]), order)) == gold
        grid.append({"footer_lines": k, "header_lines": h, "match_order": order, "full_correct": full,
                     "footer_removed_header_only_correct": no_footer_hdr,
                     "footer_removed_rerun_correct": no_footer_rerun})
    with open(os.path.join(out_dir, "finding1_regex_sensitivity.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(grid[0]))
        w.writeheader()
        w.writerows(grid)
    summary["sensitivity_footer_removed_range"] = [
        min(min(g["footer_removed_header_only_correct"], g["footer_removed_rerun_correct"]) for g in grid),
        max(max(g["footer_removed_header_only_correct"], g["footer_removed_rerun_correct"]) for g in grid)]
    summary["sensitivity_any_cell_equals_207"] = any(
        207 in (g["footer_removed_header_only_correct"], g["footer_removed_rerun_correct"]) for g in grid)

    json.dump(summary, open(os.path.join(out_dir, "finding1_regex_summary.json"), "w"), indent=2)
    log_run("phase1_finding1_regex", started, __file__,
            ["results/phase1/finding1_regex_pages.csv", "results/phase1/finding1_regex_summary.json",
             "results/phase1/finding1_regex_sensitivity.csv"])
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

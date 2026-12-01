"""Finding 5, part 2: what split do the input documents themselves imply?

For each married-filing-jointly VA case, each input PDF (except the prior-year 1040) is assigned to the
taxpayer or spouse by which person's surname appears in its text (names taken from the case's
1040_2024.pdf, page 1, first-name/last-name rows), and its VA state withholding is read from the line that
carries the VA state id. The document-implied 19a/19b is compared with TaxCalcBench's expected values
(output.xml) and with the modal model answer from finding5_va_runs.csv.

remaining_data.json carries an explicit owner ("who_applies_to": taxpayer | spouse | joint) for 1099-B,
1099-INT, 1099-DIV and 1099-G, listed in the same order as the numbered input files. A second implied split
uses that owner where present (surname otherwise) and splits joint items 50/50, with the odd dollar going to the taxpayer ("half_up_taxpayer") or to the spouse ("half_up_spouse").
"""
import math
import csv
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402

TD = os.path.join(ROOT, "vendor", "tax-calc-bench", "tax_calc_bench", "ty25", "test_data")
STATE_LINE = re.compile(r"(^|\s)VA[ /]+\d{9}\b")


META_PATHS = {
    "1099b": ("irs8949", "irs1099_b_grp"),
    "1099int": ("irs1040_scheduleb", "irs1099_int"),
    "1099div": ("irs1040_scheduleb", "irs1099_div"),
    "1099g": ("irs1040_schedule1", "irs1099_g"),
}


def meta_owner(rd, filename):
    prefix, idx = filename.split("_")[0], int(filename.split("_")[1].split(".")[0])
    if prefix not in META_PATHS:
        return ""
    node = rd.get("input", {}).get("return_data", {})
    for k in META_PATHS[prefix]:
        node = node.get(k, {}) if isinstance(node, dict) else {}
    if not isinstance(node, list) or idx > len(node):
        return ""
    for k, v in node[idx - 1].items():
        if "who_applies_to" in k and isinstance(v, dict):
            return v.get("value", "")
    return ""


def text(path):
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout


def names_from_1040(path):
    """Surnames of taxpayer and spouse from the 1040 header rows (line after each name label)."""
    lines = [l for l in text(path).splitlines() if l.strip()]
    out = []
    for i, l in enumerate(lines):
        if re.search(r"(Your first name|spouse.s first name) and middle initial", l):
            row = re.split(r"\s{3,}", lines[i + 1].strip())
            out.append(row[1] if len(row) > 1 else "")
    return out[0], out[1]


def va_withholding(form_prefix, t):
    amounts = []
    for l in t.splitlines():
        if not STATE_LINE.search(l) or ", VA" in l:
            continue
        if form_prefix == "w2":
            nums = re.findall(r"\b[\d,]+\b", l[STATE_LINE.search(l).end():])
            amounts.append(int(nums[-1].replace(",", "")) if len(nums) >= 2 else 0)
        elif form_prefix in ("1099misc", "1099nec"):
            m = re.findall(r"\$\s*([\d,]+)", l[: STATE_LINE.search(l).start()])
            amounts.append(int(m[-1].replace(",", "")) if m else 0)
        else:
            m = re.search(r"\$\s*([\d,]+)", l[STATE_LINE.search(l).end():])
            amounts.append(int(m.group(1).replace(",", "")) if m else 0)
    return sum(amounts), len(amounts)


def main():
    started = now()
    runs = list(csv.DictReader(open(os.path.join(ROOT, "results", "phase1", "finding5_va_runs.csv"))))
    doc_rows, cases = [], {}
    for case in sorted(os.listdir(TD)):
        if not case.startswith("ty25-va-"):
            continue
        xml = open(os.path.join(TD, case, "output.xml")).read()
        if re.search(r"<FilingStatus>(\d)", xml).group(1) != "2":
            continue
        exp = {k: int(v) for k, v in re.findall(r"<VAWithholding(Prim|Secd)>(\d+)", xml)}
        inp = os.path.join(TD, case, "input")
        tp, sp = names_from_1040(os.path.join(inp, "1040_2024.pdf"))
        rd = json.load(open(os.path.join(inp, "remaining_data.json")))
        implied = Counter()
        meta_split = {"half_up_taxpayer": [0, 0], "half_up_spouse": [0, 0]}
        for f in sorted(os.listdir(inp)):
            if not f.endswith(".pdf") or f.startswith("1040_"):
                continue
            t = text(os.path.join(inp, f))
            owner = ("taxpayer" if tp and tp in t else "") + ("spouse" if sp and sp in t else "")
            owner = owner if owner in ("taxpayer", "spouse") else ("both" if owner else "unknown")
            amt, n = va_withholding(f.split("_")[0], t)
            implied[owner] += amt
            mo = meta_owner(rd, f)
            eff = mo or owner
            for rule, tp_first in (("half_up_taxpayer", True), ("half_up_spouse", False)):
                if eff == "joint":
                    big, small = math.ceil(amt / 2), amt // 2
                    meta_split[rule][0] += big if tp_first else small
                    meta_split[rule][1] += small if tp_first else big
                elif eff in ("taxpayer", "spouse"):
                    meta_split[rule][0 if eff == "taxpayer" else 1] += amt
            doc_rows.append({"case": case, "file": f, "owner_by_surname": owner, "owner_remaining_data": mo,
                             "va_withholding": amt, "va_state_lines": n})
        modal = Counter((r["act_19a"], r["act_19b"]) for r in runs if r["case"] == case and r.get("act_19a"))
        (m_a, m_b), m_n = modal.most_common(1)[0]
        cases[case] = {
            "surname_match_found": {"taxpayer": bool(tp), "spouse": bool(sp)},
            "expected_19a_19b": [exp.get("Prim", 0), exp.get("Secd", 0)],
            "document_implied_19a_19b": [implied["taxpayer"], implied["spouse"]],
            "document_unassigned_amount": implied["unknown"] + implied["both"],
            "modal_model_19a_19b": [float(m_a), float(m_b)], "modal_share": f"{m_n}/{sum(modal.values())}",
            "expected_equals_documents": [exp.get("Prim", 0), exp.get("Secd", 0)] == [implied["taxpayer"], implied["spouse"]],
            "modal_model_equals_documents": [float(m_a), float(m_b)] == [float(implied["taxpayer"]), float(implied["spouse"])],
            "metadata_joint_split_19a_19b": meta_split,
            "expected_equals_metadata_rule": {r: v == [exp.get("Prim", 0), exp.get("Secd", 0)] for r, v in meta_split.items()},
            "joint_docs_with_va_withholding": [r["file"] for r in doc_rows if r["case"] == case
                                               and r["owner_remaining_data"] == "joint" and r["va_withholding"]],
        }
    with open(os.path.join(ROOT, "results", "phase1", "finding5_va_documents.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(doc_rows[0]))
        w.writeheader()
        w.writerows(doc_rows)
    json.dump(cases, open(os.path.join(ROOT, "results", "phase1", "finding5_va_documents_summary.json"), "w"), indent=2)
    log_run("phase1_finding5_va_documents", started, __file__,
            ["results/phase1/finding5_va_documents.csv", "results/phase1/finding5_va_documents_summary.json"])
    print(json.dumps(cases, indent=2))


if __name__ == "__main__":
    main()

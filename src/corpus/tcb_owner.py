"""Owner labels for TaxCalcBench TY25 input documents (CHECKPOINT 1 decision 2).

owner_intake: remaining_data.json "who_applies_to" for 1099-INT, 1099-DIV, 1099-G, 1099-B (by file index), and for
  1099-MISC/NEC/K whose filename names a Schedule C (schedule-c-<n>-...), the owner of that Schedule C.
owner_page: names printed on the page, matched against the taxpayer and spouse names on the case's prior-year
  1040 (page 1, first-name and last-name rows). A name matches when its first and last name both occur as words.
  Both names -> joint, one -> that person, neither -> unknown. The prior-year 1040 itself is joint when a spouse
  name is printed on it, taxpayer otherwise.
gold: owner_intake when present, else owner_page. owner_source = page when the page signal is resolved and agrees
  with intake (or intake is absent); intake when the gold value comes from intake alone.
"""
import json
import os
import re
import subprocess
from functools import lru_cache

from src.common.tcb import TY25, gold_label

INTAKE_LISTS = {
    "1099int": ("irs1040_scheduleb", "irs1099_int"),
    "1099div": ("irs1040_scheduleb", "irs1099_div"),
    "1099g": ("irs1040_schedule1", "irs1099_g"),
}


def _text(path, first=None, last=None):
    cmd = ["pdftotext", "-layout"] + (["-f", str(first), "-l", str(last)] if first else []) + [path, "-"]
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout


def _who(d):
    for k, v in d.items():
        if "who_applies_to" in k and isinstance(v, dict):
            return v.get("value")
    return None


@lru_cache(maxsize=None)
def case_people(case):
    """(taxpayer (first, last), spouse (first, last) or None, filing_status) for a case."""
    lines = [l for l in _text(os.path.join(TY25, case, "input", "1040_2024.pdf"), 1, 1).splitlines() if l.strip()]
    people = []
    for i, l in enumerate(lines):
        if re.search(r"(Your first name|spouse.s first name) and middle initial", l):
            row = re.split(r"\s{3,}", lines[i + 1].strip()) if i + 1 < len(lines) else []
            ok = len(row) >= 2 and not re.search(r"Home address|Last name", lines[i + 1])
            people.append((row[0].split()[0], row[1].split()[-1]) if ok else None)
    rd = json.load(open(os.path.join(TY25, case, "input", "remaining_data.json")))
    fs = rd.get("input", {}).get("return_data", {}).get("irs1040", {}).get("filing_status", {}).get("value")
    tp = people[0] if people else None
    sp = people[1] if len(people) > 1 else None
    return tp, sp, fs


@lru_cache(maxsize=None)
def _remaining(case):
    return json.load(open(os.path.join(TY25, case, "input", "remaining_data.json"))).get("input", {}).get("return_data", {})


def owner_intake(case, filename):
    info = gold_label(filename)
    prefix, idx = info["prefix"], info["index"]
    rd = _remaining(case)
    if prefix in INTAKE_LISTS:
        node = rd
        for k in INTAKE_LISTS[prefix]:
            node = node.get(k, {}) if isinstance(node, dict) else {}
        if isinstance(node, list) and idx and idx <= len(node):
            return _who(node[idx - 1])
        return None
    if prefix == "1099b":
        flat = []
        for grp in rd.get("irs8949", {}).get("irs1099_b_grp", []) or []:
            n = max(1, len(grp.get("irs1099_b", []) or []))
            flat += [_who(grp)] * n
        n_files = len([f for f in os.listdir(os.path.join(TY25, case, "input")) if f.startswith("1099b_")])
        return flat[idx - 1] if len(flat) == n_files and idx and idx <= len(flat) else None
    m = re.match(r"schedule-c-(\d+)-", info["linked_schedule"] or "")
    if prefix in ("1099misc", "1099nec", "1099k") and m:
        sc = rd.get("irs1040_schedulec", []) or []
        n = int(m.group(1))
        return _who(sc[n - 1]) if n <= len(sc) else None
    return None


def _has_name(text, name):
    return bool(name) and all(re.search(rf"\b{re.escape(p)}\b", text, re.I) for p in name)


def owner_page(case, filename, page_text):
    tp, sp, _ = case_people(case)
    if filename.startswith("1040_"):
        return "joint" if sp else "taxpayer"
    a, b = _has_name(page_text, tp), _has_name(page_text, sp)
    return "joint" if a and b else "taxpayer" if a else "spouse" if b else "unknown"


def owner_label(case, filename, page_text):
    oi = owner_intake(case, filename)
    op = owner_page(case, filename, page_text)
    if oi:
        return {"owner": oi, "owner_source": "page" if op == oi else "intake", "owner_page": op, "owner_intake": oi}
    return {"owner": op, "owner_source": "page", "owner_page": op, "owner_intake": ""}

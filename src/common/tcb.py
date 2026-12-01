"""TaxCalcBench TY25 inputs: file listing, gold labels, page text.

Gold form labels come from the TaxCalcBench input filename prefix, which is how TaxCalcBench names
each source document. Page text and the header/body/footer split reproduce kyotofin's
src/state.ts (linesOf + buildState) exactly so ablations are comparable.
"""
import os
import re
import subprocess
from dataclasses import dataclass

from .runlog import ROOT

TY25 = os.path.join(ROOT, "vendor", "tax-calc-bench", "tax_calc_bench", "ty25", "test_data")

# TaxCalcBench filename prefix -> kyotofin-style form id (IRS MeF naming, kebab-case).
PREFIX_TO_FORM = {
    "w2": "form-w-2",
    "w2g": "form-w-2g",
    "1040": "form-1040",
    "1099int": "form-1099-int",
    "1099b": "form-1099-b",
    "1099div": "form-1099-div",
    "1099r": "form-1099-r",
    "1099misc": "form-1099-misc",
    "1099g": "form-1099-g",
    "1099nec": "form-1099-nec",
    "1099k": "form-1099-k",
    "1099sa": "form-1099-sa",
    "1098": "form-1098",
    "1098t": "form-1098-t",
    "1098e": "form-1098-e",
}
# <prefix>_<n>.pdf | <prefix>_<n>_<business-slug>.pdf | 1040_<year>.pdf
FILENAME_RE = re.compile(r"^(?P<prefix>[a-z0-9]+?)_(?P<num>\d+)(?:_(?P<suffix>[a-z0-9-]+))?\.pdf$")


class LabelError(ValueError):
    pass


def gold_label(filename):
    """Fixed mapper: handles every TY25 filename, raises on anything it does not recognise."""
    m = FILENAME_RE.match(filename)
    if not m or m.group("prefix") not in PREFIX_TO_FORM:
        raise LabelError(f"unrecognised TaxCalcBench filename: {filename}")
    prefix, num, suffix = m.group("prefix"), m.group("num"), m.group("suffix")
    info = {"form_id": PREFIX_TO_FORM[prefix], "prefix": prefix, "index": int(num), "linked_schedule": None,
            "tax_year": 2025}
    if prefix == "1040":
        info["index"] = None
        info["tax_year"] = int(num)  # 1040_2024.pdf is the prior-year return
    if suffix:
        info["linked_schedule"] = suffix  # e.g. schedule-c-2-accounting: the Schedule C this 1099 feeds
    return info


def kyotofin_stem_label(filename, bench_map=PREFIX_TO_FORM):
    """kyotofin eval/run.ts benchJobs mapping, transcribed: returns None where run.ts throws."""
    stem = re.sub(r"_\d+$", "", filename[: -len(".pdf")]).replace("_2024", "", 1)
    return bench_map.get(stem)


def pdf_pages(path):
    out = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", out, re.M).group(1))


def page_lines(path, page):
    """kyotofin linesOf(pdftotext -layout): rstrip each line, drop empty lines."""
    out = subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), path, "-"],
                         capture_output=True, text=True, errors="replace").stdout
    return [l.rstrip() for l in out.split("\n") if l.strip()]


def split_state(lines, body_chars=2500):
    """kyotofin buildState: header = first 12 lines, footer = last 6 if >18 lines, body = rest[:2500]."""
    long = len(lines) > 18
    header = lines[:12]
    footer = lines[-6:] if long else []
    body = lines[12:-6] if long else lines[12:]
    return {"header": "\n".join(header), "body": "\n".join(body)[:body_chars],
            "body_full": "\n".join(body), "footer": "\n".join(footer)}


@dataclass
class Page:
    case: str
    file: str
    page: int
    page_count: int
    path: str
    gold: dict


def iter_files(root=TY25):
    for case in sorted(os.listdir(root)):
        inp = os.path.join(root, case, "input")
        if not os.path.isdir(inp):
            continue
        for f in sorted(os.listdir(inp)):
            if f.endswith(".pdf"):
                yield case, f, os.path.join(inp, f)


def iter_pages(root=TY25):
    for case, f, path in iter_files(root):
        n = pdf_pages(path)
        gold = gold_label(f)
        for p in range(1, n + 1):
            yield Page(case, f, p, n, path, gold)

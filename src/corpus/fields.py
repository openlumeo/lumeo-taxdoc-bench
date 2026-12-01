"""Coordinate-based box reader for flattened IRS information returns (pdftotext -bbox).

A box is located by its number word followed on the same row by the first word of its label. Its value is the first
token below the label (within VALUE_DY points) whose x-centre lies in the label's column, i.e. between the label's
left edge and the next label start on that row. Used to carry field values from a TaxCalcBench page into the
substitute tier; labels (form id, owner) never depend on this reader.
"""
import html
import re
import subprocess

WORD_RE = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
AMOUNT = re.compile(r"^\$?\(?-?[\d,]+(?:\.\d{1,2})?\)?$")
VALUE_DY = 34.0

BOXES = {
    "w2": {"wages": ("1", "Wages,"), "fed_wh": ("2", "Federal"), "ss_wages": ("3", "Social"), "ss_tax": ("4", "Social"),
           "med_wages": ("5", "Medicare"), "med_tax": ("6", "Medicare"), "state_wages": ("16", "State"),
           "state_tax": ("17", "State")},
    "1099int": {"interest": ("1", "Interest"), "early_penalty": ("2", "Early"), "fed_wh": ("4", "Federal"),
                "tax_exempt": ("8", "Tax-exempt")},
    "1099div": {"ordinary": ("1a", "Total"), "qualified": ("1b", "Qualified"), "cap_gain": ("2a", "Total"),
                "fed_wh": ("4", "Federal")},
    "1099b": {"proceeds": ("1d", "Proceeds"), "cost": ("1e", "Cost"), "fed_wh": ("4", "Federal")},
}
NAME_LABELS = {
    "w2": {"payer": r"Employer.s name", "recipient": r"Employee.s first name"},
    "1099int": {"payer": r"PAYER.S name", "recipient": r"RECIPIENT.S name"},
    "1099div": {"payer": r"PAYER.S name", "recipient": r"RECIPIENT.S name"},
    "1099b": {"payer": r"PAYER.S name", "recipient": r"RECIPIENT.S name"},
}


def words(path, page=1):
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), path, "-"],
                         capture_output=True, text=True, errors="replace").stdout
    return [{"x0": float(a), "y0": float(b), "x1": float(c), "y1": float(d), "t": html.unescape(t)}
            for a, b, c, d, t in WORD_RE.findall(out)]


def _same_row(a, b, tol=3.0):
    return abs(a["y1"] - b["y1"]) <= tol


def _find_label(ws, num, first):
    for i, w in enumerate(ws):
        if w["t"] != num:
            continue
        for v in ws[i + 1:i + 4]:
            if v["t"].startswith(first) and _same_row(w, v) and 0 <= v["x0"] - w["x1"] < 15:
                return w
    return None


def _column_right(ws, label):
    starts = [w["x0"] for w in ws if _same_row(w, label) and w["x0"] > label["x1"] + 20
              and re.fullmatch(r"\d{1,2}[a-z]?", w["t"])]
    return min(starts) if starts else label["x0"] + 170


def _label_numbers(ws):
    """Words that are box numbers: 1-2 digits (+letter) directly followed on the same row by a label word."""
    out = set()
    for i, w in enumerate(ws):
        if re.fullmatch(r"\d{1,2}[a-z]?", w["t"]):
            for v in ws[i + 1:i + 3]:
                if _same_row(w, v) and 0 <= v["x0"] - w["x1"] < 15 and re.match(r"[A-Za-z(]", v["t"]):
                    out.add(i)
                    break
    return out


def read_amount(ws, num, first):
    lab = _find_label(ws, num, first)
    if not lab:
        return None
    right = _column_right(ws, lab)
    skip = _label_numbers(ws)
    cands = [w for i, w in enumerate(ws) if i not in skip and lab["y1"] < w["y0"] + 1 and w["y0"] - lab["y1"] < VALUE_DY
             and lab["x0"] - 6 <= (w["x0"] + w["x1"]) / 2 < right and AMOUNT.match(w["t"]) and w["t"] != "$"]
    cands.sort(key=lambda w: (w["y0"], w["x0"]))
    return float(cands[0]["t"].strip("$()").replace(",", "") or 0) if cands else None


def read_name(ws, label_rx):
    rows = {}
    for w in ws:
        rows.setdefault(round(w["y1"]), []).append(w)
    keys = sorted(rows)
    for k in keys:
        line = " ".join(w["t"] for w in sorted(rows[k], key=lambda w: w["x0"]))
        m = re.search(label_rx, line)
        if not m:
            continue
        lab_x = min(w["x0"] for w in rows[k])
        for k2 in keys:
            if k2 <= k + 2 or k2 > k + 40:
                continue
            seg = [w for w in sorted(rows[k2], key=lambda w: w["x0"]) if w["x0"] < lab_x + 200]
            txt = " ".join(w["t"] for w in seg).strip()
            if txt and not re.search(r"(name|address|number|Street|TIN|\$)", txt, re.I):
                return txt
    return ""


def read_fields(form_prefix, path, page=1):
    ws = words(path, page)
    out = {k: read_amount(ws, *spec) for k, spec in BOXES.get(form_prefix, {}).items()}
    for k, rx in NAME_LABELS.get(form_prefix, {}).items():
        out[k] = read_name(ws, rx)
    return out

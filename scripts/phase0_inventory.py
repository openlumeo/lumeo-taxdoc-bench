"""Phase 0: inventory of the Archive dataset. Local tools only, no network.

Writes:
  results/phase0/files.csv        one row per file
  results/phase0/pdf_pages.csv    one row per PDF page (text chars, form ids seen)
  results/phase0/pii_counts.csv   per-file counts of PII-shaped patterns (never values)
  results/phase0/summary.json     aggregate counts used by phase0_inventory.md
  results/run_log.jsonl           appended run record
"""
import csv
import datetime as dt
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from collections import Counter, defaultdict

import openpyxl
import pypdf
from PIL import Image

ARCHIVE = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ARCHIVE_DIR", os.path.expanduser("~/Downloads/Archive"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "phase0")
os.makedirs(OUT, exist_ok=True)

SCAN_THRESHOLD = 60  # pdftotext chars below this on a page => likely scan

# ---------------------------------------------------------------- PII patterns
SSN_RE = re.compile(r"(?<![\d-])(\d{3})-(\d{2})-(\d{4})(?![\d-])")
SSN_MASKED_RE = re.compile(r"(?<![\w-])[\dX]{3}-[\dX]{2}-[\dX]{4}(?![\w-])")
EIN_RE = re.compile(r"(?<![\d-])(\d{2})-(\d{7})(?![\d-])")
# IRS-assigned EIN prefixes (campus codes), per IRS "How EINs are assigned".
EIN_PREFIXES = {f"{i:02d}" for i in list(range(1, 7)) + list(range(10, 17)) + list(range(20, 28))
                + list(range(30, 49)) + list(range(50, 69)) + list(range(71, 78))
                + list(range(80, 89)) + list(range(90, 96)) + [98, 99]}
PAN_RE = re.compile(r"(?<![A-Z0-9])[A-Z]{3}[ABCFGHLJPT][A-Z]\d{4}[A-Z](?![A-Z0-9])")
GSTIN_RE = re.compile(r"(?<![A-Z0-9])\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z](?![A-Z0-9])")
AADHAAR_RE = re.compile(r"(?<!\d)([2-9]\d{3})[ -]?(\d{4})[ -]?(\d{4})(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
PHONE_RE = re.compile(r"\(?\b(\d{3})\)?[ .-]?(\d{3})[ .-]?(\d{4})\b")
STREET_RE = re.compile(
    r"\b\d{1,6}\s+(?:[A-Z][A-Za-z]+\.?\s+){1,4}"
    r"(?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Ln|Lane|Blvd|Boulevard|Way|Ct|Court|Pl|Place|"
    r"Ter|Terrace|Pkwy|Parkway|Cir|Circle|Hwy|Highway|Sq|Square|Trl|Trail|Mission|Plaza|Loop|"
    r"Crossing|Pass|Ridge|Point|Path|Run|Row|Marg|Nagar)\b\.?"
)
RESERVED_EMAIL_DOMAINS = {"example.com", "example.net", "example.org"}

# Verhoeff tables for Aadhaar checksum
_D = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],
      [4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],
      [8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_P = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
      [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]


def verhoeff_ok(num: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def pii_counts(text: str) -> Counter:
    c = Counter()
    for a, g, s in SSN_RE.findall(text):
        if a.startswith("9"):
            c["ssn_shape_9xx_excluded"] += 1
        elif a in ("000", "666") or g == "00" or s == "0000":
            c["ssn_shape_invalid_structure"] += 1
        else:
            c["ssn_valid_structure"] += 1
    c["ssn_masked_with_X"] = sum(1 for m in SSN_MASKED_RE.findall(text) if "X" in m)
    for p, _ in EIN_RE.findall(text):
        c["ein_valid_prefix" if p in EIN_PREFIXES else "ein_shape_invalid_prefix"] += 1
    gst = GSTIN_RE.findall(text)
    c["gstin_valid_structure"] = len(gst)
    c["pan_valid_structure"] = len(PAN_RE.findall(text))
    for a, b, d in AADHAAR_RE.findall(text):
        n = a + b + d
        c["aadhaar_verhoeff_valid" if verhoeff_ok(n) else "aadhaar_shape_checksum_fail"] += 1
    for dom in EMAIL_RE.findall(text):
        c["email_reserved_example_domain" if dom.lower() in RESERVED_EMAIL_DOMAINS else "email_other_domain"] += 1
    for area, exch, line in PHONE_RE.findall(text):
        c["phone_555_fictional" if exch == "555" else "phone_other"] += 1
    c["street_address_shape"] = len(STREET_RE.findall(text))
    return +c  # drop zeros


# ---------------------------------------------------------------- form id detection
FORM_ID_RE = re.compile(
    r"Form\s+(W-2G|W-2|W-3|W-4|W-9|W-8BEN(?:-E)?|SSA-1099|RRB-1099(?:-R)?|1099-[A-Z]+|1098(?:-[A-Z]+)?|"
    r"1095-[ABC]|5498(?:-[A-Z]+)?|13614-C|1040(?:-[A-Z]+)?|8949|8962|8889|8812|6744|1065|1120-?S?)\b"
)
FORM_TITLE_HINTS = {
    "Wage and Tax Statement": "W-2",
    "Interest Income": "1099-INT",
    "Dividends and Distributions": "1099-DIV",
    "Distributions From Pensions": "1099-R",
    "Tuition Statement": "1098-T",
    "Student Loan Interest Statement": "1098-E",
    "Health Insurance Marketplace Statement": "1095-A",
    "Nonemployee Compensation": "1099-NEC",
    "Payment Card and Third Party Network": "1099-K",
    "Cancellation of Debt": "1099-C",
    "Certain Gambling Winnings": "W-2G",
    "Social Security Benefit Statement": "SSA-1099",
    "Proceeds From Broker": "1099-B",
    "Distributions From an HSA": "1099-SA",
    "Miscellaneous Information": "1099-MISC",
    "Intake/Interview & Quality Review Sheet": "13614-C",
    "Certain Government Payments": "1099-G",
}


def pdftotext_page(path, p):
    r = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-layout", path, "-"],
                       capture_output=True, text=True, errors="replace")
    return r.stdout


def md5(path, bs=1 << 20):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(bs), b""):
            h.update(b)
    return h.hexdigest()


def tool_version(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[0]


def main():
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    files, pages, pii_rows = [], [], []
    summary = defaultdict(Counter)

    all_paths = []
    for d, _, fs in os.walk(ARCHIVE):
        for f in fs:
            all_paths.append(os.path.join(d, f))
    all_paths.sort()

    fatura_text_sample_check = []
    for path in all_paths:
        rel = os.path.relpath(path, ARCHIVE)
        ext = os.path.splitext(path)[1].lower().lstrip(".") or "(none)"
        size = os.path.getsize(path)
        row = dict(path=rel, ext=ext, size_bytes=size, md5=md5(path), pages="", text_chars="",
                   pages_under_60_chars="", text_layer="", width_px="", height_px="",
                   inferred_kind="", form_id="", jurisdiction="", year="", provenance="",
                   label_source="", synthetic_or_real="")
        text_for_pii = ""

        if ext == "pdf":
            r = pypdf.PdfReader(path)
            info = r.metadata or {}
            n = len(r.pages)
            fields = r.get_fields() or {}
            filled = sum(1 for v in fields.values() if v.get("/V") not in (None, "", "/Off", "Off"))
            per_page_chars, ids_all = [], Counter()
            for p in range(1, n + 1):
                t = pdftotext_page(path, p)
                text_for_pii += t + "\n"
                ids = sorted(set(FORM_ID_RE.findall(t)))
                hints = sorted({v for k, v in FORM_TITLE_HINTS.items() if k in t})
                omb = len(re.findall(r"OMB No\.?\s*1545-\d{4}", t))
                ids_all.update(ids)
                per_page_chars.append(len(t.strip()))
                pages.append(dict(path=rel, page=p, text_chars=len(t.strip()),
                                  form_ids_in_text=";".join(ids), form_title_hints=";".join(hints),
                                  omb_numbers=omb, has_copy_marker=int(bool(re.search(r"\bCopy [A-D12]\b", t))),
                                  facsimile=int(omb > 0 and bool(hints))))
            title = str(info.get("/Title", ""))
            row.update(pages=n, text_chars=sum(per_page_chars),
                       pages_under_60_chars=sum(1 for c in per_page_chars if c < SCAN_THRESHOLD),
                       text_layer="yes" if all(c >= SCAN_THRESHOLD for c in per_page_chars) else
                       ("partial" if any(c >= SCAN_THRESHOLD for c in per_page_chars) else "no"))
            m = re.search(r"Form\s+([\w-]+)|Schedule\s+(\w)", title)
            fid = title
            if "Schedule C" in title:
                fid = "Schedule C (Form 1040)"
            elif m:
                fid = m.group(1)
            yr = re.search(r"(20\d\d)", title)
            row.update(form_id=fid, jurisdiction="US-federal", year=yr.group(1) if yr else "",
                       provenance=f"IRS-published PDF (Author={info.get('/Author','')}, Creator={info.get('/Creator','')})",
                       label_source="filename + PDF /Title metadata")
            if fid == "6744":
                heads = {h for h in re.findall(r"Scenario\s+\d+:\s+([A-Z][a-z]+(?:\s+(?:and\s+)?[A-Z][a-z]+)*)", text_for_pii)
                         if not re.match(r"(Test|Retest|Interview)\b", h)}
                summary["name_fields"]["f6744_distinct_scenario_taxpayer_headings"] = len(heads)
                row.update(inferred_kind="IRS VITA/TCE test booklet with fictional scenario documents",
                           synthetic_or_real="fictional (IRS training scenarios, IDs masked)")
            else:
                row.update(inferred_kind=f"blank IRS form ({filled}/{len(fields)} AcroForm fields filled)",
                           synthetic_or_real="blank form, no taxpayer data")
            summary["pdf_form"][fid] += 1

        elif ext == "jpg":
            with Image.open(path) as im:
                w, h = im.size
            tmpl = re.match(r"(Template\d+)_Instance\d+", os.path.basename(path))
            row.update(width_px=w, height_px=h, text_layer="n/a (raster image)",
                       inferred_kind="synthetic invoice image (FATURA)", form_id="invoice",
                       jurisdiction="mixed/synthetic (see currency + tax-type counts)",
                       provenance="FATURA, Zenodo 10.5281/zenodo.8261508, CC-BY-4.0",
                       label_source="field-level bbox annotations (no document-type label)",
                       synthetic_or_real="synthetic (template-generated)")
            summary["fatura_template"][tmpl.group(1) if tmpl else "?"] += 1

        elif ext == "json" and "/Annotations/" in path:
            fmt = path.split("/Annotations/")[1].split("/")[0]
            row.update(inferred_kind=f"FATURA annotation ({fmt})", form_id="invoice",
                       provenance="FATURA, Zenodo 10.5281/zenodo.8261508, CC-BY-4.0",
                       label_source="this file is a label (field-level)", synthetic_or_real="synthetic")
            if fmt == "Original_Format":
                d = json.load(open(path))
                other = d.get("OTHER", {})
                text_for_pii = other.get("text", "") if isinstance(other, dict) else ""
                # jurisdiction signals per invoice (local inference only)
                cur = re.findall(r"\b(USD|EUR|GBP|INR|CAD|AUD|JPY|CHF|CNY|Rs\.?|\$|€|£|₹)", text_for_pii)
                summary["fatura_currency"][cur[0] if cur else "none"] += 1
                tax_text = (d.get("TAX") or {}).get("text", "") if isinstance(d.get("TAX"), dict) else ""
                taxes = re.findall(r"\b(VAT|GST|IGST|CGST|SGST|Sales Tax)\b", tax_text)
                summary["fatura_taxtype"][taxes[0] if taxes else ("other" if tax_text else "no TAX field")] += 1
                buyer = (d.get("BUYER") or {}).get("text", "") if isinstance(d.get("BUYER"), dict) else ""
                summary["name_fields"]["fatura_buyer_blocks"] += int(bool(buyer))
                summary["fatura_has_gstin_field"]["yes" if ("GSTIN_BUYER" in d or "GSTIN_SELLER" in d) else "no"] += 1
                summary["fatura_title"][(d.get("TITLE") or {}).get("text", "none").strip().upper()[:30]
                                        if isinstance(d.get("TITLE"), dict) else "none"] += 1
            summary["fatura_annotation_format"][fmt] += 1

        elif ext == "json":
            d = json.load(open(path))
            row.update(inferred_kind="Zenodo record metadata", form_id="n/a",
                       provenance="Zenodo API record " + str(d.get("id")),
                       label_source="n/a", synthetic_or_real="metadata (public dataset authors only)")
            text_for_pii = json.dumps(d)

        elif ext == "csv":
            with open(path, newline="", errors="replace") as f:
                rows = list(csv.reader(f))
            text_for_pii = "\n".join(",".join(r) for r in rows)
            base = os.path.basename(path)
            if base.startswith("strat1_"):
                row.update(inferred_kind=f"FATURA split list ({len(rows)-1} rows)", form_id="n/a",
                           label_source="split assignment", synthetic_or_real="synthetic")
            else:
                row.update(inferred_kind=f"invoice line records ({len(rows)-1} rows x {len(rows[0])} cols)",
                           form_id="invoice-ledger", jurisdiction="multi-country (country column)",
                           label_source="column headers", synthetic_or_real="assessed below")
                countries = Counter(r[rows[0].index("customer_country")] for r in rows[1:]) if "customer_country" in rows[0] else {}
                summary["invoice_records_country"].update(countries)
                summary["invoice_records_currency"].update(Counter(r[rows[0].index("currency")] for r in rows[1:]))
                hdr = rows[0]
                names = {r[hdr.index("customer_name")] for r in rows[1:]}
                summary["name_fields"]["invoice_records_distinct_customer_names"] = len(names)
                summary["name_fields"]["invoice_records_names_with_org_suffix"] = sum(
                    1 for n in names if re.search(r"\b(Inc|LLC|Ltd|GmbH|Corp|Corporation|Co|Group|Pty|SA|AG|KK|Sons|"
                                                  r"Consulting|Solutions|Services|Partners|Technologies|Tech|Pvt)\b\.?", n))
                local = Counter(r[hdr.index("customer_email")].split("@")[0].lower() for r in rows[1:] if "@" in r[hdr.index("customer_email")])
                role = {"accounts", "billing", "orders", "finance", "info", "contact", "sales", "admin", "ar",
                        "office", "payables", "ap", "support", "hello", "invoices"}
                summary["name_fields"]["invoice_records_email_role_mailbox_rows"] = sum(v for k, v in local.items() if k in role)
                summary["name_fields"]["invoice_records_email_other_local_part_rows"] = sum(v for k, v in local.items() if k not in role)
            row.update(pages=len(rows) - 1)

        elif ext == "xlsx":
            wb = openpyxl.load_workbook(path, read_only=True)
            ws = wb.worksheets[0]
            rows = [[("" if v is None else str(v)) for v in r] for r in ws.iter_rows(values_only=True)]
            text_for_pii = "\n".join(",".join(r) for r in rows)
            row.update(pages=len(rows) - 1, inferred_kind=f"accounting ledger ({len(rows)-1} rows; cols: {'|'.join(rows[0])})",
                       form_id="ledger", jurisdiction="multi-currency (no country column)",
                       label_source="column headers", synthetic_or_real="assessed below")
            hdr = rows[0]
            if "Currency" in hdr:
                summary[os.path.basename(path) + "_currency"].update(Counter(r[hdr.index("Currency")] for r in rows[1:]))
            if "Vendor" in hdr:
                summary["name_fields"]["accounts_payable_distinct_vendors"] = len({r[hdr.index("Vendor")] for r in rows[1:]})

        elif ext == "txt":
            text_for_pii = open(path, errors="replace").read()
            row.update(inferred_kind="FATURA template-level split (strategy 2)", form_id="n/a",
                       label_source="split assignment", synthetic_or_real="synthetic")
        else:
            row.update(inferred_kind="OS metadata file" if os.path.basename(path) == ".DS_Store" else "unknown")

        if text_for_pii:
            c = pii_counts(text_for_pii)
            if c:
                pii_rows.append(dict(path=rel, **c))
                for k, v in c.items():
                    summary["pii_total"][k] += v
                    summary["pii_files"][k] += 1
        files.append(row)
        summary["ext"][ext] += 1

    # FATURA: split encoded in HF/COCO annotation filenames (<stem>_hugg_<split>.json)
    ann = os.path.join(ARCHIVE, "invoices_dataset_final", "Annotations")
    hf_split = {}
    for fn in os.listdir(os.path.join(ann, "layoutlm_HF_format")):
        m = re.match(r"(Template(\d+)_Instance\d+)_hugg_(\w+)\.json$", fn)
        if m:
            hf_split[m.group(1)] = m.group(3)
            summary["fatura_filename_split_instances"][m.group(3)] += 1
    tmpl_split = defaultdict(set)
    for stem, sp in hf_split.items():
        tmpl_split[sp].add(int(re.match(r"Template(\d+)", stem).group(1)))
    summary["fatura_filename_split_templates"] = Counter({k: len(v) for k, v in tmpl_split.items()})
    s2 = open(os.path.join(ARCHIVE, "invoices_dataset_final", "Strat2_Split.txt")).read()
    s2_train = set(map(int, re.search(r"train_inds\s*=\s*\[([^\]]*)\]", s2).group(1).split(",")))
    summary["fatura_split_conflict"]["strat2_train_templates"] = len(s2_train)
    summary["fatura_split_conflict"]["filename_train_templates_also_in_strat2_train"] = len(tmpl_split["train"] & s2_train)
    summary["fatura_split_conflict"]["filename_test_templates_in_strat2_train"] = len(tmpl_split["test"] & s2_train)
    summary["fatura_split_conflict"]["strat2_test_equals_dev"] = int("test_inds = dev_inds" in s2)

    # FATURA: do the HF-format words match the Original_Format text? check 50 instances
    cover = []
    for stem in sorted(hf_split)[:50]:
        o = json.load(open(os.path.join(ann, "Original_Format", stem + ".json")))
        h = json.load(open(os.path.join(ann, "layoutlm_HF_format", f"{stem}_hugg_{hf_split[stem]}.json")))
        otoks = set(re.findall(r"\w+", (o.get("OTHER") or {}).get("text", "")))
        htoks = set(re.findall(r"\w+", " ".join(h.get("words", []))))
        if otoks:
            cover.append(len(otoks & htoks) / len(otoks))
    summary["fatura_format_text_overlap"]["checked"] = len(cover)
    summary["fatura_format_text_overlap"]["mean_share_of_original_tokens_in_hf_words"] = round(sum(cover) / len(cover), 3)
    summary["fatura_format_text_overlap"]["min_share"] = round(min(cover), 3)

    # duplicates by md5
    by_md5 = defaultdict(list)
    for r in files:
        by_md5[r["md5"]].append(r["path"])
    dups = {k: v for k, v in by_md5.items() if len(v) > 1}

    def wcsv(name, rows):
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        with open(os.path.join(OUT, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, restval=0)
            w.writeheader()
            w.writerows(rows)

    wcsv("files.csv", files)
    wcsv("pdf_pages.csv", pages)
    wcsv("pii_counts.csv", pii_rows)
    json.dump({"archive": ARCHIVE, "n_files": len(files), "duplicates_md5": dups,
               **{k: dict(v) for k, v in summary.items()}},
              open(os.path.join(OUT, "summary.json"), "w"), indent=2, default=str)

    script_sha = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
    commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "scripts/"],
                                capture_output=True, text=True).stdout.strip())
    with open(os.path.join(ROOT, "results", "run_log.jsonl"), "a") as f:
        f.write(json.dumps({
            "step": "phase0_inventory", "started_utc": started,
            "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "command": " ".join([os.path.relpath(sys.executable, ROOT)] + [os.path.relpath(__file__, ROOT)] + sys.argv[1:]),
            "commit": commit or None, "scripts_dirty": dirty, "script_sha256": script_sha,
            "model_ids": [], "api_calls": 0, "cost_usd": 0.0,
            "tools": {"python": platform.python_version(), "pypdf": pypdf.__version__,
                      "openpyxl": openpyxl.__version__, "pdftotext": tool_version(["pdftotext", "-v"])},
            "outputs": ["results/phase0/files.csv", "results/phase0/pdf_pages.csv",
                        "results/phase0/pii_counts.csv", "results/phase0/summary.json"],
        }) + "\n")
    print(f"files={len(files)} pdf_pages={len(pages)} pii_rows={len(pii_rows)} dup_groups={len(dups)}")


if __name__ == "__main__":
    main()

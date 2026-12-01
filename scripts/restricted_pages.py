"""Pages whose text is not redistributed (repo split): state-form pages (test corpus and confirmation set) and the
confirmation set's university and TRACES sample pages. Their sources are public URLs; the text is re-created locally.

  --write-hashes  record item id, text path, SHA-256, source URL, page and extraction method of every restricted page
                  (data/restricted_text_hashes.csv; run where the text exists).
  --fetch         download each source PDF from its URL (to data/raw/restricted/), re-extract the page text with the
                  recorded method (pdftotext -layout for one page, or Tesseract on a 300 dpi render), write it to the
                  manifest's text path and compare it with the recorded SHA-256. A different poppler or Tesseract
                  version can change bytes; mismatches are reported, not hidden.
Usage: python scripts/restricted_pages.py --fetch   (needs poppler and Tesseract)
"""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HASHES = os.path.join(ROOT, "data", "restricted_text_hashes.csv")
FIELDS = ["item_id", "manifest", "text_path", "sha256", "url", "source_file", "page", "method"]


def restricted_rows():
    """(row, manifest, url, source_file, method) for every restricted page."""
    out = []
    state_urls = {s["file"]: s["url"] for s in json.load(open(os.path.join(ROOT, "data", "state_forms", "sources.json")))}
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "manifest.csv"))):
        if r["data_origin"] == "public_blank_form" and r["tier"] == "open_set":
            f = os.path.basename(r["file"])
            out.append((r, "data/manifest.csv", state_urls[f], f, "pdftotext"))
    conf = os.path.join(ROOT, "data", "confirmation")
    cs = {s["file"]: s["url"] for s in json.load(open(os.path.join(conf, "state_sources_fetched.json")))}
    ps = {s["id"]: s for s in json.load(open(os.path.join(conf, "public_sample_sources_fetched.json")))}
    for r in csv.DictReader(open(os.path.join(conf, "manifest.csv"))):
        f = os.path.basename(r["file"])
        if r["tier"] == "conf_state_forms":
            out.append((r, "data/confirmation/manifest.csv", cs[f], f, "pdftotext"))
        elif r["tier"] == "conf_public_samples" and not r["source"].startswith("IRS"):
            method = "tesseract300" if "tesseract" in r["notes"] else "pdftotext"
            out.append((r, "data/confirmation/manifest.csv", ps[f[:-4]]["url"], f, method))
    return out


def extract(pdf, page, method):
    if method == "pdftotext":
        return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), pdf, "-"],
                              capture_output=True, text=True, errors="replace").stdout
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-r", "300", "-f", str(page), "-l", str(page), "-png", pdf, os.path.join(td, "p")],
                       capture_output=True)
        png = sorted(f for f in os.listdir(td) if f.endswith(".png"))[0]
        return subprocess.run(["tesseract", os.path.join(td, png), "-"], capture_output=True, text=True).stdout


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write-hashes", action="store_true")
    g.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    if a.write_hashes:
        with open(HASHES, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            for r, mf, url, src, method in restricted_rows():
                w.writerow({"item_id": r["item_id"], "manifest": mf, "text_path": r["text_path"],
                            "sha256": sha(os.path.join(ROOT, r["text_path"])), "url": url, "source_file": src,
                            "page": r["page"], "method": method})
        print("wrote", HASHES)
        return
    rows = list(csv.DictReader(open(HASHES)))
    dest = os.path.join(ROOT, "data", "raw", "restricted")
    os.makedirs(dest, exist_ok=True)
    ok = bad = failed = 0
    for r in rows:
        pdf = os.path.join(dest, r["source_file"])
        if not os.path.exists(pdf):
            try:
                req = urllib.request.Request(r["url"], headers={"User-Agent": "Mozilla/5.0 lumeo-taxdoc-bench"})
                open(pdf, "wb").write(urllib.request.urlopen(req, timeout=120).read())
            except Exception as e:  # noqa: BLE001
                print("download failed:", r["source_file"], type(e).__name__)
                failed += 1
                continue
        text = extract(pdf, int(r["page"]), r["method"])
        out = os.path.join(ROOT, r["text_path"])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w", encoding="utf-8").write(text)
        if sha(out) == r["sha256"]:
            ok += 1
        else:
            bad += 1
            print("hash differs:", r["item_id"])
    print(f"{ok} pages match the recorded SHA-256, {bad} differ, {failed} could not be downloaded (of {len(rows)})")
    sys.exit(0 if bad == failed == 0 else 1)


if __name__ == "__main__":
    main()

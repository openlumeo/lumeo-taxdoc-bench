"""Text-level transforms for the id_masked and degraded tiers.

id_masked: removes printed form identifiers from page text, replacing each removed span with spaces of the same
length so the layout is kept. Removed: form numbers (with "Form"/"Schedule"/"Forms" context, hyphenated
information-return ids such as 1099-INT, W-2/W-2G/W-3/W-9, and irs.gov/FormXXXX URLs), OMB numbers, "Copy X"
markers, revision lines ("Rev. ..."). Addition to the original list (approved at CHECKPOINT 2, decision 5): catalog
numbers ("Cat. No. 10220R"), which identify a form almost uniquely, like the OMB number.

degraded: renders a page at 150 dpi (pdftoppm), applies a Gaussian blur and a 1-3 degree rotation drawn from a
per-item seed, and OCRs the result with Tesseract (eng, psm 3).
"""
import hashlib
import os
import random
import re
import subprocess
import tempfile

from PIL import Image, ImageFilter

FORM_TOKEN = (r"(?:W-?2G|W-?2C?|W-?3|W-?4|W-?8[A-Z-]*|W-?9|SSA-1099|RRB-1099(?:-R)?|"
              r"\d{4}(?:-[A-Z]{1,4})?|\d{3}(?:-[A-Z]{1,4})?)")
MASK_PATTERNS = [
    ("omb", re.compile(r"OMB\s*No\.?\s*\d{4}\s*-\s*\d{4}", re.I)),
    ("url", re.compile(r"(?:www\.)?irs\.gov/(?:Form|form|Forms|forms)[\w-]*", re.I)),
    ("form_s", re.compile(rf"\bForm\(s\):?(?:\s+(?:\d\s+)?(?:{FORM_TOKEN}|1099)\b,?)+")),
    ("form_ctx", re.compile(rf"\b(?:Forms?|Schedule\s+[A-Z0-9-]+\s*\(Form)\s+{FORM_TOKEN}(?:\s*(?:,|or|and)\s*{FORM_TOKEN})*\)?")),
    ("info_return", re.compile(r"\b(?:1099|1098|5498|1097|1095|1042)-?(?:[A-Z]{1,4})\b")),
    ("w_form", re.compile(r"\bW-(?:2G|2C|2|3|4|8[A-Z-]*|9)\b")),
    ("copy", re.compile(r"\bCopy\s+(?:[A-D]|[12])\b")),
    ("revision", re.compile(r"\(?\bRev\.\s*(?:[A-Z][a-z]+\.?\s*)?(?:\d{1,2}\s*-\s*)?\d{4}\)?")),
    ("catalog", re.compile(r"\bCat\.\s*No\.\s*\w+")),
]


def mask_text(text):
    """Return (masked_text, counts per pattern)."""
    counts = {}
    for name, rx in MASK_PATTERNS:
        n = 0

        def blank(m):
            nonlocal n
            n += 1
            return re.sub(r"\S", " ", m.group(0))
        text = rx.sub(blank, text)
        counts[name] = n
    return text, counts


def item_seed(item_id):
    return int(hashlib.sha256(item_id.encode()).hexdigest()[:8], 16)


def degrade_page(pdf_path, page, item_id, png_out, dpi=150):
    """Render, blur, skew, OCR. Returns (ocr_text, params)."""
    rng = random.Random(item_seed(item_id))
    angle = rng.uniform(1.0, 3.0) * rng.choice([-1, 1])
    radius = rng.uniform(0.6, 1.0)
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "p")
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png", "-singlefile",
                        pdf_path, base], check=True)
        im = Image.open(base + ".png").convert("L")
    im = im.filter(ImageFilter.GaussianBlur(radius)).rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=255)
    os.makedirs(os.path.dirname(png_out), exist_ok=True)
    im.save(png_out, optimize=True)
    ocr = subprocess.run(["tesseract", png_out, "-", "-l", "eng", "--psm", "3"], capture_output=True, text=True).stdout
    return ocr, {"dpi": dpi, "blur_radius": round(radius, 3), "rotation_deg": round(angle, 3)}


def ocr_image(img_path):
    return subprocess.run(["tesseract", img_path, "-", "-l", "eng", "--psm", "3"], capture_output=True, text=True).stdout

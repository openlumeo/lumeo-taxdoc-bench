"""Phase 2: assemble data/manifest.csv from data/manifest_parts/*.csv, run integrity checks, compute tier statistics,
and draw five sample pages per tier (seeded) for CHECKPOINT 2.

Checks (the script exits non-zero if any fails): unique item_id; enum values; text file exists for every row except
none; derived rows share their source's split; each tier has a test split; gold present except vita_samples.
Also reports the "Form <id>" regex baseline (full-page, bottom-up; scripts/finding1_regex_geometric.py rules applied to
text lines) per tier as a sanity check of tier difficulty. No model is involved.
"""
import base64
import collections
import csv
import io
import json
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402
from src.corpus.schema import COLUMNS, OWNER_SOURCES, OWNERS, TIERS  # noqa: E402
from src.corpus.splits import SEED  # noqa: E402

DATA = os.path.join(ROOT, "data")
HOME = os.path.expanduser("~")
FORM_RE = re.compile(r"\bForm\s+(W-2G|W-2|W-\d+[A-Z]*|SSA-1099|RRB-1099(?:-R)?|\d{3,4}(?:-[A-Z]{1,4})?)\b")


def regex_bottom_up(text):
    hits = FORM_RE.findall(text)
    return "form-" + hits[-1].lower() if hits else None


def thumb(row, width=360):
    from PIL import Image
    if row["image_path"]:
        p = row["image_path"]
        p = os.path.join(ROOT, p) if p.startswith("data/") else os.path.join(HOME, p)
        im = Image.open(p)
    else:
        f = row["file"]
        pdf = os.path.join(ROOT, f) if os.path.exists(os.path.join(ROOT, f)) else os.path.join(HOME, f)
        if not os.path.exists(pdf):
            pdf = os.path.join(ROOT, row["source_path"])
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["pdftoppm", "-r", "50", "-f", row["page"], "-l", row["page"], "-png", "-singlefile", pdf,
                            os.path.join(td, "t")], check=True)
            im = Image.open(os.path.join(td, "t.png"))
            im.load()
    im = im.convert("RGB")
    im.thumbnail((width, int(width * 1.5)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=70)
    return base64.b64encode(buf.getvalue()).decode()


def main():
    started = now()
    rows = []
    for part in sorted(os.listdir(os.path.join(DATA, "manifest_parts"))):
        rows += list(csv.DictReader(open(os.path.join(DATA, "manifest_parts", part))))
    errors = []
    ids = collections.Counter(r["item_id"] for r in rows)
    errors += [f"duplicate item_id {k}" for k, v in ids.items() if v > 1]
    by_id = {r["item_id"]: r for r in rows}
    for r in rows:
        if r["tier"] not in TIERS:
            errors.append(f"bad tier {r['item_id']}")
        if r["split"] not in ("train", "dev", "test"):
            errors.append(f"bad split {r['item_id']}")
        if r["tier"] != "vita_samples":
            if r["owner"] not in OWNERS or r["owner_source"] not in OWNER_SOURCES:
                errors.append(f"bad owner {r['item_id']}: {r['owner']}/{r['owner_source']}")
            if not r["gold_form_id"]:
                errors.append(f"missing gold {r['item_id']}")
        if not r["text_path"] or not os.path.exists(os.path.join(ROOT, r["text_path"])):
            errors.append(f"missing text {r['item_id']}")
        for d in filter(None, r["derived_from"].split(";")):
            if d in by_id and by_id[d]["split"] != r["split"]:
                errors.append(f"split mismatch {r['item_id']} vs {d}")
    for t in TIERS:
        if not any(r["tier"] == t and r["split"] == "test" for r in rows):
            errors.append(f"tier {t} has no test rows")

    with open(os.path.join(DATA, "manifest.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)

    stats = {}
    for t in TIERS:
        tr = [r for r in rows if r["tier"] == t]
        reg = [regex_bottom_up(open(os.path.join(ROOT, r["text_path"]), encoding="utf-8").read()) for r in tr]
        gold_single = [r["gold_form_id"] for r in tr]
        correct = sum(1 for g, p in zip(gold_single, reg) if g and p and p in g.split(";"))
        scorable = sum(1 for g in gold_single if g)
        stats[t] = {
            "pages": len(tr), "documents": len({(r["group_id"], r["file"]) for r in tr}),
            "groups": len({r["group_id"] for r in tr}),
            "split_pages": dict(collections.Counter(r["split"] for r in tr)),
            "gold_labels": dict(collections.Counter(r["gold_form_id"] or "(pending)" for r in tr).most_common()),
            "owner": dict(collections.Counter(f"{r['owner']}/{r['owner_source']}" for r in tr)),
            "jurisdiction": dict(collections.Counter(r["jurisdiction"] for r in tr)),
            "origin": dict(collections.Counter(r["data_origin"] for r in tr)),
            "regex_baseline_correct": f"{correct}/{scorable}",
            "regex_returns_a_form_id": f"{sum(1 for p in reg if p)}/{len(tr)}",
            "text_chars_median": sorted(len(open(os.path.join(ROOT, r["text_path"]), encoding="utf-8").read()) for r in tr)[len(tr) // 2] if tr else 0,
        }

    rng = random.Random(f"{SEED}-samples")
    samples = {}
    for t in TIERS:
        tr = [r for r in rows if r["tier"] == t]
        by_group = collections.defaultdict(list)
        for r in tr:
            by_group[r["group_id"]].append(r)
        gs = sorted(by_group)
        rng.shuffle(gs)
        pick = [rng.choice(by_group[g]) for g in gs[:5]]
        if len(pick) < 5:
            rest = [r for r in tr if r not in pick]
            pick += rng.sample(rest, min(5 - len(pick), len(rest)))
        samples[t] = pick
    html = ["<!doctype html><meta charset=utf-8><title>Phase 2 samples</title><style>body{font:13px system-ui;margin:16px}"
            "h2{margin:24px 0 8px}.row{display:flex;gap:12px;flex-wrap:wrap}.c{width:360px}"
            ".c img{width:360px;border:1px solid #ccc}.m{font:11px ui-monospace,monospace;word-break:break-all}</style>",
            "<h1>Phase 2: five sample pages per tier</h1>", "<p>Image: the rendered page (for id_masked, the unmasked source page). Grey box: first lines of the tier text that a classifier receives.</p>"]
    for t, pick in samples.items():
        html.append(f"<h2>{t} ({stats[t]['pages']} pages)</h2><div class=row>")
        for r in pick:
            img = thumb(r)
            import html as _h
            txt = [l.rstrip()[:70] for l in open(os.path.join(ROOT, r["text_path"]), encoding="utf-8").read().splitlines() if l.strip()][:14]
            pre = _h.escape("\n".join(txt))
            html.append(f"<div class=c><img src='data:image/jpeg;base64,{img}'><pre class=m style='background:#f6f6f6;"
                        f"padding:4px;white-space:pre-wrap;max-height:180px;overflow:auto'>{pre}</pre><div class=m>{r['item_id']}<br>gold: "
                        f"{r['gold_form_id'] or '(pending)'} | owner: {r['owner'] or '-'}/{r['owner_source'] or '-'} | "
                        f"{r['jurisdiction'] or '-'} | split: {r['split']}</div></div>")
        html.append("</div>")
    os.makedirs(os.path.join(ROOT, "results", "phase2"), exist_ok=True)
    open(os.path.join(ROOT, "results", "phase2", "samples.html"), "w").write("\n".join(html))
    json.dump({"rows": len(rows), "errors": errors, "tiers": stats,
               "samples": {t: [r["item_id"] for r in p] for t, p in samples.items()}},
              open(os.path.join(ROOT, "results", "phase2", "corpus_stats.json"), "w"), indent=2)
    log_run("phase2_assemble_manifest", started, __file__, ["data/manifest.csv", "results/phase2/corpus_stats.json",
                                                             "results/phase2/samples.html"],
            extra={"rows": len(rows), "errors": len(errors)})
    for t, s in stats.items():
        print(f"{t:15s} pages={s['pages']:5d} docs={s['documents']:5d} splits={s['split_pages']} regex={s['regex_baseline_correct']} regex_any_form={s['regex_returns_a_form_id']}")
    print(f"errors: {len(errors)}", errors[:10])
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()

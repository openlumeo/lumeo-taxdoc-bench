"""Validate the box reader (src/corpus/fields.py) against IRSW2 records in TaxCalcBench output.xml.

A W-2 PDF is matched to an IRSW2 record of the same case when the record's employer name (first 10 characters,
case-insensitive) appears in the reader's employer name. Blank boxes count as 0 on both sides.
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common.runlog import ROOT, log_run, now  # noqa: E402
from src.common.tcb import TY25, iter_files  # noqa: E402
from src.corpus.fields import read_fields  # noqa: E402


def main():
    started = now()
    recs = collections.defaultdict(list)
    for case in os.listdir(TY25):
        x = open(os.path.join(TY25, case, "output.xml")).read()
        for m in re.finditer(r"<IRSW2[ >].*?</IRSW2>", x, re.S):
            b = m.group(0)

            def g(t):
                v = re.search(rf"<{t}>([^<]*)", b)
                return v.group(1) if v else None
            recs[case].append({"emp": g("BusinessNameLine1Txt"), "wages": float(g("WagesAmt") or 0),
                               "fed_wh": float(g("WithholdingAmt") or 0), "state_tax": float(g("StateIncomeTaxAmt") or 0)})
    n_w2, matched, agree, misses = 0, 0, collections.Counter(), []
    for case, f, path in iter_files():
        if not f.startswith("w2_"):
            continue
        n_w2 += 1
        v = read_fields("w2", path)
        r = [r for r in recs.get(case, []) if r["emp"] and r["emp"].lower()[:10] in (v["payer"] or "").lower()]
        if not r:
            continue
        matched += 1
        for k in ("wages", "fed_wh", "state_tax"):
            ok = abs(r[0][k] - (v[k] or 0.0)) < 0.5
            agree[k] += ok
            if not ok:
                misses.append({"case": case, "file": f, "field": k, "xml": r[0][k], "page_reader": v[k]})
    res = {"w2_files": n_w2, "irsw2_records": sum(len(v) for v in recs.values()), "matched": matched,
           "agree": dict(agree), "agree_total": sum(agree.values()), "checked_total": 3 * matched, "misses": misses}
    out = os.path.join(ROOT, "results", "phase2", "fields_validation.json")
    json.dump(res, open(out, "w"), indent=2)
    log_run("phase2_validate_fields", started, __file__, [os.path.relpath(out, ROOT)])
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

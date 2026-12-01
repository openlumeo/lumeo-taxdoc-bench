"""Printed-identifier matching (public): the regex_only baseline and the shared candidate extraction.

Header and footer bands are defined on non-empty text lines: header = first BAND of lines, footer = last BAND (at least
2 lines each). In each band, every registry alias is matched; the longest match at a position wins ("Form 1099-INT"
over "Form 1099"). footer_id = lowest match in the footer band, header_id = highest match in the header band,
candidate = footer_id or header_id. regex_only answers the candidate (or not_in_this_list when there is none).
The cascade's T0 tier adds an acceptance rule on top of this extraction; that rule is not part of the release, so a
public rerun of regex_only reproduces the released labels but not the released confidences (1.0 when T0 accepted,
0.5 otherwise), which ship as data.
"""
import re

BAND = 0.15


def compile_aliases(registry):
    pats = []
    for fid, e in registry["entries"].items():
        for a in e["aliases"]:
            pats.append((re.compile(a, re.I if fid.startswith("in-") else 0), fid))
    return pats


def ids_in_lines(pats, lines, order):
    hits = []
    for i, line in enumerate(lines):
        for rx, fid in pats:
            for m in rx.finditer(line):
                hits.append((i, m.start(), m.end(), fid))
    best = {}
    for i, s, e, fid in hits:
        k = (i, s)
        if k not in best or (e - s) > (best[k][2] - best[k][1]):
            best[k] = (i, s, e, fid)
    hits = sorted(best.values())
    if not hits:
        return None, []
    pick = hits[-1] if order == "bottom" else hits[0]
    return pick[3], sorted({h[3] for h in hits})


def bands(text):
    lines = [l for l in text.splitlines() if l.strip()]
    n = len(lines)
    k = max(2, round(n * BAND))
    return lines[:k], (lines[-k:] if n > k else [])


class RegexCandidates:
    def __init__(self, registry):
        self.pats = compile_aliases(registry)

    def __call__(self, text):
        head, foot = bands(text)
        footer_id, footer_all = ids_in_lines(self.pats, foot, "bottom")
        header_id, header_all = ids_in_lines(self.pats, head, "top")
        return {"candidate": footer_id or header_id, "footer_id": footer_id, "header_id": header_id,
                "footer_ids": footer_all, "header_ids": header_all}

"""Split assignment. Seeded and deterministic; the unit is a group (never a page) so near-duplicates stay together.

TaxCalcBench TY25: unit = case. Per state (ca, il, ny, us, va; 10 cases each) 5 train / 2 dev / 3 test, giving
25 / 10 / 15 cases. Tiers derived from a TaxCalcBench page (id_masked, degraded, substitute) inherit its case split.
"""
import random

SEED = 20261001


def tcb_case_splits(cases):
    out = {}
    by_state = {}
    for c in sorted(cases):
        by_state.setdefault(c.split("-")[1], []).append(c)
    for st, cs in sorted(by_state.items()):
        rng = random.Random(f"{SEED}-{st}")
        cs = cs[:]
        rng.shuffle(cs)
        n = len(cs)
        n_test, n_dev = round(n * 0.3), round(n * 0.2)
        for i, c in enumerate(cs):
            out[c] = "test" if i < n_test else "dev" if i < n_test + n_dev else "train"
    return out


def group_splits(groups, fractions=(0.6, 0.2, 0.2), salt=""):
    """Generic seeded split of group ids into train/dev/test by the given fractions."""
    gs = sorted(set(groups))
    rng = random.Random(f"{SEED}-{salt}")
    rng.shuffle(gs)
    n = len(gs)
    n_test, n_dev = round(n * fractions[2]), round(n * fractions[1])
    return {g: "test" if i < n_test else "dev" if i < n_test + n_dev else "train" for i, g in enumerate(gs)}

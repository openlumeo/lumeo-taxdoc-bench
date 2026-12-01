"""Two cost columns per system (CHECKPOINT 4 #2, results/decisions_public.md).

measured      what the provider billed for the calls as made, cache writes and cache misses included.
steady_state  the same calls priced as if the shared prompt prefix (the registry) were read from cache on every call:
              per call, prefix tokens = P and uncached input = total input - P, where P is the largest prefix seen for
              that (model, prefix) in the run: cache_read + cache_write on Anthropic (both name the cached prefix), the
              largest cache_read on OpenAI and Gemini (they report only hits). Output tokens are unchanged.
              Systems without prompt caching (Jev, kyotofin, Laya, local tiers) have steady_state = measured.
              If a provider never reported a cache hit or write for a prefix, P = 0 and steady_state = measured; the
              summary flags it.
"""
import collections

from src.common.prices import PRICES, cost_usd


def total_input(c):
    return (c.get("input_tokens") or 0) + (c.get("cache_read") or 0) + (c.get("cache_write") or 0)


def prefix_sizes(calls):
    """calls: iterable of dicts with model, prefix (a key naming the cached prefix), and usage fields."""
    p = collections.defaultdict(int)
    for c in calls:
        if PRICES[c["model"]]["cache_read"] is None:
            continue
        seen = (c.get("cache_read") or 0) + (c.get("cache_write") or 0)
        p[(c["model"], c["prefix"])] = max(p[(c["model"], c["prefix"])], seen)
    return dict(p)


def steady_state_cost(c, sizes):
    P = sizes.get((c["model"], c["prefix"]), 0)
    if not P:
        return c["cost_usd"]
    return cost_usd(c["model"], max(0, total_input(c) - P), c.get("output_tokens") or 0, cache_read=P)

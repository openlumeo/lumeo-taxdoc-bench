"""Per-token prices used to turn logged usage into cost_usd. USD per 1M tokens. Each entry names its source and the
date it was read. Re-check at every checkpoint; a price change means a new entry, never an edit of an old one.
"""

PRICES = {
    "jev-1.13.0": {"input": 0.042, "output": 0.0, "cache_read": None, "cache_write": None,
                   "source": "https://docs.typesafe.ai/models.md (read 2026-10-01): $42 per Btok / $0.042 per Mtok; output tokens free"},
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00,
                        "source": "Claude API skill model table (cached 2026-09-25) and prompt-caching reference: cache write 1.25x input (5-minute TTL), cache read $0.20"},
    "claude-fable-5-1": {"input": 10.00, "output": 50.00, "cache_read": 0.25, "cache_write": 12.50,
                         "source": "Claude API skill model table (cached 2026-09-25) and prompt-caching reference: cache write 1.25x input, cache read $0.25"},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.20, "cache_write": 2.50,
                          "source": "Claude API skill model table (cached 2026-09-25) and prompt-caching reference"},
    "claude-haiku-4-5-20251001": {"input": 1.00, "output": 5.00, "cache_read": 0.10, "cache_write": 1.25,
                                  "source": "Claude API skill model table (cached 2026-09-25): $1 / $5; prompt-caching reference: read ~0.1x, write 1.25x (5-minute TTL)"},
    "gpt-6-astra": {"input": 10.00, "output": 50.00, "cache_read": 1.00, "cache_write": None,
                    "source": "https://developers.openai.com/api/docs/pricing (read 2026-10-01), standard context"},
    "gemini-3.1-pro-preview": {"input": 2.00, "output": 12.00, "cache_read": 0.20, "cache_write": None,
                               "source": "https://ai.google.dev/gemini-api/docs/pricing (read 2026-10-01), prompts <= 200k tokens"},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.00, "cache_read": 0.125, "cache_write": None,
                       "source": "https://ai.google.dev/gemini-api/docs/pricing (read 2026-10-01), prompts <= 200k tokens; output includes thinking tokens"},
    "pplx-decider-v1-27b": {"input": 0.04, "output": 0.0, "cache_read": None, "cache_write": None,
                            "source": "https://docs.perplexity.ai/getting-started/pricing (read 2026-10-05): $0.04 per 1M input tokens; output tokens free; no per-request fee"},
    "@cf/cloudflare/clef": {"input": 0.24, "output": 0.0, "cache_read": None, "cache_write": None,
                            "source": "https://developers.cloudflare.com/workers-ai/platform/pricing/ (read 2026-10-05): $0.240 per M input tokens (21818 neurons per M); no output price listed; 10,000 neurons/day free allocation not deducted"},
    "@cf/cloudflare/clef-flash": {"input": 0.09, "output": 0.0, "cache_read": None, "cache_write": None,
                                  "source": "https://developers.cloudflare.com/workers-ai/platform/pricing/ (read 2026-10-05): $0.090 per M input tokens (8182 neurons per M); no output price listed; free allocation not deducted"},
    "laya-local": {"input": 0.0, "output": 0.0, "cache_read": None, "cache_write": None,
                   "source": "runs on local CPU; no API charge"},
}


def cost_usd(model, input_tokens=0, output_tokens=0, cache_read=0, cache_write=0):
    p = PRICES[model]
    c = input_tokens * p["input"] + output_tokens * p["output"]
    if cache_read:
        c += cache_read * (p["cache_read"] if p["cache_read"] is not None else p["input"])
    if cache_write:
        c += cache_write * (p["cache_write"] if p["cache_write"] is not None else p["input"])
    return c / 1e6

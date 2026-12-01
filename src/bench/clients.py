"""API clients for T2 (Jev), T3 (LLM fallback) and the frontier-LLM baselines.

Every call returns a normalized dict: answer fields, usage, cost_usd (src/common/prices.py), latency_ms and the model id
the provider reports (resolved_model). Keys come only from environment variables; nothing is written to disk.
Server-side refusal fallbacks are not enabled: a fallback would change the model mid-benchmark, so a refusal is
recorded as a failed answer instead.
"""
import json
import os
import time

import requests

from src.common.prices import cost_usd

JEV_MODEL = "jev-1.13.0"
OWNERS = ["taxpayer", "spouse", "joint", "unknown"]


class MissingKey(RuntimeError):
    pass


def _key(name):
    v = os.environ.get(name)
    if not v:
        raise MissingKey(f"{name} is not set")
    return v


class Jev:
    def __init__(self, model=JEV_MODEL, base_url="https://api.typesafe.ai", timeout=90, retries=4):
        self.model, self.url, self.timeout, self.retries = model, f"{base_url}/v1/systemone", timeout, retries

    def ask(self, state, questions):
        key = _key("TYPESAFE_API_KEY")
        body = {"model": self.model, "state": state, "questions": questions}
        t0 = time.time()
        last = None
        for attempt in range(self.retries):
            try:
                r = requests.post(self.url, json=body, timeout=self.timeout,
                                  headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            except requests.exceptions.RequestException as e:  # DNS, connection reset, timeout: retry with backoff
                last = f"{type(e).__name__}"
                time.sleep(1.5 * 2 ** attempt)
                continue
            if r.status_code in (429, 529) or r.status_code >= 500:
                last = f"HTTP {r.status_code}"
                time.sleep(1.5 * 2 ** attempt)
                continue
            if r.status_code != 200:
                raise RuntimeError(f"Jev HTTP {r.status_code}: {r.text[:300]}")
            j = r.json()
            u = j.get("usage", {})
            return {"answers": j["answers"], "resolved_model": j.get("model"), "input_tokens": u.get("input_tokens", 0),
                    "output_tokens": u.get("output_tokens", 0),
                    "cost_usd": cost_usd(self.model, u.get("input_tokens", 0), u.get("output_tokens", 0)),
                    "latency_ms": round((time.time() - t0) * 1000), "request_bytes": len(json.dumps(body))}
        raise RuntimeError(f"Jev failed after retries: {last}")


class DecisionModel:
    """Jev-compatible decision models from other providers (same `state` / `questions` request shape as Jev, same answer
    shape back), over plain HTTP (httpx). Shapes copied from the providers' docs (read 2026-10-05):
      Perplexity Decisions API  POST https://api.perplexity.ai/v1/decisions, body {model, state, questions};
        https://docs.perplexity.ai/docs/decisions/quickstart, https://docs.perplexity.ai/api-reference/decisions-post
      Cloudflare Workers AI     POST https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/cloudflare/<m>,
        body {model: "clef" | "clef-flash", state, questions}; https://developers.cloudflare.com/workers-ai/models/clef/
        The REST API may wrap the model output in {"result": ..., "success": ...}; the wrapper is removed here.
    Response: {model, answers, usage: {input_tokens, output_tokens}}; cost from input tokens (output is free on all three).
    429 and 5xx are retried here, honouring Retry-After; after the retries, and for any other non-200, the raised error
    names the HTTP status, so scripts/test_run.py's policy classifies it (401/402/403 account stop, 429/5xx transient).
    """
    SPECS = {
        "pplx-decider-v1-27b": {"env": ("PERPLEXITY_API_KEY",), "body_model": "pplx-decider-v1-27b",
                                "url": "https://api.perplexity.ai/v1/decisions"},
        "@cf/cloudflare/clef": {"env": ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"), "body_model": "clef",
                                "url": "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/cloudflare/clef"},
        "@cf/cloudflare/clef-flash": {"env": ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"), "body_model": "clef-flash",
                                      "url": "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/cloudflare/clef-flash"},
    }

    def __init__(self, model, timeout=120, retries=4):
        if model not in self.SPECS:
            raise ValueError(model)
        self.model, self.spec, self.timeout, self.retries = model, self.SPECS[model], timeout, retries

    def ask(self, state, questions):
        import httpx
        vals = [_key(e) for e in self.spec["env"]]
        url = self.spec["url"].format(account=vals[1]) if len(vals) > 1 else self.spec["url"]
        body = {"model": self.spec["body_model"], "state": state, "questions": questions}
        t0 = time.time()
        last = None
        for attempt in range(self.retries):
            try:
                r = httpx.post(url, json=body, timeout=self.timeout,
                               headers={"Authorization": f"Bearer {vals[0]}", "Content-Type": "application/json"})
            except httpx.HTTPError as e:  # DNS, connect, read timeout: retry with backoff
                last = type(e).__name__
                time.sleep(1.5 * 2 ** attempt)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                last = f"HTTP {r.status_code}"
                ra = r.headers.get("retry-after")
                time.sleep(float(ra) if ra and ra.replace(".", "", 1).isdigit() else 1.5 * 2 ** attempt)
                continue
            if r.status_code != 200:
                raise RuntimeError(f"{self.model} HTTP {r.status_code}: {r.text[:300]}")
            j = r.json()
            if "answers" not in j and isinstance(j.get("result"), dict):
                if j.get("success") is False:
                    raise RuntimeError(f"{self.model} HTTP 200 success=false: {str(j.get('errors'))[:300]}")
                j = j["result"]
            u = j.get("usage", {})
            return {"answers": j["answers"], "resolved_model": j.get("model"), "input_tokens": u.get("input_tokens", 0),
                    "output_tokens": u.get("output_tokens", 0),
                    "cost_usd": cost_usd(self.model, u.get("input_tokens", 0), u.get("output_tokens", 0)),
                    "latency_ms": round((time.time() - t0) * 1000), "request_bytes": len(json.dumps(body)),
                    "http_status": r.status_code}
        raise RuntimeError(f"{self.model} failed after retries: {last}")


def label_schema(ids):
    return {"type": "object", "additionalProperties": False,
            "required": ["form_id", "owner", "jurisdiction", "confidence"],
            "properties": {"form_id": {"type": "string", "enum": ids},
                           "owner": {"type": "string", "enum": OWNERS},
                           "jurisdiction": {"type": "string", "enum": ["US-federal", "US-state", "IN", "none"]},
                           "confidence": {"type": "integer"}}}  # 0-100 stated in the prompt; Anthropic schemas reject min/max


def _gemini_thinking(types, model, effort):
    """Gemini 3 models take a thinking level; Gemini 2.5 Pro takes a token budget (128 to 32768, cannot be disabled).
    "low" on 2.5 Pro is mapped to its minimum budget, 128 tokens."""
    if model.startswith("gemini-2.5"):
        return types.ThinkingConfig(thinking_budget={"low": 128, "medium": 4096, "high": 16384}[effort])
    return types.ThinkingConfig(thinking_level=effort)


def classify_llm(provider, model, system, user, ids, effort="low", max_tokens=4000):
    schema = label_schema(ids)
    t0 = time.time()
    if provider == "anthropic":
        import anthropic
        _key("ANTHROPIC_API_KEY")
        client = anthropic.Anthropic()
        oc = {"format": {"type": "json_schema", "schema": schema}}
        if "haiku" not in model:  # Haiku 4.5 rejects `effort`; it runs without thinking (the low-effort equivalent)
            oc["effort"] = effort
        resp = client.messages.create(
            model=model, max_tokens=max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}], output_config=oc)
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"refusal: {getattr(resp, 'stop_details', None)}")
        text = next(b.text for b in resp.content if b.type == "text")
        u = resp.usage
        usage = {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                 "cache_read": u.cache_read_input_tokens or 0, "cache_write": u.cache_creation_input_tokens or 0}
        resolved, fingerprint, request_id = resp.model, None, resp.id
    elif provider == "openai":
        from openai import OpenAI
        _key("OPENAI_API_KEY")
        client = OpenAI()
        raw = client.responses.with_raw_response.create(
            model=model, instructions=system, input=user, reasoning={"effort": effort}, max_output_tokens=max_tokens,
            prompt_cache_key="lumeo-registry-v1",
            text={"format": {"type": "json_schema", "name": "page_label", "schema": schema, "strict": True}})
        resp = raw.parse()
        text = resp.output_text
        u = resp.usage
        cached = getattr(getattr(u, "input_tokens_details", None), "cached_tokens", 0) or 0
        usage = {"input_tokens": u.input_tokens - cached, "output_tokens": u.output_tokens, "cache_read": cached, "cache_write": 0}
        # No dated snapshot exists for gpt-6-astra and neither the Responses nor the Chat Completions API returns a
        # fingerprint for it (checked 2026-10-01); the field is logged as returned.
        resolved = resp.model
        fingerprint = getattr(resp, "system_fingerprint", None) or (resp.model_extra or {}).get("system_fingerprint")
        request_id = raw.headers.get("x-request-id")
    elif provider == "gemini":
        from google import genai
        from google.genai import types
        # 180 s request timeout: without one, a call open when the machine slept hung for hours (2026-10-02); a
        # timeout is retried by scripts/test_run.py like other transient errors.
        client = genai.Client(api_key=_key("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=180_000))
        resp = client.models.generate_content(
            model=model, contents=user,
            config=types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                               response_json_schema=schema, max_output_tokens=max_tokens,
                                               thinking_config=_gemini_thinking(types, model, effort)))
        text = resp.text
        m = resp.usage_metadata
        cached = m.cached_content_token_count or 0
        usage = {"input_tokens": (m.prompt_token_count or 0) - cached,
                 "output_tokens": (m.candidates_token_count or 0) + (m.thoughts_token_count or 0),
                 "cache_read": cached, "cache_write": 0}
        resolved, fingerprint, request_id = resp.model_version, None, getattr(resp, "response_id", None)
    else:
        raise ValueError(provider)
    ans = json.loads(text)
    ans["confidence"] = max(0, min(100, int(ans.get("confidence", 0))))
    return {**ans, **usage, "resolved_model": resolved, "fingerprint": fingerprint, "request_id": request_id,
            "latency_ms": round((time.time() - t0) * 1000),
            "cost_usd": cost_usd(model, usage["input_tokens"], usage["output_tokens"], usage["cache_read"], usage["cache_write"])}

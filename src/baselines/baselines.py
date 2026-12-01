"""Baselines (src/baselines). Each returns the same page-level fields as the cascade where applicable.

regex_only      T0's evidence at full coverage: the accepted label, else its unaccepted candidate, else not_in_this_list.
kyotofin        vendor classifier via src/baselines/kyotofin_runner.mts (published and rejection-enabled variants).
jev_all         Jev on kyotofin's 231 first-list form ids + not_in_this_list, with our cleaned criteria text.
llm_direct      one frontier LLM per page with the cascade's T3 prompt (registry as cached prefix, constrained output).
laya_shortlist  Laya (local, Apache-2.0) on the BM25 top-k shortlist, through its Jev-compatible HTTP server. Laya cannot
                take the full option list (its options share a 192 to 256 token budget; its server caps choices at 100).
"""
import json
import os
import subprocess
import tempfile

from src.bench.clients import Jev, classify_llm
from src.bench.registry import NOT_IN_LIST
from src.bench.requests import jev_questions, jev_state, llm_system, llm_user
from src.common.prices import cost_usd
from src.common.runlog import ROOT

TSX = os.path.join(ROOT, "tools", "node", "node_modules", ".bin", "tsx")


def regex_only(text, matcher):
    """matcher: src.bench.regex_baseline.RegexCandidates (public) or the cascade's T0 (adds an accepted `label`)."""
    o = matcher(text)
    if o.get("label"):
        return {"form_id": o["label"], "confidence": 1.0}
    if o["candidate"]:
        return {"form_id": o["candidate"], "confidence": 0.5}
    return {"form_id": NOT_IN_LIST, "confidence": 0.0}


def kyotofin(items, model="jev-1.13.0"):
    """items: list of (id, text). Returns {id: result}. Raises if TYPESAFE_API_KEY is unset (vendor backend check)."""
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for i, t in items:
            f.write(json.dumps({"id": i, "text": t}) + "\n")
    p = subprocess.run([TSX, "src/baselines/kyotofin_runner.mts", f.name, model], cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "kyotofin runner failed")
    out = {}
    for line in p.stdout.splitlines():
        r = json.loads(line)
        if "input_tokens" in r:
            r["cost_usd"] = cost_usd(model, r["input_tokens"], 0)
        out[r["id"]] = r
    return out


def kyotofin_first_list():
    crit = json.load(open(os.path.join(ROOT, "vendor", "tax-doc-classifier", "data", "criteria.json")))
    rare = {"form-5471", "form-8865", "form-8933", "form-1118", "form-5713"}
    return sorted(i for i, e in crit.items() if e.get("parent") not in rare)


def jev_all(text, registry, ids, jev=None):
    jev = jev or Jev()
    ids = [i for i in ids if i in registry["entries"]]
    r = jev.ask(jev_state(text), jev_questions(registry, ids))
    a = r["answers"]["form"]
    best = max(a["probabilities"].items(), key=lambda kv: kv[1])
    return {"form_id": best[0], "confidence": a.get("confidence"), "options": len(ids) + 1, **{k: r[k] for k in (
        "resolved_model", "input_tokens", "cost_usd", "latency_ms")}}


def llm_direct(text, household, registry, provider, model, effort="low"):
    ids = sorted(registry["entries"]) + [NOT_IN_LIST]
    r = classify_llm(provider, model, llm_system(registry), llm_user(text, household), ids, effort=effort)
    r["confidence"] = r["confidence"] / 100
    return r


def laya_shortlist(text, registry, shortlist_ids, base_url="http://127.0.0.1:8088", model="multilingual"):
    """Laya through its HTTP server (`laya-serve`), same request shape as Jev."""
    import requests
    import time
    body = {"model": model, "state": jev_state(text), "questions": jev_questions(registry, shortlist_ids), "max_len": 2048}
    t = time.time()
    r = requests.post(f"{base_url}/v1/systemone", json=body, timeout=600)
    r.raise_for_status()
    a = r.json()["answers"]["form"]
    best = max(a["probabilities"].items(), key=lambda kv: kv[1])
    return {"form_id": best[0], "confidence": a.get("answer_confidence", best[1]), "laya_confidence": a.get("confidence"),
            "latency_ms": round((time.time() - t) * 1000), "cost_usd": 0.0, "options": len(shortlist_ids) + 1}

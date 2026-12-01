"""Benchmark runner (public): every baseline on the test, dev or confirmation pages, with the error policy, budget
guard, resumable per-page outputs and cache-fair warm-up calls used for all published runs.

  step 2   jev_all_232 (Jev over kyotofin's first list: 231 options); kyotofin (published and rejection-enabled)
  step 3   llm_claude-opus-5-5, llm_claude-fable-5-1 (effort low)
  step 4   llm_gpt-6-astra (low), llm_gemini-3.1-pro-preview (thinking level low)
  step 5   regex_only (printed-identifier matching, src/bench/regex_baseline.py), laya_bm25_k10 (Laya on the released
           per-page shortlists, results/phase4/laya_shortlists.jsonl; Laya server on 127.0.0.1:8088)
  step 6   pplx_decider_all_231, clef_all_231, clef_flash_all_231
  step 8   the frozen confirmation set (--split confirmation)
The cascade systems (P1, P2, V1, V2), T0 alone and T1 alone are not part of this release; their per-page outputs ship
as data in results/phase4/test_pages and results/phase5/confirmation_pages.
Registry per page: ty2024 on revision_split, main elsewhere. Guards: stop a step before a call that could take it past
its cap (default $25), or on a change of the provider's reported model id. Outputs: results/phase4/test_pages/
<system>.jsonl (last line per item wins), a cost_ledger.csv row and a run_log entry.
Usage: python scripts/bench_runner.py --step 2|3|4|5|6|8 [--split test|dev|confirmation] [--only system,...]
"""
import argparse
import collections
import concurrent.futures as cf
import csv
import datetime as dt
import itertools
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.baselines import baselines as B  # noqa: E402
from src.bench.clients import JEV_MODEL, DecisionModel, Jev, MissingKey  # noqa: E402,F401
from src.bench.registry import NOT_IN_LIST, load  # noqa: E402,F401
from src.bench.regex_baseline import RegexCandidates  # noqa: E402
from src.common.runlog import ROOT, log_run, now  # noqa: E402

STEP_CAP, CUM_CAP, WORKERS = 25.0, 100.0, 6
OUT = os.path.join(ROOT, "results", "phase4", "test_pages")
LLMS = {"llm_claude-opus-5-5": ("anthropic", "claude-opus-5-5"), "llm_claude-fable-5-1": ("anthropic", "claude-fable-5-1"),
        "llm_gpt-6-astra": ("openai", "gpt-6-astra"), "llm_gemini-2.5-pro": ("gemini", "gemini-2.5-pro"),
        "llm_gemini-3.1-pro-preview": ("gemini", "gemini-3.1-pro-preview")}
STEPS = {"2": ["jev_all_232", "kyotofin"], "3": ["llm_claude-opus-5-5", "llm_claude-fable-5-1"],
         "4": ["llm_gpt-6-astra", "llm_gemini-3.1-pro-preview"],
         "5": ["regex_only", "laya_bm25_k10"],
         "6": ["pplx_decider_all_231", "clef_all_231", "clef_flash_all_231"],
         # step 8: the frozen confirmation set (--split confirmation)
         "8": ["jev_all_232", "pplx_decider_all_231", "llm_claude-opus-5-5", "llm_gpt-6-astra"]}
STEP_CAPS = {"8": 12.36}
# Step 6 (CHECKPOINT 5): decision models in the Jev-232 request shape (231 options), dev and test (--split).
DECIDERS = {"pplx_decider_all_231": ("pplx-decider-v1-27b", 6), "clef_all_231": ("@cf/cloudflare/clef", 4),
            "clef_flash_all_231": ("@cf/cloudflare/clef-flash", 4)}


class Stop(RuntimeError):
    pass


# Account-level failures stop the step (no page row is written, so a resume re-runs the page). Transient failures are
# retried with backoff; if a page still fails after the retries, the step stops the same way. Only other failures
# (refusal, malformed output) are recorded as a failed answer and scored wrong. Added after the first test run, where
# billing and quota errors were recorded as page failures (results/phase4_results.md).
# Gemini's per-minute 429 RESOURCE_EXHAUSTED message also says "check your plan and billing details", so "billing" is
# not an account marker; a Gemini quota that stays exhausted through the retries stops the step as a transient failure.
ACCOUNT = ("credit balance is too low", "prepayment credits are depleted", "402", "insufficient_quota", "no longer available", "PERMISSION_DENIED",
           "authentication_error", "invalid x-api-key", "401", "403", "404 NOT_FOUND")
# Network failures (DNS, connect, timeouts) are transient too: on 2026-10-03 a just-woken machine had no DNS and 163
# pages were recorded as failed answers in 3 seconds.
TRANSIENT = ("ConnectError", "ConnectTimeout", "ReadTimeout", "WriteTimeout", "RemoteProtocolError", "nodename nor servname", "Temporary failure in name resolution", "Network is unreachable",
             "RateLimitError", "RESOURCE_EXHAUSTED", "429", "503", "529", "overloaded", "UNAVAILABLE", "Timeout",
             "APIConnectionError", "InternalServerError", "ServerError")
BACKOFF = (5, 15, 30, 60, 90)
WORKERS_BY_PROVIDER = {"anthropic": 6, "openai": 3, "gemini": 1}  # OpenAI 500k TPM at ~8k tokens per call


def with_policy(fn, guard, system, paid=True):
    """Call fn() under the error policy above. Returns (result, latency_ms); a recordable failure returns
    ({"error": ...}, latency); account errors and exhausted retries set guard.stop and raise Stop."""
    for attempt in range(len(BACKOFF) + 1):
        if paid:
            guard.before()
        t = time.time()
        try:
            return fn(), round((time.time() - t) * 1000, 2)
        except (Stop, MissingKey):
            raise
        except Exception as e:  # noqa: BLE001
            msg = f"{type(e).__name__}: {str(e)[:300]}"
            if any(a in msg for a in ACCOUNT):
                with guard.lock:
                    guard.stop = guard.stop or f"account error on {system}: {msg[:200]}"
                raise Stop(guard.stop)
            if any(a in msg for a in TRANSIENT):
                if attempt < len(BACKOFF):
                    time.sleep(BACKOFF[attempt])
                    continue
                with guard.lock:
                    guard.stop = guard.stop or f"{system}: still failing after {len(BACKOFF)} retries: {msg[:200]}"
                raise Stop(guard.stop)
            return {"error": msg}, round((time.time() - t) * 1000, 2)


def ledger_total():
    return sum(float(r["cost_usd"] or 0) for r in csv.DictReader(open(os.path.join(ROOT, "results", "cost_ledger.csv"))))


class Guard:
    """Step cap counts every earlier ledger row of the same step (resumed runs share one $25 cap)."""

    def __init__(self, step=None):
        rows = list(csv.DictReader(open(os.path.join(ROOT, "results", "cost_ledger.csv"))))
        prior = sum(float(r["cost_usd"] or 0) for r in rows if step and r["step"].startswith(f"step{step}_"))
        self.base, self.spent, self.max_call, self.calls = ledger_total() - prior, prior, 0.05, 0
        self.prior = prior
        self.cap = STEP_CAPS.get(step, STEP_CAP)  # step 8: the user's $12.36 cap for the confirmation run
        self.models, self.stop, self.lock = {}, None, threading.Lock()

    def seed_models(self, system, rows):
        """Model id (and fingerprint) of the first stored answer, so a resume stops on a change across runs too."""
        for o in rows:
            if "error" not in o and (o.get("resolved_model"), o.get("fingerprint")) != (None, None):
                self.models.setdefault(system, (o.get("resolved_model"), o.get("fingerprint")))
                return

    def before(self):
        with self.lock:
            if self.stop:
                raise Stop(self.stop)
            reserve = WORKERS * self.max_call
            if self.spent + reserve > self.cap or self.base + self.spent + reserve > CUM_CAP:
                self.stop = (f"budget guard: step ${self.spent:.2f} (+${reserve:.2f} reserve, cap ${self.cap}), "
                             f"ledger ${self.base + self.spent:.2f}")
                raise Stop(self.stop)

    def after(self, system, out):
        with self.lock:
            c = out.get("cost_usd") or 0.0
            self.spent += c
            self.calls += 1
            self.max_call = max(self.max_call, c)
            key = (out.get("resolved_model"), out.get("fingerprint"))
            if key != (None, None):
                first = self.models.setdefault(system, key)
                if key != first:
                    self.stop = f"model id changed for {system}: {first} -> {key}"


class Ctx:
    def __init__(self, split="test", limit=0):
        if split == "confirmation":  # frozen held-out set (data/confirmation/manifest.csv, freeze commit in decisions_public.md)
            rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "confirmation", "manifest.csv"))))
        else:
            rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "manifest.csv"))) if r["split"] == split]
        if limit:  # dry runs only: first `limit` files of each tier
            keep = {k for t in sorted({r["tier"] for r in rows})
                    for k in sorted({(r["tier"], r["file"]) for r in rows if r["tier"] == t})[:limit]}
            rows = [r for r in rows if (r["tier"], r["file"]) in keep]
        self.rows = sorted(rows, key=lambda r: (self.prefix(r), r["tier"], r["file"], int(r["page"])))
        self.text = {r["item_id"]: open(os.path.join(ROOT, r["text_path"]), encoding="utf-8").read() for r in self.rows}
        self.households = json.load(open(os.path.join(ROOT, "data", "households.json")))
        self.reg = {"main": load("main"), "ty2024": load("ty2024")}
        self._rx = {}

    @staticmethod
    def prefix(r):
        return "ty2024" if r["tier"] == "revision_split" else "main"

    def hh(self, r):
        return self.households.get(r["group_id"])

    def rx(self, p):
        if p not in self._rx:
            self._rx[p] = RegexCandidates(self.reg[p])
        return self._rx[p]


def base(r, ctx, system):
    return {"system": system, "item_id": r["item_id"], "tier": r["tier"], "group_id": r["group_id"], "file": r["file"],
            "page": int(r["page"]), "gold": r["gold_form_id"], "prefix": ctx.prefix(r), "ts": now()}


def stored(system):
    p = os.path.join(OUT, f"{system}.jsonl")
    rows = []
    if os.path.exists(p):
        rows = [json.loads(l) for l in open(p)]
    return rows


def done_ids(system):
    last = {o["item_id"]: o for o in stored(system)}
    return {i for i, o in last.items() if "error" not in o}


class Sink:
    def __init__(self, system):
        os.makedirs(OUT, exist_ok=True)
        self.fh, self.lock = open(os.path.join(OUT, f"{system}.jsonl"), "a"), threading.Lock()

    def write(self, o):
        with self.lock:
            self.fh.write(json.dumps(o, default=str) + "\n")
            self.fh.flush()


def run_pages(system, fn, ctx, guard, paid, warm, stats, workers=WORKERS):
    """fn(row) -> result dict. Warm-up: first page of each prefix group alone, then `workers` in parallel."""
    done = done_ids(system)
    guard.seed_models(system, stored(system))
    todo = [r for r in ctx.rows if r["item_id"] not in done]
    sink, n = Sink(system), [0]

    def one(r, warmup=False):
        o, lat = with_policy(lambda: fn(r), guard, system, paid)
        o.setdefault("latency_ms", lat)
        if warmup:
            o["warmup_call"] = True  # first call of a model/prefix group: kept, but left out of reported latency
        if paid:
            guard.after(system, o)
        sink.write({**base(r, ctx, system), **o})
        n[0] += 1

    for p, grp in itertools.groupby(todo, key=ctx.prefix):
        grp = list(grp)
        if warm and grp:
            try:
                one(grp[0], warmup=True)
            except Stop:
                break
            grp = grp[1:]
        with cf.ThreadPoolExecutor(max_workers=workers if paid else 1) as ex:
            futs = [ex.submit(one, r) for r in grp]
            for f in cf.as_completed(futs):
                try:
                    f.result()
                except Stop:
                    for g in futs:
                        g.cancel()
                    break
        if guard.stop:
            break
    stats[system] = {"pages_this_run": n[0], "already_done": len(done)}


def llm_fn(ctx, provider, model):
    def fn(r):
        p = ctx.prefix(r)
        o = B.llm_direct(ctx.text[r["item_id"]], ctx.hh(r), ctx.reg[p], provider, model)
        return {**o, "model": model}
    return fn


def run_kyotofin(ctx, guard, stats):
    if not os.environ.get("TYPESAFE_API_KEY"):
        raise MissingKey("TYPESAFE_API_KEY is not set")
    done = done_ids("kyotofin")
    todo = [r for r in ctx.rows if r["item_id"] not in done]
    sink, n = Sink("kyotofin"), 0
    chunks = [todo[i:i + 20] for i in range(0, len(todo), 20)]

    def chunk(rows):
        guard.before()
        return rows, B.kyotofin([(r["item_id"], ctx.text[r["item_id"]]) for r in rows], JEV_MODEL)

    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for f in cf.as_completed([ex.submit(chunk, c) for c in chunks]):
            try:
                rows, res = f.result()
            except Stop:
                break
            for r in rows:
                o = res.get(r["item_id"], {"error": "no output"})
                o = {**o, "cost_usd": o.get("cost_usd", 0.0), "resolved_model": None, "model": JEV_MODEL,
                     "form_id_published": o.get("published"), "form_id_rejection": o.get("rejection")}
                guard.after("kyotofin", o)
                sink.write({**base(r, ctx, "kyotofin"), **o})
                n += 1
    stats["kyotofin"] = {"pages_this_run": n, "already_done": len(done)}

def run_free(ctx, guard, stats, only):
    """regex_only (public matcher: same labels as the released predictions; the released confidences come from the
    cascade's T0 acceptance rule) and Laya on the released BM25 top-10 shortlists."""
    if not only or "regex_only" in only:
        run_pages("regex_only", lambda r: {**B.regex_only(ctx.text[r["item_id"]], ctx.rx(ctx.prefix(r))), "cost_usd": 0.0},
                  ctx, guard, False, False, stats)
    if not only or "laya_bm25_k10" in only:
        import requests
        path = os.path.join(ROOT, "results", "phase4", "laya_shortlists.jsonl")
        short = {json.loads(l)["item_id"]: json.loads(l)["shortlist"] for l in open(path)}
        try:
            requests.get("http://127.0.0.1:8088/health", timeout=3).raise_for_status()
        except Exception as e:  # noqa: BLE001
            stats["laya_bm25_k10"] = {"pending": f"laya server not reachable ({type(e).__name__})"}
            return
        run_pages("laya_bm25_k10", lambda r: {**B.laya_shortlist(ctx.text[r["item_id"]], ctx.reg[ctx.prefix(r)],
                                                                 short[r["item_id"]]), "model": "laya-local"},
                  ctx, guard, False, False, stats)


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", required=True, choices=sorted(STEPS))
    ap.add_argument("--only", default="")
    ap.add_argument("--split", default="test", choices=["test", "dev", "confirmation"])
    a = ap.parse_args()
    only = set(filter(None, a.only.split(",")))
    split = a.split
    if split == "dev":
        OUT = os.path.join(ROOT, "results", "phase4", "dev_pages")
    elif split == "confirmation":
        OUT = os.path.join(ROOT, "results", "phase5", "confirmation_pages")
    started, ctx, guard, stats = now(), Ctx(split), Guard(a.step), {}
    print(f"step {a.step}: {len(ctx.rows)} {split} pages; ledger ${guard.base:.4f}", flush=True)
    try:
        for system in STEPS[a.step]:
            if (only and system not in only) or guard.stop:
                continue
            print(f"-- {system}", flush=True)
            if system == "jev_all_232":
                first, jev = B.kyotofin_first_list(), Jev()
                run_pages(system, lambda r: {**B.jev_all(ctx.text[r["item_id"]], ctx.reg[ctx.prefix(r)], first, jev),
                                             "model": JEV_MODEL}, ctx, guard, True, False, stats)
            elif system == "kyotofin":
                run_kyotofin(ctx, guard, stats)
            elif system in DECIDERS:
                first, (model, workers) = B.kyotofin_first_list(), DECIDERS[system]
                client = DecisionModel(model)
                run_pages(system, lambda r, c=client, m=model: {**B.jev_all(ctx.text[r["item_id"]], ctx.reg[ctx.prefix(r)],
                                                                             first, c), "model": m},
                          ctx, guard, True, True, stats, workers=workers)
            elif system in LLMS:
                run_pages(system, llm_fn(ctx, *LLMS[system]), ctx, guard, True, True, stats,
                          workers=WORKERS_BY_PROVIDER[LLMS[system][0]])
            elif system in ("regex_only", "laya_bm25_k10") and "free" not in stats:
                stats["free"] = "run"
                run_free(ctx, guard, stats, only or {"regex_only", "laya_bm25_k10"} & set(STEPS[a.step]))
    except MissingKey as e:
        guard.stop = f"missing key: {e}"
    if guard.spent - guard.prior > 0:
        providers = sorted({m for (m, _f) in guard.models.values() if m})
        with open(os.path.join(ROOT, "results", "cost_ledger.csv"), "a", newline="") as f:
            csv.writer(f, lineterminator="\n").writerow([
                dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 4, f"step{a.step}_{split}", "multiple",
                ";".join(providers), guard.calls, "", "", f"{guard.spent - guard.prior:.4f}", f"{guard.base + guard.spent:.4f}",
                f"{split} split; step total ${guard.spent:.4f}; stop={guard.stop}"])
    log_run(f"step{a.step}_{split}", started, __file__, [os.path.relpath(OUT, ROOT)],
            model_ids=sorted({str(v) for v in guard.models.values()}), api_calls=guard.calls,
            cost_usd=round(guard.spent - guard.prior, 6), extra={"stats": stats, "stop": guard.stop})
    print(json.dumps({"step": a.step, "spent": round(guard.spent, 4), "stop": guard.stop, "stats": stats}, indent=1))
    if guard.stop:
        sys.exit(2)


if __name__ == "__main__":
    main()

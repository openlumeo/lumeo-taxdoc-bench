"""Public registry access for the benchmark: the released form registry (data/registry/*.json), the option text the
decision-model and LLM baselines read, and the not_in_this_list option id. How the registry is built is not part of
the benchmark release."""
import json
import os

from src.common.runlog import ROOT

NOT_IN_LIST = "not_in_this_list"


def criteria_text(e):
    """Text used for BM25 retrieval and as Jev / LLM option descriptions."""
    return " | ".join(filter(None, [e["label"], e["title"], "; ".join(e.get("boxes", []))]))


def load(variant="main"):
    return json.load(open(os.path.join(ROOT, "data", "registry", f"registry_{variant}.json")))

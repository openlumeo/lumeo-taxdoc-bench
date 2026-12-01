"""Request builders shared by every decision-model and LLM system (Jev, pplx-decider, Clef, the LLM baselines and the
cascade's T2/T3 calls): the page state, the form question with its options, and the LLM prompt."""
import re

from src.bench.registry import NOT_IN_LIST


FORM_INSTRUCTIONS = ("Which form is this page from? Read the form number and title in the header and footer if present, "
                     "and otherwise the box labels and layout. An instructions page belongs to the form it instructs. If "
                     "the page is from none of the listed forms (for example a state return, an invoice, a letter or a "
                     "notice), choose not_in_this_list.")


def jev_questions(registry, ids):
    crit = {}
    for i in ids:
        e = registry["entries"][i]
        c = {"what": f"{e['label']}: {e['title']}"}
        if e.get("boxes"):
            c["examples"] = e["boxes"][:6]
        crit[i] = c
    crit[NOT_IN_LIST] = {"what": "The page belongs to none of the forms above"}
    return {"form": {"type": "choice", "instructions": FORM_INSTRUCTIONS, "criteria": crit}}


def jev_state(text):
    lines = [re.sub(r"\s{3,}", "  ", l).rstrip() for l in text.splitlines() if l.strip()]
    return {"page_text": "\n".join(lines[:60] + (lines[-15:] if len(lines) > 75 else lines[60:]))[:12000]}


def llm_system(registry):
    rows = "\n".join(f"{i} | {e['label']} | {e['title']}" for i, e in sorted(registry["entries"].items()))
    return ("You classify a single page from a taxpayer's document packet.\n"
            "form_id: the registry id of the form the page belongs to. An instructions page belongs to the form it "
            "instructs. If the page is from none of the registry forms (state returns, invoices, letters, notices, "
            "statements that are not one of these forms), answer not_in_this_list.\n"
            "owner: whose document it is relative to the household in the message: taxpayer, spouse, joint (both), "
            "or unknown when the page does not show it or no household is given.\n"
            "jurisdiction: US-federal, US-state, IN (India) or none.\n"
            "confidence: 0 to 100, your probability that form_id is correct.\n\n"
            "Registry (id | label | title):\n" + rows + f"\n{NOT_IN_LIST} | none of the above | page is not one of these forms")


def llm_user(text, household):
    if household:
        tp = " ".join(household.get("taxpayer") or [])
        sp = " ".join(household.get("spouse") or [])
        h = f"Household: taxpayer {tp}" + (f"; spouse {sp}" if sp else "; no spouse")
    else:
        h = "Household: not provided"
    return f"{h}\n\nPage text:\n{text[:20000]}"

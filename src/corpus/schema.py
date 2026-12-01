"""Manifest schema for the Lumeo tax-document benchmark (data/manifest.csv). One row per page."""

COLUMNS = [
    "item_id",        # unique: <tier>/<group>/<file stem>/p<page>
    "tier",           # clean | id_masked | degraded | substitute | cross_border | open_set | revision_split | vita_samples
    "split",          # train | dev | test
    "group_id",       # split unit (TaxCalcBench case, FATURA template, generator variant, ...)
    "file", "page", "page_count",
    "gold_form_id",   # kyotofin-style id, Lumeo id for non-IRS forms (in-form-16, ...), or not_in_this_list;
                      # ';'-joined when a page carries several forms; empty when gold is pending (vita_samples)
    "owner",          # taxpayer | spouse | joint | unknown
    "owner_source",   # page | intake | none. none = the page concerns no person (invoice, blank or state form,
                      # engagement letter); unknown owner with source page = person document, owner unresolved.
                      # Owner accuracy excludes owner=unknown and owner_source=none (CHECKPOINT 2 decision 4).
    "owner_page", "owner_intake",  # the two signals, kept for audit
    "jurisdiction",   # issuing jurisdiction: US-federal | US-<state> | IN | none
    "source",         # taxcalcbench | irs.gov | <state agency> | fatura | lumeo-generator | irs-f6744
    "source_path",    # path or URL of the original document
    "derived_from",   # item_id of the clean page a derived item comes from
    "license",        # MIT (TaxCalcBench) | public-domain (US Gov) | CC-BY-4.0 (FATURA) | state terms | Lumeo (generated)
    "synthetic",      # real | synthetic (TaxCalcBench test documents are synthetic by construction)
    "data_origin",    # synthetic | public_blank_form | real (reserved: consented, redacted real documents); data card
    "generator", "generator_commit", "variant",
    "layout_seen",    # true | false for generated tiers with a held-out layout (cross_border, open_set letters);
                      # empty elsewhere (CHECKPOINT 2 decision 7)
    "revision_group", # revision_split only: changed | unchanged (CHECKPOINT 2 decision 3)
    "text_path",      # classifier text input
    "image_path",     # rendered or degraded image, when one exists
    "notes",
]
TIERS = ["clean", "id_masked", "degraded", "substitute", "cross_border", "open_set", "revision_split", "vita_samples"]
OWNERS = {"taxpayer", "spouse", "joint", "unknown"}
OWNER_SOURCES = {"page", "intake", "none"}
NOT_IN_LIST = "not_in_this_list"

# Confirmation set (held out; CHECKPOINT 5b)

Never used for training, tuning or earlier evaluation. Built by `scripts/build_confirmation.py`; frozen with
`manifest.csv` and `hashes.csv` (SHA-256 of every text and source file). V1 and V2 are evaluated on it once, after the
freeze. Source files that may not be redistributed are listed with URL, date and SHA-256 (`*_sources_fetched.json`)
and are not shipped.

Parts: A TaxCalcBench TY24 Copy B renders; B unused FATURA test-template invoices; C blank 2025 state returns;
D1 public sample statements (`public_sample_sources.json`; excluded sources and reasons in
`public_sample_sources_excluded.json`); D2 new synthetic layouts (specs in `results/confirmation_specs.md`, rendered
only after review); E vita_samples once labelled.

## Labelling D1 (two people, independently; Claude does not fill these)

`labels_template.csv` lists the D1 pages. Same rules as `data/vita_samples/README.md`:
- One row per form instance; copy the row when a page holds several forms.
- `form_id`: registry id (e.g. `form-w-2`, `form-1099-int`, `in-form-16`) or `not_in_this_list` when the page is not
  one of the registry forms (explanatory guide pages, Form 16A, Form 16D, 1042-S if absent from the registry).
- `owner`: taxpayer | spouse | joint | dependent | unknown. `jurisdiction`: US-federal | US-<state> | IN | other.
- `labeler`: your initials. Save as `labels_<initials>.csv` here. Agreement (Cohen's kappa) is computed when both exist.

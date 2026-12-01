# vita_samples

Source: IRS Form 6744 (Rev. 10-2025), VITA/TCE Volunteer Assistor's Test/Retest, `f6744.pdf`
(md5 f77f52feefe3688f0ed07d466c9c10ab). US Government work, public domain. Scenario taxpayers are fictional.

`labels_template.csv` lists the 28 pages that print at least one OMB number (selection from
`results/phase0/pdf_pages.csv`, column `omb_numbers > 0`). Gold labels are written by two people
independently; Claude does not fill them.

Labeling rules:
- One row per form instance. 10 pages hold two forms: copy the row and label each form separately.
- `form_id`: kyotofin-style id (`form-w-2`, `form-1099-r`, `form-1040-nr-schedule-oi`), or `not_a_form`.
- `owner`: taxpayer | spouse | joint | dependent | unknown.
- `jurisdiction`: US-federal | US-<state code> | other.
- `labeler`: your initials.
- Pages 193-203 carry "TREASURY/IRS AND OMB USE ONLY DRAFT" forms; label what is printed.

Save as `labels_<initials>.csv` in this folder. Agreement (Cohen's kappa on form_id, owner, jurisdiction)
is computed once both files exist.

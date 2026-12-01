# Confirmation set, part D2: layout specs (for review before any page is rendered)

Status: **draft for review**. Nothing below has been generated. Pages are rendered only after the review, with a
generator committed and frozen first (same rules as `src/generators/`: new seeds, invented values, invalid-by-design
identifiers from `src/generators/common.py`, specimen footer stripped from the text the classifiers see).

D2 covers only the document types for which part D1 has no usable public sample:
- broker consolidated 1099 statements: every broker sample found has terms that limit use to personal viewing
  (`data/confirmation/public_sample_sources_excluded.json`);
- bank mortgage interest statements (Form 1098): no bank publishes a filled sample;
- Form 26AS and the Annual Information Statement (AIS): no official filled sample exists (the TRACES 26AS tutorial
  shows portal screens only; the AIS guide is behind a login).

Form 16 has a D1 source (TRACES tutorial samples, flagged for your review); if you veto it, a Form 16 spec is added here.

**How these specs were written.** From the public structure of each document type (IRS Publication 1179 rules for
substitute statements, the 1099 and 1098 box lists, the CBDT/TRACES descriptions of Form 26AS parts and AIS sections)
and the requirement to differ from the layouts our generators already produce (substitute w2-a, w2-b, b-a, b-b;
Indian form16/26as/ais v1-v3). I did not consult v1 or v2 dev errors. Disclosure: I wrote the earlier generators, and
I have seen the test-split error analysis of v1 (for example, Jev answering not_in_this_list on some consolidated-1099
pages of the substitute tier). These specs do not target or avoid those errors deliberately; the reviewer may want to
check that.

**Gold labels** come from construction, as in the other generated tiers: each page's form id(s) are what the generator
printed on it; a page carrying several forms gets all of them (';'-joined); a page carrying no reportable form gets
`not_in_this_list`. Owner: the account holder (taxpayer, spouse or joint for joint accounts), owner_source page.

---

## B1. Full-service broker consolidated statement, landscape (new layout)

- Size: 6 statements, 5 pages each (30 pages). Owners: 3 taxpayer, 1 spouse, 2 joint.
- Page order: (1) cover letter with account summary, (2) 1099-INT, (3) 1099-DIV, (4) 1099-B, (5) supplemental
  information (fees, non-reportable income).
- Arrangement: landscape letter; broker name block top left, "2025 TAX REPORTING STATEMENT" centred, account number
  and statement date top right; recipient name and address in a window-envelope position (left, 2 inches down).
  Each form page is a two-column grid: box number and label left, amount right-aligned; 1099-B is a table with
  columns description, CUSIP, date acquired, date sold, proceeds, cost basis, wash sale, gain or loss, grouped under
  "Short-term covered" and "Long-term covered" with subtotal rows.
- Identifiers printed: on each form page, the form name ("Form 1099-INT", "Form 1099-DIV", "Form 1099-B"), tax year,
  OMB number (1545-0112, 1545-0110, 1545-0715) and "Department of the Treasury - Internal Revenue Service" in a page
  footer, as Publication 1179 requires on substitute statements; payer TIN and recipient TIN (masked to the last 4
  digits: ***-**-1234); account number (invented). The cover page names the forms enclosed but carries no OMB number.
- Gold: page 1 lists the enclosed forms: `form-1099-int;form-1099-div;form-1099-b`; pages 2-4 the single form; page 5
  `not_in_this_list`.

## B2. App-based broker consolidated statement, portrait, compact (new layout)

- Size: 6 statements, 3 pages each (18 pages). Owners: 4 taxpayer, 2 spouse.
- Page order: (1) 1099-DIV and 1099-INT side by side as two boxed panels, (2) 1099-B summary table by term and
  covered status (no lot detail), (3) 1099-MISC (other income) panel plus a year-end summary of realized gains.
- Arrangement: portrait; a coloured title bar "Consolidated Form 1099" with the tax year; a narrow left rail with
  account details; panels with rounded borders; amounts in a monospace font.
- Identifiers printed: form names and tax year in each panel title; OMB numbers in small type under each panel title;
  no "Department of the Treasury" line; recipient TIN masked; payer EIN printed in full (invented, invalid prefix).
- Gold: page 1 `form-1099-div;form-1099-int`; page 2 `form-1099-b`; page 3 `form-1099-misc` (the year-end summary on
  the same page does not add a form).

## M1. Bank mortgage interest statement (Form 1098 substitute, new document type for the confirmation set)

- Size: 12 statements, 1 page each (12 pages). Owners: 6 joint, 4 taxpayer, 2 spouse.
- Arrangement: portrait lender letterhead; "Annual Mortgage Statement 2025" title; borrower block; a boxed table titled
  "Form 1098 Mortgage Interest Statement" with boxes 1-11 (mortgage interest received, outstanding principal,
  origination date, refund of overpaid interest, mortgage insurance premiums, points paid, address of property,
  number of properties, other, acquisition date); below it an escrow activity table (opening balance, deposits,
  property tax paid, hazard insurance paid, closing balance) that is not part of the form.
- Identifiers printed: "Form 1098", tax year, OMB 1545-1380 in the table header; lender (recipient) TIN in full
  (invented, invalid prefix); borrower (payer) TIN masked; loan number (invented).
- Gold: `form-1098`.

## I1. Form 26AS viewed through a bank's net-banking portal and printed (new layout, v4)

- Size: 10 statements, 2 pages each (20 pages). Owners: taxpayer.
- Arrangement: A4 portrait; bank portal header strip (invented bank name, "Tax Credit Statement (Form 26AS) - View")
  above the statement; then "Annual Tax Statement" with PAN, name, assessment year, financial year and status;
  Part I (details of tax deducted at source) as a table with deductor name, TAN, total amount paid/credited, total tax
  deducted, total TDS deposited, then per-transaction rows; Part II (TDS for 15G/15H) with "No Transactions Present";
  Part III onward as compact headed blocks each saying "No Transactions Present" except Part IV (tax paid other than
  TDS/TCS: challan rows with BSR code, date, challan serial number). Page 2 continues Part I rows and ends with the
  legend for status codes.
- Identifiers printed: "Form 26AS" in the portal strip and the title; PAN (invented, invalid 4th character); TANs
  (invented). No CBDT/TRACES logo.
- Gold: `in-form-26as`. Jurisdiction IN.

## I2. AIS, category-wise compact PDF with information codes (new layout, v4)

- Size: 10 statements, 3 pages each (30 pages). Owners: taxpayer.
- Arrangement: A4 portrait; "Annual Information Statement (AIS)" title with financial year and PAN; Part A general
  information (name, date of birth, mobile and email masked, address); Part B as category blocks, each a table with
  columns SR. NO., INFORMATION CODE (for example TDS-192, TDS-194A, SFT-005, SFT-016), INFORMATION DESCRIPTION,
  INFORMATION SOURCE, COUNT, AMOUNT, STATUS; categories: TDS/TCS information, SFT information, payment of taxes,
  demand and refund, other information. Page 3 carries the feedback status legend.
- Identifiers printed: "Annual Information Statement" title, "AIS" in the running header, PAN (invented, invalid 4th
  character). No portal logo.
- Gold: `in-ais`. Jurisdiction IN.

---

Totals if approved as written: B1 30, B2 18, M1 12, I1 20, I2 30 = 110 pages.
Open points for the reviewer: the `not_in_this_list` gold for B1's supplemental page; whether M1's document type
(Form 1098) should be included at all (it is in the registry and appears in TaxCalcBench TY25); the owner mix.

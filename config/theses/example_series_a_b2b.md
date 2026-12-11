# Example fund: Series A, India B2B software (v1)

AN EXAMPLE, NOT A REAL FUND. It shows how to write another fund's thesis so the
evaluator screens against it. Copy this file, rename it (e.g. my_fund.md), and
replace the text with the real fund's published criteria, in your own words.

Version: 1 · Last edited: 2026-12-08

## Fund facts
- Stage: Series A.
- Cheque: $3M to $10M (roughly ₹25 cr to ₹85 cr).
- Geography: India-based teams selling to Indian or global businesses.
- Sector: B2B software and fintech infrastructure only.

## Rules
Each rule has an id. The screener must cite the id it relies on.

R1. Revenue traction. At least ₹8 cr annual recurring revenue, or clearly on track
    for it within 12 months. Weight: high.
R2. Retention. Net revenue retention, logo retention or expansion revenue shows
    customers stay and grow. Weight: high.
R3. Founder-market fit. The team has sold to or worked inside this kind of
    customer before. Weight: high.
R4. Unit economics. Payback, gross margin and sales efficiency make sense at
    Indian price points. Weight: medium.
R5. Sector fit. B2B software or fintech infrastructure. Consumer businesses are a
    Pass on fit, not on quality. Weight: gate.
R6. Stage and round fit. Raising a Series A of $3M to $10M. Weight: gate.

## Verdict guide
- Meet: R5 passes, and at least two of R1 to R3 are strong with no serious red flag.
- Track: right sector but early, or missing evidence; revisit at next milestone.
- Pass: fails R5, or weak on R1 to R3.

## Decision settings
Code reads these lines. Only one rule can be the gate; put the other fit rule
(R6 here) in the rules and the model will still score it.
- Gate: R5
- Gate fail: 1
- Core: R1, R2, R3
- Strong: 4
- Weak: 2
- Meet needs: 2
- Round USD M: 3 to 10

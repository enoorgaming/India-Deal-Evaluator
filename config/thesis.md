# Peak XV Surge (our reading) (v1)

Based on Peak XV Surge's public criteria (surge.peakxv.com/how-we-invest, FAQs,
and TechCrunch coverage of Surge 12, 28 Sept 2026). Surge publishes its criteria
in general terms, so the numbered rules below are OUR reading of them, made
specific enough to screen against. Edit this file to change how deals are judged;
the code never hard-codes a rule.

Version: 1 · Last edited: 2026-12-07

## Fund facts
- Stage: seed, including pre-launch and idea stage.
- Cheque: $500k to $5M (roughly ₹4 cr to ₹42 cr).
- Geography: India-based founders first; companies selling to global markets welcome.
- Sector: any. Current leaning: AI-native products, deep tech, consumer, fintech, healthcare.
- No board seat at seed; co-investors welcome.

## Rules
Each rule has an id. The screener must cite the id it relies on.

R1. Founder strength. Repeat founder, senior operator from a scaled tech company,
    or a deep technical specialist in the field. Weight: high.
R2. Founder-market fit. The team has a clear, specific reason to win in this market
    (lived the problem, unique insight, rare access). Weight: high.
R3. Market size. A credible path to a large market. Prefer a bottom-up estimate;
    treat a top-down TAM with no build-up as a warning, not a pass. Weight: high.
R4. Customer love (only if launched). Evidence of engagement, retention or repeat
    usage. Revenue is a plus, not a requirement. Weight: medium.
R5. Stage and round fit. Raising a seed round whose size fits $500k to $5M.
    Outside this range is a Pass on fit, not on quality. Weight: gate.
R6. Ambition. Could become a generational company: global reach or category
    leadership in India. Weight: medium.
R7. India-specific sanity. Figures in ₹ are read correctly (lakh, crore); GMV is not
    confused with revenue; unit economics make sense at Indian price points. Weight: medium.

## Verdict guide
- Meet: R5 passes, and at least two of R1 to R3 are strong with no serious red flag.
- Track: interesting but too early or missing evidence; revisit at next milestone.
- Pass: fails R5, or weak on R1 to R3. Every Pass goes to the devil's advocate check.

## Decision settings
The verdict guide above, as numbers. Code reads these lines to turn rule scores
(0-5) into Meet / Track / Pass, so change them together with the guide.
- Gate: R5
- Gate fail: 1
- Core: R1, R2, R3
- Strong: 4
- Weak: 2
- Meet needs: 2
- Round USD M: 0.5 to 5

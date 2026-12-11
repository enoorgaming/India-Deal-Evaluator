"""A deliberately dumb baseline for inbox triage: keyword rules, no AI.

Why build this first?
  - It proves the plumbing (contracts -> module -> eval runner) works with zero
    API cost.
  - It gives us a BASELINE score. In Module 1, the Claude version must beat this
    number, or the LLM isn't earning its cost.
"""

from __future__ import annotations

from evaluator.contracts import Category, Email, TriageResult

KEYWORDS: list[tuple[Category, list[str]]] = [
    (Category.lp, ["capital call", "lp ", "limited partner", "fund ii", "allocation", "quarterly report"]),
    (Category.hiring, ["resume", "cv", "internship", "job", "role", "analyst position"]),
    (Category.portfolio_founder, ["board update", "monthly update", "investor update"]),
    (Category.warm_intro, ["intro", "introduce", "connecting you", "meet "]),
    (Category.deal_inbound, ["deck", "raising", "pre-seed", "seed round", "fundraise", "pitch"]),
]

CONFIDENCE_FLOOR = 0.5  # below this, the module says "needs human" instead of guessing


def triage(email: Email) -> TriageResult:
    text = f"{email.subject} {email.body}".lower()
    has_deck = any(a.lower().endswith((".pdf", ".pptx", ".key")) for a in email.attachments)

    hits = [(cat, sum(k in text for k in kws)) for cat, kws in KEYWORDS]
    hits = [(c, n) for c, n in hits if n > 0]
    if not hits:
        return TriageResult(email_id=email.id, category=Category.other, confidence=0.3,
                            reason="No keywords matched", has_deck=has_deck,
                            needs_human=True)

    hits.sort(key=lambda x: x[1], reverse=True)
    best, n = hits[0]
    total = sum(n for _, n in hits)
    confidence = round(n / total, 2)
    return TriageResult(
        email_id=email.id,
        category=best,
        confidence=confidence,
        reason=f"Matched {n} '{best.value}' keyword(s)",
        has_deck=has_deck,
        needs_human=confidence < CONFIDENCE_FLOOR,
    )

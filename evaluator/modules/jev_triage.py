"""Module 1b: inbox triage with Jev, a decision model (see evaluator/decision.py).

Same contract as keyword_triage and llm_triage (Email in, TriageResult out),
so the same eval scores all three side by side.

The category definitions are read from the same config/triage_categories.md
that Gemini reads, so both engines are judged on identical instructions.
"""

from __future__ import annotations

import re
from pathlib import Path

from evaluator import decision
from evaluator.contracts import Category, Email, TriageResult
from evaluator.modules import keyword_triage

CATEGORIES_PATH = Path(__file__).resolve().parents[2] / "config" / "triage_categories.md"
CONFIDENCE_FLOOR = 0.6


def _load_criteria() -> tuple[dict[str, str], str]:
    """Turn '- **name**: definition' bullets into Jev's criteria dict."""
    text = CATEGORIES_PATH.read_text(encoding="utf-8")
    criteria = {
        m.group(1): " ".join(m.group(2).split())
        for m in re.finditer(r"^- \*\*(\w+)\*\*:\s*(.*?)(?=^- \*\*|^## |\Z)", text, re.M | re.S)
    }
    assert set(criteria) == {c.value for c in Category}, f"categories file out of sync: {set(criteria)}"
    guidance = text.split("## When to say", 1)[1].split("\n", 1)[1].strip()
    return criteria, guidance


CRITERIA, GUIDANCE = _load_criteria()
INSTRUCTIONS = (
    "This is an email in the inbox of an Indian seed-stage venture fund. "
    "Which category does it belong to? "
    # Jev returns probabilities, not explanations, so only the deal-recall rule applies.
    + next(line for line in " ".join(GUIDANCE.split()).split(". ") if "costliest" in line)
)


def _has_deck(email: Email) -> bool:
    return any(a.lower().endswith((".pdf", ".pptx", ".key")) for a in email.attachments)


def triage(email: Email) -> TriageResult:
    state = (
        f"From: {email.sender}\nSubject: {email.subject}\n"
        f"Attachments: {', '.join(email.attachments) or 'none'}\n\n{email.body}"
    )
    try:
        ans = decision.choose(state, INSTRUCTIONS, CRITERIA)
    except Exception as e:  # same fallback rule as the Gemini module
        base = keyword_triage.triage(email)
        return base.model_copy(update={
            "needs_human": True,
            "reason": f"Jev failed ({type(e).__name__}: {str(e)[:80]}); keyword fallback: {base.reason}",
        })

    runner_up = sorted(ans.probabilities.items(), key=lambda kv: kv[1], reverse=True)[1:2]
    reason = f"Jev p={ans.confidence:.2f}" + (
        f"; runner-up {runner_up[0][0]} p={runner_up[0][1]:.2f}" if runner_up else ""
    )
    return TriageResult(
        email_id=email.id,
        category=Category(ans.choice),
        confidence=ans.confidence,
        reason=reason,  # Jev gives probabilities, not an explanation
        has_deck=_has_deck(email),
        needs_human=ans.confidence < CONFIDENCE_FLOOR,
    )

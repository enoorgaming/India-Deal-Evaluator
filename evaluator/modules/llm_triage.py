"""Module 1: inbox triage with an LLM (Gemini today, via evaluator/llm.py).

Same contract as the keyword baseline: Email in, TriageResult out. That is why
the eval runner can score both with the same code and compare them fairly.

Three ideas to notice:
  1. The category definitions live in config/triage_categories.md, not in this
     file. Change the definitions there; the prompt picks them up.
  2. The model only fills in what needs judgement (category, confidence,
     reason). Plain facts, like whether a PDF is attached, are computed in code.
     Never pay a model to do what one line of Python does reliably.
  3. Fallback: if the API call fails or returns a bad shape, we fall back to
     the keyword baseline and mark the email "needs human". The inbox never
     breaks just because the AI did.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from evaluator import llm
from evaluator.contracts import Category, Email, TriageResult
from evaluator.modules import keyword_triage

CATEGORIES_PATH = Path(__file__).resolve().parents[2] / "config" / "triage_categories.md"
CONFIDENCE_FLOOR = 0.6  # below this, a human checks it


class _ModelAnswer(BaseModel):
    """What we ask the model for. Only the judgement calls."""
    reason: str = Field(description="One sentence: the evidence for the category")
    category: Category
    confidence: float = Field(ge=0, le=1, description="0 to 1, how sure you are")


SYSTEM = (
    "You triage the inbox of an Indian seed-stage venture fund. "
    "Classify each email into exactly one category using these definitions:\n\n"
    + CATEGORIES_PATH.read_text(encoding="utf-8")
    + "\n\nAnswer in the JSON shape requested. Give the reason first, then the category."
)


def _has_deck(email: Email) -> bool:
    return any(a.lower().endswith((".pdf", ".pptx", ".key")) for a in email.attachments)


def triage(email: Email) -> TriageResult:
    prompt = (
        f"From: {email.sender}\n"
        f"Subject: {email.subject}\n"
        f"Attachments: {', '.join(email.attachments) or 'none'}\n\n"
        f"{email.body}"
    )
    try:
        ans = llm.ask_json(SYSTEM, prompt, _ModelAnswer)
    except Exception as e:  # API down, rate limit, bad JSON: fall back, never crash
        base = keyword_triage.triage(email)
        return base.model_copy(update={
            "needs_human": True,
            "reason": f"LLM failed ({type(e).__name__}); keyword fallback: {base.reason}",
        })

    return TriageResult(
        email_id=email.id,
        category=ans.category,
        confidence=ans.confidence,
        reason=ans.reason,
        has_deck=_has_deck(email),
        needs_human=ans.confidence < CONFIDENCE_FLOOR,
    )

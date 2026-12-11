"""Module 4: devil's advocate. A second model call that argues AGAINST the screener.

Why: the screener is built to say no to most deals. A fund's worst mistake is
passing on the next Swiggy, and a lot of great companies look thin at seed. So
before any deal is dropped, a second call is told to make the strongest honest
case FOR it. If that case is strong and points to real evidence in the deck, the
deal is flagged a "rough diamond" and a human looks.

Choices (see docs/WALKTHROUGH.md):
  - Runs on every Pass on QUALITY and every Track. A Pass on FIT (the thesis gate,
    e.g. round size) is skipped: a $20M Series B isn't a seed deal however good it is.
  - The model argues and rates its own case 0-5. CODE decides rough_diamond:
    strength >= 4 AND the argument cites deck pages that exist. "Great vibes"
    with no evidence doesn't rescue anything.
  - Blind mode, like the screener: the model must argue from the deck, not from
    what it knows happened to the company later.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from evaluator import llm
from evaluator.contracts import BullCase, DealFacts, ScreenResult, Verdict
from evaluator.modules.screener import _blind, is_fit_pass
from evaluator.thesis import Thesis, load_thesis

ROUGH_DIAMOND_STRENGTH = 4


class _ModelAnswer(BaseModel):
    argument: str = Field(description="The strongest honest case for meeting the founders, 3-6 sentences")
    strength: int = Field(ge=0, le=5, description="How convincing your case is to a skeptical partner, 0-5")
    rules_underrated: list[str] = Field(description="Thesis rule ids the screener scored too low, e.g. ['R2']")
    deck_pages: list[int] = Field(description="Deck pages your argument relies on")


SYSTEM = """You are the devil's advocate on an Indian seed fund's investment committee.
The screener below recommended NOT meeting this company. Your job: make the
strongest HONEST case for meeting the founders anyway.

- Argue only from what is in the deck. Cite the pages. Do not use anything you
  may know about this company from after the deck's date.
- Look for what a checklist misses: an unusual founder insight, early signs of
  love from customers, a market that is small today but could be huge, a
  screener reason that is about missing info rather than a real weakness.
- Then rate your own case honestly, 0-5. Most passed deals deserve a 1 or 2.
  Give 4 or 5 only if a skeptical partner would agree a meeting is worth an hour.

THE FUND'S THESIS:
"""


def should_argue(screen: ScreenResult) -> tuple[bool, str]:
    if screen.needs_human:
        return False, "screener needs a human already"
    if screen.verdict == Verdict.meet:
        return False, "already Meet"
    if is_fit_pass(screen):
        return False, "Pass on fit (failed the thesis gate), not quality: outside the fund's mandate"
    return True, ""


def argue(facts: DealFacts, pages: list[str], screen: ScreenResult,
          deck_date: str | None = None, thesis: Thesis | None = None, blind: bool = True) -> BullCase | None:
    """Returns None when the deal isn't one we argue for (see should_argue)."""
    go, _ = should_argue(screen)
    if not go:
        return None
    thesis = thesis or load_thesis()
    deck_text = "\n\n".join(f"=== Page {i} ===\n{t}" for i, t in enumerate(pages, 1))
    screen_json = screen.model_dump_json(include={"verdict", "verdict_reason", "rule_scores", "red_flags", "missing_info"})
    facts_json = facts.model_dump_json(exclude={"unreadable"})
    if blind:
        names = [facts.company.value or ""]
        deck_text, facts_json, screen_json = (_blind(x, names) for x in (deck_text, facts_json, screen_json))
    prompt = (f"Deck date: {deck_date or 'unknown'}\n\nThe screener's decision:\n{screen_json}\n\n"
              f"Facts extracted from the deck:\n{facts_json}\n\nThe deck, page by page:\n{deck_text}")
    try:
        ans = llm.ask_json(SYSTEM + thesis.raw, prompt, _ModelAnswer, temperature=0.0)
    except Exception as e:  # fallback: if we can't argue, a human should look rather than silently drop
        return BullCase(argument=f"Devil's advocate failed ({type(e).__name__}); a human should glance at this one.",
                        strength=0, rough_diamond=True)
    return finalize(ans.argument, ans.strength, ans.rules_underrated, ans.deck_pages, len(pages),
                    [r.id for r in thesis.rules])


def finalize(argument: str, strength: int, rules: list[str], deck_pages: list[int],
             n_pages: int, rule_ids: list[str]) -> BullCase:
    """Code, not the model, decides what counts as a rough diamond."""
    pages = sorted({p for p in deck_pages if 1 <= p <= n_pages})
    rules = [r for r in rules if r in rule_ids]
    return BullCase(argument=argument, strength=strength, rules_underrated=rules, deck_pages=pages,
                    rough_diamond=strength >= ROUGH_DIAMOND_STRENGTH and bool(pages))

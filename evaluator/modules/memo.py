"""Module 7: first-look memo. Only on demand: the "Write memo" button on a Meet deal.

It never runs automatically. That saves cost and keeps you in charge: a memo is
something a partner reads, so a human decides it's worth writing.

In:  DealFacts (Module 2), the screener's verdict (3), devil's advocate (4, if
     any), India context (6, if run).
Out: Memo: snapshot, thesis fit, key risks, questions for the founder call.

Checking the model with code, not trust: after the memo is written, every number
in it is looked up in the inputs. A number that isn't there (allowing lakh/crore
and million/billion conversions) is listed in `unverified_numbers`, and the app
shows it in red. A memo with a made-up number is worse than no memo.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from evaluator import llm
from evaluator.contracts import BullCase, DealFacts, IndiaContext, Memo, ScreenResult, Verdict
from evaluator.thesis import Thesis, load_thesis


class _ModelAnswer(BaseModel):
    company: str
    snapshot: str = Field(description="4-6 sentences: what they do, for whom, traction, the ask. Cite pages as (p.N).")
    thesis_fit: str = Field(description="How the deal maps to the thesis rules, citing rule ids (R1...) and pages")
    risks: list[str] = Field(description="3-5 key risks, most serious first, each one sentence")
    founder_questions: list[str] = Field(description="5-8 sharp questions for the first founder call")


SYSTEM = """You write a 1-2 page first-look memo for an Indian seed fund's partners.
Use ONLY the inputs given: the facts extracted from the deck (each with page and
quote), the screener's rule scores, the devil's advocate case and the India
context. Every number you write must come from those inputs, written the same
way (₹ crore, ₹ lakh, $ million). Never compute new numbers or estimate.
Cite deck pages as (p.N) and thesis rules by id (R1...).
Be direct and specific. Risks should be real risks, not generic ones. Founder
questions should target what the deck doesn't answer (see missing_info).

THE FUND'S THESIS:
"""

_NUM = re.compile(r"(?<![A-Za-z])(\d[\d,]*\.?\d*)")
_RULE = re.compile(r"\bR\d+\b")
# Page refs: "(p.4)", "(pp. 4-6)", "(p.10, p.11, p.12)", "page 3 and 5". Not claims, so not checked.
_PAGE = re.compile(r"\((?:\s*p+\.?\s*\d+(?:\s*[-–]\s*\d+)?\s*,?)+\)|\bpages?\s+\d+(?:\s*(?:,|and|-|–)\s*\d+)*", re.I)


def numbers_in(text: str) -> list[float]:
    text = _PAGE.sub(" ", _RULE.sub(" ", text))  # page refs and rule ids aren't claims
    out = []
    for m in _NUM.finditer(text):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def check_numbers(memo: Memo, sources: list[str], ignore_below: float = 10) -> list[str]:
    """Numbers in the memo that can't be found in the inputs. Pure code, no API."""
    known = set()
    for s in sources:
        for n in numbers_in(s):
            known.update({round(n * k, 6) for k in (1, 100, 0.01, 1000, 0.001)})  # lakh<->crore, million<->billion
    text = " ".join([memo.snapshot, memo.thesis_fit, *memo.risks, *memo.founder_questions])
    bad = []
    for n in numbers_in(text):
        if n < ignore_below or (1990 <= n <= 2035 and n == int(n)):  # small counts and years aren't checked
            continue
        if not any(abs(n - k) <= 0.005 * max(abs(k), 1e-9) for k in known):
            bad.append(f"{n:g}")
    return sorted(set(bad), key=bad.index)


def can_write(screen: ScreenResult | None, human_verdict: Verdict | None = None) -> tuple[bool, str]:
    verdict = human_verdict or (screen.verdict if screen else None)
    if verdict != Verdict.meet:
        return False, "Memos are only for Meet deals (yours or the screener's)"
    return True, ""


def write_memo(facts: DealFacts, screen: ScreenResult, bull: BullCase | None = None,
               context: IndiaContext | None = None, deck_date: str | None = None,
               thesis: Thesis | None = None) -> Memo:
    thesis = thesis or load_thesis()
    parts = {
        "deck_date": deck_date or "unknown",
        "facts": facts.model_dump_json(exclude={"unreadable"}),
        "screen": screen.model_dump_json(),
        "devils_advocate": bull.model_dump_json() if bull else "not run",
        "india_context": context.model_dump_json(exclude={"tool_calls"}) if context else "not run",
    }
    prompt = "\n\n".join(f"{k.upper()}:\n{v}" for k, v in parts.items())
    ans = llm.ask_json(SYSTEM + thesis.raw, prompt, _ModelAnswer, temperature=0.2)
    memo = Memo(**ans.model_dump())
    memo.unverified_numbers = check_numbers(memo, list(parts.values()))
    return memo


def to_markdown(m: Memo) -> str:
    warn = (f"\n> **Check these numbers:** {', '.join(m.unverified_numbers)} "
            f"aren't in the deck facts or context.\n" if m.unverified_numbers else "")
    return (f"# {m.company}: first-look memo\n{warn}\n## Snapshot\n{m.snapshot}\n\n## Thesis fit\n{m.thesis_fit}\n\n"
            "## Key risks\n" + "\n".join(f"- {r}" for r in m.risks) +
            "\n\n## Questions for the founder call\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(m.founder_questions, 1)))

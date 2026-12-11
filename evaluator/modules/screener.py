"""Module 3: thesis screener. DealFacts + the deck + thesis.md -> Meet / Track / Pass.

Design, in plain words:
  - The MODEL does the judging it is good at: it scores each thesis rule 0-5,
    explains why, and cites the deck pages. If the deck gives no evidence for a
    rule, it says so (score = None) instead of guessing.
  - CODE makes the final call from those scores, using the verdict guide in
    config/thesis.md. So the same scores always give the same verdict, and you
    can read exactly why a deal was passed. An LLM asked "Meet or Pass?" directly
    drifts from run to run; arithmetic doesn't.
  - Blind mode (on by default): the company's name is hidden from the model.
    Gemini has read about Swiggy and Meesho; without this it would "predict"
    winners from hindsight, not from the deck. That's data leakage.

Checks in code, not trust: every thesis rule must be scored exactly once, and
cited pages must exist in the deck. If the model breaks the contract twice, the
deal goes to a human instead of getting a made-up verdict.

Self-consistency: each deck is scored `samples` times (default 3) and the median
score per rule is used, because a single run can wobble by a point right on a
verdict line.
"""

from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel, Field

from evaluator import llm
from evaluator.contracts import DealFacts, RuleScore, ScreenResult, Verdict
from evaluator.thesis import Settings, Thesis, load_thesis

# How scores become a verdict (gate rule, core rules, what counts as strong or
# weak) is read from the "## Decision settings" section of the thesis file, so
# another fund's thesis can change it without touching code. See evaluator/thesis.py.


class _ModelAnswer(BaseModel):
    rule_scores: list[RuleScore] = Field(description="Exactly one entry per thesis rule, in order")
    red_flags: list[str] = Field(description="Only serious problems a partner would stop at. Empty if none.")
    missing_info: list[str] = Field(description="What you'd ask the founder because the deck doesn't say")


SYSTEM = """You are a senior partner at an Indian seed fund screening a pitch deck
against the fund's written thesis. The thesis (below) is the only standard.

How to score each rule (0-5):
  5 exceptional, 4 strong, 3 adequate, 2 weak, 1 very weak, 0 disqualifying.
  null = the deck gives no evidence either way. Say what's missing in the reason.
  Score only what the deck shows. Polish and buzzwords are not evidence.
Judge as of the deck's date, using only the deck. You do not know what happened
to this company later, and must not use anything you may have read about it.
For each rule: the rule id exactly as written (R1, R2, ...), the score, one or two
sentences of reason, and the deck page numbers you relied on.
If a rule depends on a figure the deck doesn't give (e.g. the round size for a
stage/round-fit rule), score null and add it to missing_info; that is not a
failure. Use the deck's date when judging whether the round fits.
red_flags: only serious problems (e.g. numbers that contradict each other,
impossible unit economics, a founder conflict, a legal problem). A thin deck or
an early stage is not a red flag.

THE FUND'S THESIS:
"""


def _blind(text: str, names: list[str]) -> str:
    for n in sorted({n for n in names if n and len(n) > 2}, key=len, reverse=True):
        text = re.sub(re.escape(n), "[Company]", text, flags=re.I)
    return text


def decide(scores: dict[str, int | None], red_flags: list[str], cfg: Settings | None = None) -> tuple[Verdict, str]:
    """The verdict guide, as code. Same scores in, same verdict out."""
    cfg = cfg or Settings()
    gate = scores.get(cfg.gate) if cfg.gate else None
    if gate is not None and gate <= cfg.gate_fail:
        return Verdict.pass_, f"Fails the {cfg.gate} gate (fit, score {gate}): Pass on fit, not quality"
    core = {r: scores.get(r) for r in cfg.core}
    scored = {r: s for r, s in core.items() if s is not None}
    strong = [r for r, s in scored.items() if s >= cfg.strong]
    # No evidence is not weakness: Pass on quality needs at least 2 core rules
    # actually scored, and all of them weak. Otherwise the deck is just thin.
    if len(scored) >= min(2, len(cfg.core)) and all(s <= cfg.weak for s in scored.values()):
        return Verdict.pass_, f"Weak on {', '.join(scored)} ({scored})"
    gate_txt = f", passes {cfg.gate}" if cfg.gate else ""
    if len(strong) >= cfg.meet_needs and not red_flags:
        return Verdict.meet, f"Strong on {', '.join(strong)}{gate_txt}, no red flags"
    unknown = [r for r in cfg.core if core[r] is None]
    why = (f"red flags: {'; '.join(red_flags)}" if len(strong) >= cfg.meet_needs else
           f"only {len(strong)} of {', '.join(cfg.core)} strong (needs {cfg.meet_needs})"
           + (f"; no evidence on {', '.join(unknown)}" if unknown else ""))
    return Verdict.track, f"Interesting but {why}"


def _borderline(scores: dict[str, int | None], red_flags: list[str], cfg: Settings) -> bool:
    """Would moving any one gate/core score by a single point change the verdict?"""
    base = decide(scores, red_flags, cfg)[0]
    for r in [cfg.gate, *cfg.core]:
        if r and scores.get(r) is not None:
            for d in (-1, 1):
                if decide({**scores, r: min(5, max(0, scores[r] + d))}, red_flags, cfg)[0] != base:
                    return True
    return False


GATE_MARGIN = 0.2  # only clearly-outside rounds fail in code; near the edge, the model judges


def code_gate(facts: DealFacts, cfg: Settings) -> str | None:
    """Free stage/cheque check from the extracted round size (CODE_GATE=1).
    Returns a Pass reason if the round is clearly outside the thesis range, else None."""
    if not cfg.round_usd_m:
        return None
    usd = facts.round_size_usd_m.value
    if usd is None and facts.round_size_inr_cr.value is not None:
        usd = facts.round_size_inr_cr.value * 1e7 / llm.USD_TO_INR / 1e6
    if usd is None:
        return None  # unknown round size: not a failure, the model scores it
    lo, hi = cfg.round_usd_m
    if usd < lo * (1 - GATE_MARGIN) or usd > hi * (1 + GATE_MARGIN):
        return (f"Fails the round-size gate (code check): ${usd:,.1f}M vs ${lo:g}M-${hi:g}M. "
                "Pass on fit, not quality; no AI call made")
    return None


def is_fit_pass(screen: ScreenResult) -> bool:
    """A Pass because the deal is outside the fund's mandate (failed the gate), not on quality."""
    return screen.verdict == Verdict.pass_ and screen.verdict_reason.startswith("Fails the ") and " gate" in screen.verdict_reason


def _combine(samples: list[_ModelAnswer], rule_ids: list[str]) -> _ModelAnswer:
    """Self-consistency: the middle (median) score per rule across samples.

    One run's score can wobble by a point (a 3 one time, a 4 the next), and a
    point decides whether a rule is "strong". The median of 3 rarely wobbles.
    The reason and pages shown come from the sample closest to the median.
    """
    med: dict[str, int | None] = {}
    for rid in rule_ids:
        vals = [x.score for a in samples for x in a.rule_scores if x.rule_id == rid]
        nums = sorted(v for v in vals if v is not None)
        med[rid] = nums[len(nums) // 2] if len(nums) > len(vals) / 2 else None  # mostly "no evidence" -> None

    def distance(a: _ModelAnswer) -> int:
        return sum(abs((x.score if x.score is not None else -9) - (med[x.rule_id] if med[x.rule_id] is not None else -9))
                   for x in a.rule_scores)
    best = min(samples, key=distance)
    scores = [x.model_copy(update={"score": med[x.rule_id]}) for x in best.rule_scores]
    flagged = [a for a in samples if a.red_flags]
    red = best.red_flags if len(flagged) > len(samples) / 2 else []  # a flag must show up in most samples
    if len(flagged) > len(samples) / 2 and not red:
        red = flagged[0].red_flags
    return _ModelAnswer(rule_scores=scores, red_flags=red, missing_info=best.missing_info)


def screen(facts: DealFacts, pages: list[str], deck_date: str | None = None,
           thesis: Thesis | None = None, blind: bool = True, samples: int = 3) -> ScreenResult:
    thesis = thesis or load_thesis()
    if os.getenv("CODE_GATE", "").strip() == "1":
        fit = code_gate(facts, thesis.settings)
        if fit:  # clearly outside the cheque range: Pass on fit with no AI call
            return ScreenResult(verdict=Verdict.pass_, verdict_reason=fit, rule_scores=[],
                                missing_info=[], thesis_version=thesis.label)
    rule_ids = [r.id for r in thesis.rules]
    names = [facts.company.value or ""]
    deck_text = "\n\n".join(f"=== Page {i} ===\n{t}" for i, t in enumerate(pages, 1))
    facts_json = facts.model_dump_json(exclude={"unreadable"})
    if blind:
        deck_text, facts_json = _blind(deck_text, names), _blind(facts_json, names)
    prompt = (
        f"Deck date: {deck_date or 'unknown'}\n\n"
        f"Facts already extracted and checked from the deck (page + quote each):\n{facts_json}\n\n"
        f"The deck's text, page by page (some slides may be images with no text):\n{deck_text}\n\n"
        f"Score every rule: {', '.join(rule_ids)}."
    )

    def one_sample():
        problem = ""
        for _ in range(2):  # one retry if the model breaks the contract
            try:
                a = llm.ask_json(SYSTEM + thesis.raw, prompt, _ModelAnswer, temperature=0.0)
            except Exception as e:
                problem = f"model call failed ({type(e).__name__})"
                continue
            got = [x.rule_id for x in a.rule_scores]
            if sorted(got) == sorted(rule_ids):
                return a, ""
            problem = f"scored rules {got}, expected {rule_ids}"
        return None, problem

    def run(n: int) -> list:
        with ThreadPoolExecutor(n) as pool:
            return list(pool.map(lambda _: one_sample(), range(n)))

    if os.getenv("SCREEN_MODE", "").strip().lower() == "cheap":
        # Cheap mode: one run. Only if its verdict is borderline (one point either way on
        # the gate or a core rule would change it) pay for the other runs and take the median.
        results = run(1)
        first = results[0][0]
        if first is None or _borderline({x.rule_id: x.score for x in first.rule_scores}, first.red_flags, thesis.settings):
            results += run(max(samples - 1, 2))
    else:
        results = run(samples)
    good = [a for a, _ in results if a is not None]
    problem = next((p for _, p in results if p), "")
    ans = _combine(good, rule_ids) if len(good) > len(results) // 2 else None

    if ans is None:  # fallback: a human decides, nothing is invented
        return ScreenResult(verdict=Verdict.track, verdict_reason=f"NEEDS HUMAN: {problem}",
                            rule_scores=[], missing_info=[], thesis_version=thesis.label,
                            needs_human=True)

    for s in ans.rule_scores:  # cited pages must exist
        s.deck_pages = [p for p in s.deck_pages if 1 <= p <= len(pages)]
    scores = {s.rule_id: s.score for s in ans.rule_scores}
    verdict, why = decide(scores, ans.red_flags, thesis.settings)
    missing = list(ans.missing_info)
    gate = thesis.settings.gate
    if gate and scores.get(gate) is None:  # unknown is not a fail: judged on the other rules, flagged
        why += f" ({gate} unconfirmed: round size not stated)"
    if gate and scores.get(gate) is None and not any("round" in m.lower() for m in missing):
        missing.append(f"evidence for {gate} (round size / stage)")
    return ScreenResult(verdict=verdict, verdict_reason=why,
                        rule_scores=sorted(ans.rule_scores, key=lambda s: rule_ids.index(s.rule_id)),
                        red_flags=ans.red_flags, missing_info=missing, thesis_version=thesis.label)


if __name__ == "__main__":
    import sys

    from evaluator.modules import deck_reader
    pdf = Path(sys.argv[1]).read_bytes()
    pages = deck_reader.load_pages(pdf)
    facts = deck_reader.verify(deck_reader.extract(pdf, pages), pages)
    r = screen(facts, pages, sys.argv[2] if len(sys.argv) > 2 else None)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(r.model_dump(mode="json"), indent=2, ensure_ascii=False))

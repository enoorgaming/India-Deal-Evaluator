"""Module 5: backtest. Would the evaluator have picked the winners, judged only
on the deck, on the deck's date?

    python -m evals.backtest evals/data/real_decks                 # uses saved results: no API calls
    python -m evals.backtest evals/data/real_decks --screen        # also screens decks with no saved result
    python -m evals.backtest evals/data/real_decks --advocate      # also runs the devil's advocate where missing
    python -m evals.backtest evals/data/real_decks --thesis my_fund # another fund's thesis (config/theses/my_fund.md)

Inputs, all in the deck folder:
  labels.jsonl          from labels.xlsx: needs deck_date, outcome, outcome_source per deck
  results.jsonl         Module 2's facts (from evals.deck_eval)
  screen_results.jsonl  Module 3's verdicts (from evals.screen_eval, or --screen)
  bull_cases.jsonl      Module 4's arguments (written by --advocate)

Output: a scorecard. For each outcome group (big winner ... shut down): how many
got Meet, Track or Pass, then the same with the devil's advocate rescuing rough
diamonds, plus every winner the evaluator would have dropped and why.

Guardrails:
  - A deck with no date or no outcome is left out, not guessed. A missing source
    link is allowed for famous companies but noted in the report. An outcome
    you can't prove isn't data.
  - Blind mode in Modules 3 and 4 hides the company name from the model, so it
    can't "predict" a winner it has read about. Leakage would make this whole
    scorecard meaningless.
  - With few decks, conclusions are humble: the report says how many it rests on.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from evaluator.contracts import BullCase, DealFacts, Outcome, ScreenResult, Verdict
from evaluator.thesis import load_thesis, results_file, strip_thesis_arg, thesis_arg

WINNERS = {Outcome.big_winner, Outcome.decent}
ORDER = [Outcome.big_winner, Outcome.decent, Outcome.small, Outcome.shut_down]


def parse_outcome(raw) -> Outcome | None:
    if raw is None:
        return None
    s = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {"winner": "big_winner", "big": "big_winner", "shutdown": "shut_down", "dead": "shut_down"}
    s = aliases.get(s, s)
    try:
        return Outcome(s)
    except ValueError:
        return None


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def majority_screen(runs: list[dict]) -> ScreenResult:
    """screen_results.jsonl keeps every run; use the verdict most runs agreed on."""
    results = [ScreenResult.model_validate(r) for r in runs]
    top = Counter(r.verdict for r in results).most_common(1)[0][0]
    return next(r for r in results if r.verdict == top)


def scorecard(cases: list[dict]) -> str:
    """cases: {deck, outcome: Outcome, verdict: Verdict, rescued: bool, reason, bull}. Pure code, no API."""
    out = []
    n = len(cases)
    groups = defaultdict(list)
    for c in cases:
        groups[c["outcome"]].append(c)

    def table(title: str, decide) -> None:
        out.append(f"\n{title}")
        out.append(f"  {'outcome':12s} {'n':>3s}   " + "   ".join(f"{h:>5s}" for h in decide(None)))
        for o in ORDER:
            g = groups.get(o, [])
            if not g:
                continue
            counts = Counter(decide(c) for c in g)
            out.append(f"  {o.value:12s} {len(g):3d}   " + "   ".join(f"{counts.get(h, 0):5d}" for h in decide(None)))

    table("Screener alone:", lambda c: ("meet", "track", "pass") if c is None else c["verdict"].value)
    table("With devil's advocate (rough diamonds go to a human):",
          lambda c: ("look", "drop") if c is None else ("look" if c["verdict"] == Verdict.meet or c["rescued"] else "drop"))

    winners = [c for c in cases if c["outcome"] in WINNERS]
    others = [c for c in cases if c["outcome"] not in WINNERS]
    if winners:
        alone = sum(c["verdict"] == Verdict.meet for c in winners)
        with_da = sum(c["verdict"] == Verdict.meet or c["rescued"] for c in winners)
        out.append(f"\nWinners (big_winner + decent) sent to a meeting: {alone}/{len(winners)} alone, "
                   f"{with_da}/{len(winners)} with the devil's advocate")
    if others:
        cost = sum(c["verdict"] == Verdict.meet or c["rescued"] for c in others)
        extra = sum(c["rescued"] and c["verdict"] != Verdict.meet for c in others)
        out.append(f"Non-winners sent to a meeting: {cost}/{len(others)} "
                   f"({extra} of them only because of the devil's advocate: that's its cost)")
    missed = [c for c in winners if not (c["verdict"] == Verdict.meet or c["rescued"])]
    if missed:
        out.append("\nWinners it would have dropped:")
        for c in missed:
            out.append(f"  {c['deck']}: {c['verdict'].value} ({c['reason']})")
            if c.get("bull"):
                out.append(f"      devil's advocate ({c['bull'].strength}/5): {c['bull'].argument[:200]}")
    if not others:
        out.append("\nWARNING: every deck here is a winner (survivorship bias). The scorecard can't tell a good "
                   "screener from one that says Meet to everything. Add decks from companies that shut down or stayed small.")
    out.append(f"\nBased on {n} decks. With under 30, treat every number as a hint, not a finding.")
    return "\n".join(out)


def main(folder: str, screen_missing: bool, advocate_missing: bool, thesis_path: str | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(folder)
    thesis = load_thesis(thesis_path)
    screen_file, bull_file = results_file(folder, "screen_results", thesis), results_file(folder, "bull_cases", thesis)
    labels = _read_jsonl(folder / "labels.jsonl")
    facts = {r["deck"]: DealFacts.model_validate(r["final"]) for r in _read_jsonl(folder / "results.jsonl")}
    screens = {r["deck"]: majority_screen(r["runs"]) for r in _read_jsonl(screen_file)}
    bulls = {r["deck"]: (BullCase.model_validate(r["bull"]) if r["bull"] else None)
             for r in _read_jsonl(bull_file)}

    usable, skipped = [], []
    for row in labels:
        d, outcome = row["deck"], parse_outcome(row.get("outcome"))
        if not row.get("deck_date"):
            skipped.append(f"{d}: no deck date")
        elif outcome is None:
            skipped.append(f"{d}: no outcome (or not one of big_winner/decent/small/shut_down)")
        else:
            usable.append((row, outcome))
    unsourced = sum(1 for row, _ in usable if not row.get("outcome_source"))

    if screen_missing or advocate_missing:
        from evaluator.modules import deck_reader, devils_advocate, screener
    new_bulls = {}
    cases = []
    for row, outcome in usable:
        d = row["deck"]
        if d not in screens:
            if not screen_missing or d not in facts:
                skipped.append(f"{d}: not screened yet (run evals.screen_eval or pass --screen)")
                continue
            pages = deck_reader.load_pages((folder / d).read_bytes())
            screens[d] = screener.screen(facts[d], pages, str(row["deck_date"]), thesis)
        s = screens[d]
        if d not in bulls and advocate_missing and d in facts:
            pages = deck_reader.load_pages((folder / d).read_bytes())
            bulls[d] = new_bulls[d] = devils_advocate.argue(facts[d], pages, s, str(row["deck_date"]), thesis)
        b = bulls.get(d)
        cases.append({"deck": d, "outcome": outcome, "verdict": s.verdict, "reason": s.verdict_reason,
                      "rescued": bool(b and b.rough_diamond), "bull": b})

    if new_bulls:
        existing = {r["deck"]: r for r in _read_jsonl(bull_file)}
        existing.update({d: {"deck": d, "bull": b.model_dump(mode="json") if b else None} for d, b in new_bulls.items()})
        bull_file.write_text(
            "\n".join(json.dumps(v, ensure_ascii=False) for v in existing.values()) + "\n", encoding="utf-8")

    print(f"\n== backtest on {folder}, thesis: {thesis.label} ==")
    if skipped:
        print("\nLeft out:")
        for s in skipped:
            print(f"  {s}")
    if not cases:
        print("\nNo usable decks yet. Fill the deck date, outcome and outcome source columns in labels.xlsx,"
              f" then `python -m evals.data.label_sheet build {folder}`.")
        return
    no_da = [c["deck"] for c in cases if c["verdict"] != Verdict.meet and c["bull"] is None]
    if no_da and not advocate_missing:
        print(f"\nNote: {len(no_da)} Pass/Track deck(s) have no devil's advocate result yet (pass --advocate to run it).")
    print(scorecard(cases))
    if unsourced:
        print(f"\nNote: {unsourced} outcome(s) have no source link; they rest on your own judgement of well-known companies.")


if __name__ == "__main__":
    args = [a for a in strip_thesis_arg(sys.argv[1:]) if not a.startswith("--")]
    if len(args) != 1:
        sys.exit("usage: python -m evals.backtest <deck folder> [--screen] [--advocate] [--thesis <file>]")
    main(args[0], "--screen" in sys.argv, "--advocate" in sys.argv, thesis_arg())

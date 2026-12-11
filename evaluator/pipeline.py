"""The pipeline: joins Modules 1-4 and saves one DealRecord per email.

    python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks --offline
    python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks
    python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks --thesis my_fund

  email -> triage (1) -> if it's a deal with a deck: deck reader (2) -> screener (3)
        -> devil's advocate on Pass/Track (4) -> saved to data/deals/<id>.json

India context (6) and the memo (7) are NOT run here: they cost more and only
make sense for deals a human cares about, so they're buttons in the review app.

Caching: Modules 2-4 results already saved in the deck folder (results.jsonl,
screen_results.jsonl, bull_cases.jsonl, from the evals) are reused instead of
paying for the same answer twice. --offline goes further: keyword triage and
cache only, zero API calls. Anything it couldn't do is written in the record's
notes, so nothing is silently skipped.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from evaluator import store
from evaluator.contracts import BullCase, Category, DealFacts, DealRecord, Email
from evaluator.thesis import Thesis, load_thesis, results_file, strip_thesis_arg, thesis_arg
from evaluator.modules import keyword_triage


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


class Caches:
    def __init__(self, decks: Path, thesis: Thesis):
        from evals.backtest import majority_screen
        self.facts = {r["deck"]: DealFacts.model_validate(r["final"]) for r in _jsonl(decks / "results.jsonl")}
        self.screens = {r["deck"]: majority_screen(r["runs"]) for r in _jsonl(results_file(decks, "screen_results", thesis))}
        self.bulls = {r["deck"]: (BullCase.model_validate(r["bull"]) if r["bull"] else None)
                      for r in _jsonl(results_file(decks, "bull_cases", thesis))}
        self.dates = {r["deck"]: str(r.get("deck_date") or "") or None for r in _jsonl(decks / "labels.jsonl")}


def process_email(email: Email, decks: Path, cache: Caches, offline: bool, thesis: Thesis) -> DealRecord:
    notes = []
    if offline:
        tri = keyword_triage.triage(email)
        notes.append("Triage: keyword baseline (offline mode)")
    else:
        from evaluator.modules import llm_triage
        tri = llm_triage.triage(email)
    rec = DealRecord(id=_slug(f"{email.id}-{email.subject}"), email=email, triage=tri, notes=notes)

    deck = next((a for a in email.attachments if a.lower().endswith(".pdf") and (decks / a).exists()), None)
    if tri.category not in (Category.deal_inbound, Category.warm_intro):
        return rec
    if deck is None:
        rec.notes.append("Deal email without a deck we can open: nothing to read yet")
        return rec
    rec.deck_file, rec.deck_date, rec.thesis_file = deck, cache.dates.get(deck), thesis.path

    from evaluator.modules import deck_reader
    pages = None
    if deck in cache.facts:
        rec.facts = cache.facts[deck]
        rec.notes.append("Deck facts: reused saved result")
    elif offline:
        rec.notes.append("Deck facts: not read (offline and no saved result)")
        return rec
    else:
        rec.facts = deck_reader.read_deck(decks / deck)
    if rec.facts.unreadable:
        rec.notes.append(f"Deck unreadable: {rec.facts.unreadable.reason}")
        return rec

    if deck in cache.screens:
        rec.screen = cache.screens[deck]
        rec.notes.append("Screen: reused saved result")
    elif offline:
        rec.notes.append("Screen: not run (offline and no saved result)")
        return rec
    else:
        from evaluator.modules import screener
        pages = pages or deck_reader.load_pages((decks / deck).read_bytes())
        rec.screen = screener.screen(rec.facts, pages, rec.deck_date, thesis)

    from evaluator.modules import devils_advocate
    go, why = devils_advocate.should_argue(rec.screen)
    if not go:
        rec.notes.append(f"Devil's advocate: skipped ({why})")
    elif deck in cache.bulls:
        rec.bull_case = cache.bulls[deck]
        rec.notes.append("Devil's advocate: reused saved result")
    elif offline:
        rec.notes.append("Devil's advocate: not run (offline and no saved result)")
    else:
        pages = pages or deck_reader.load_pages((decks / deck).read_bytes())
        rec.bull_case = devils_advocate.argue(rec.facts, pages, rec.screen, rec.deck_date, thesis)
    return rec


def main(inbox: str, decks: str, offline: bool, thesis_path: str | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    decks_dir = Path(decks)
    thesis = load_thesis(thesis_path)
    print(f"Thesis: {thesis.label}")
    cache = Caches(decks_dir, thesis)
    emails = [Email(**(r["input"] if "input" in r else r)) for r in _jsonl(Path(inbox))]
    for e in emails:
        old = store.load(_slug(f"{e.id}-{e.subject}"))
        rec = process_email(e, decks_dir, cache, offline, thesis)
        if old:  # keep what a human did, and any context/memo already paid for
            rec.human_verdict, rec.context, rec.memo = old.human_verdict, old.context, old.memo
        store.save(rec)
        v = rec.screen.verdict.value if rec.screen else "-"
        print(f"{e.id:6s} {rec.triage.category.value:18s} {v:6s} {e.subject[:60]}")
    print(f"\nSaved {len(emails)} records to {store.DEALS}. Open the app: streamlit run app.py")


if __name__ == "__main__":
    args = [a for a in strip_thesis_arg(sys.argv[1:]) if not a.startswith("--")]
    if len(args) != 2:
        sys.exit("usage: python -m evaluator.pipeline <inbox.jsonl> <deck folder> [--offline] [--thesis <file>]")
    main(args[0], args[1], "--offline" in sys.argv, thesis_arg())

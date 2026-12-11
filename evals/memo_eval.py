"""Module 7 eval: are the memos any good? Pure code, no API calls.

    python -m evals.memo_eval make     # number check on every saved memo + a rating sheet for you
    python -m evals.memo_eval score    # read your ratings back and print the averages

Two checks:
  1. Automatic: every number in a memo must be in the deck facts / screen / context
     (memo.check_numbers). Pass bar: 0 unverified numbers in >= 90% of memos.
  2. You: rate each memo 1-5 on accurate, cited, useful questions, in memo_ratings.xlsx.
     Pass bar: average >= 4 on each. A memo you'd be embarrassed to forward fails.
"""

from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook

from evaluator import store
from evaluator.modules.memo import check_numbers

SHEET = Path(__file__).resolve().parent / "data" / "memo_ratings.xlsx"
CRITERIA = ["accurate (1-5)", "cited (1-5)", "useful questions (1-5)"]


def make() -> None:
    recs = [r for r in store.load_all() if r.memo]
    if not recs:
        print("No memos yet. Press 'Write memo' on a Meet deal in the app first.")
        return
    clean = 0
    wb = Workbook()
    ws = wb.active
    ws.append(["deal", "company", "unverified numbers", *CRITERIA, "comment"])
    for r in recs:
        sources = [r.facts.model_dump_json() if r.facts else "", r.screen.model_dump_json() if r.screen else "",
                   r.bull_case.model_dump_json() if r.bull_case else "", r.context.model_dump_json() if r.context else ""]
        bad = check_numbers(r.memo, sources)
        clean += not bad
        print(f"{r.id:40s} unverified: {', '.join(bad) or 'none'}")
        ws.append([r.id, r.memo.company, ", ".join(bad)])
    pct = clean / len(recs)
    print(f"\nNumber check: {clean}/{len(recs)} memos clean ({pct:.0%}); bar 90% -> {'PASS' if pct >= 0.9 else 'FAIL'}")
    if SHEET.exists():
        print(f"{SHEET.name} already exists, not overwriting your ratings.")
    else:
        wb.save(SHEET)
        print(f"Rate the memos in {SHEET}, then run: python -m evals.memo_eval score")


def score() -> None:
    ws = load_workbook(SHEET).active
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[0]]
    for i, name in enumerate(CRITERIA, start=3):
        vals = [r[i] for r in rows if isinstance(r[i], (int, float))]
        if vals:
            avg = sum(vals) / len(vals)
            print(f"{name:25s} {avg:.1f} over {len(vals)} memos -> {'PASS' if avg >= 4 else 'FAIL'}")
        else:
            print(f"{name:25s} not rated yet")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    {"make": make, "score": score}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()

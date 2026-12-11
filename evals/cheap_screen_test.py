"""Does a cheaper screener setting give the same verdicts? Compares one setting
against the saved 3x3 screener runs (screen_results.jsonl) and your verdicts.

    set SCREEN_MODE=cheap   (and/or THINKING_LEVEL=low)
    python -m evals.cheap_screen_test evals/data/real_decks

Costs one screener call per deck, three for borderline ones (~₹1 a call).
Writes screen_results.cheap.jsonl; never touches the saved results.
"""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.backtest import majority_screen
from evaluator import llm
from evaluator.contracts import DealFacts
from evaluator.modules import deck_reader, screener


def main(folder: str) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(folder)
    read = lambda p: [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    facts = {r["deck"]: DealFacts.model_validate(r["final"]) for r in read(folder / "results.jsonl")}
    saved = {r["deck"]: majority_screen(r["runs"]) for r in read(folder / "screen_results.jsonl")}
    mine = {r["deck"]: r["verdict"] for r in read(folder / "verdicts.jsonl")} if (folder / "verdicts.jsonl").exists() else {}
    dates = {r["deck"]: str(r.get("deck_date") or "") or None for r in read(folder / "labels.jsonl")}
    decks = [d for d in saved if d in facts]
    setting = {k: os.getenv(k) for k in ("SCREEN_MODE", "THINKING_LEVEL", "CODE_GATE") if os.getenv(k)}
    print(f"Setting: {setting or 'default'}  ({len(decks)} decks)\n")

    before = llm.USAGE["calls"]

    def one(d):
        pages = deck_reader.load_pages((folder / d).read_bytes())
        return screener.screen(facts[d], pages, dates.get(d))
    with ThreadPoolExecutor(5) as pool:
        out = dict(zip(decks, pool.map(one, decks)))

    same = agree_you = 0
    for d in decks:
        n, o = out[d].verdict.value, saved[d].verdict.value
        same += n == o
        agree_you += mine.get(d) == n
        print(f"{d[:40]:40s} saved: {o:5s} new: {n:5s} {'' if n == o else '<- changed'}")
    print(f"\nSame verdict as the saved full runs: {same}/{len(decks)}")
    if mine:
        print(f"Agreement with your verdicts: {agree_you}/{len(decks)} (full runs: "
              f"{sum(mine.get(d) == saved[d].verdict.value for d in decks)}/{len(decks)})")
    print(f"Calls: {llm.USAGE['calls'] - before} for {len(decks)} decks (full runs use {3 * len(decks)})")
    (folder / "screen_results.cheap.jsonl").write_text("\n".join(
        json.dumps({"deck": d, "setting": setting, "runs": [out[d].model_dump(mode="json")]}, ensure_ascii=False)
        for d in decks) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "evals/data/real_decks")

"""Eval for Module 2 (deck reader).

Usage:
    python -m evals.deck_eval evals/data/decks

The folder needs the PDFs plus labels.jsonl, one line per deck:
    {"deck": "x.pdf", "expected": {"company": ["x"], "round_size_inr_cr": 6.0, "growth": null, ...}}
    {"deck": "broken.pdf", "expected": "unreadable"}
Expected values: a number (matched within 5%), true/false, null (= NOT in the
deck), or for text fields a list of acceptable words (any one must appear).

For every field the result is one of:
  correct        matches the label (including null when the label is null)
  missed         label has a value, reader said null (costly but honest)
  wrong          both have a value and they differ
  hallucinated   label says NOT in the deck, reader gave a value (the worst)

It scores the model twice: RAW (straight from Gemini) and FINAL (after the
code grounding guard drops values whose quote isn't in the deck), so you can
see how much the guard itself is worth.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evaluator import llm
from evaluator.contracts import DealFacts
from evaluator.modules import deck_reader

BARS = {"field_accuracy": 0.85, "hallucination_rate": 0.02}  # hallucination: at most this
TOLERANCE = 0.05


def _stem(s: str) -> str:
    """'Payments' and 'payment gateway' should match: lowercase, drop a plural s."""
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in s.lower().split())


def judge(expected, got) -> str:
    if expected is None:
        return "correct" if got is None else "hallucinated"
    if got is None:
        return "missed"
    if isinstance(expected, bool):
        ok = got is expected
    elif isinstance(expected, (int, float)):
        ok = isinstance(got, (int, float)) and abs(got - expected) <= TOLERANCE * abs(expected)
    else:  # list of acceptable words: any one must appear (plural/singular ignored)
        ok = any(_stem(w) in _stem(str(got)) for w in expected)
    return "correct" if ok else "wrong"


def score(facts: DealFacts, expected: dict) -> dict[str, tuple[str, object]]:
    return {f: (judge(exp, getattr(facts, f).value), getattr(facts, f).value)
            for f, exp in expected.items()}


def run_one(folder: Path, row: dict):
    path = folder / row["deck"]
    if row["expected"] == "unreadable":
        return row, None, deck_reader.read_deck(path)
    pdf = path.read_bytes()
    pages = deck_reader.load_pages(pdf)
    try:
        raw = deck_reader.extract(pdf, pages)
    except Exception as e:  # same fallback as read_deck
        failed = deck_reader._empty(f"Model call failed ({type(e).__name__})")
        return row, failed, failed
    return row, raw, deck_reader.verify(raw, pages)


def main(folder: str) -> bool:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles choke on ₹ otherwise
    folder = Path(folder)
    rows = [json.loads(l) for l in (folder / "labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda r: run_one(folder, r), rows))

    # Keep every answer so you can open the deck next to what the reader said.
    lines = [json.dumps({"deck": r["deck"], "final": f.model_dump(mode="json")}, ensure_ascii=False)
             for r, _, f in results]
    (folder / "results.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    totals = {"raw": Counter(), "final": Counter()}
    unreadable_ok = True
    print(f"\n== deck_reader on {folder} ({len(rows)} decks) ==")
    for row, raw, final in results:
        name = row["deck"]
        if row["expected"] == "unreadable":
            ok = final.unreadable is not None
            unreadable_ok &= ok
            print(f"\n{name}: expected unreadable -> {'OK' if ok else 'FAIL'}"
                  f" ({final.unreadable.reason if final.unreadable else 'model guessed instead'})")
            continue
        s_raw, s_final = score(raw, row["expected"]), score(final, row["expected"])
        totals["raw"].update(v for v, _ in s_raw.values())
        totals["final"].update(v for v, _ in s_final.values())
        n_ok = sum(v == "correct" for v, _ in s_final.values())
        flags = []
        if not final.grounding_checked:
            flags.append("NOT grounding-checked (no text layer)")
        if final.unchecked_fields:
            flags.append(f"not checkable (image page): {', '.join(final.unchecked_fields)}")
        if final.unverified_fields:
            flags.append(f"guard dropped: {', '.join(final.unverified_fields)}")
        if final.unreadable:
            flags.append(f"unreadable: {final.unreadable.reason}")
        print(f"\n{name}: {n_ok}/{len(s_final)} fields correct" + (f"  [{'; '.join(flags)}]" if flags else ""))
        for f, (verdict, got) in s_final.items():
            if verdict != "correct":
                print(f"   {verdict:12s} {f}: expected {row['expected'][f]!r}, got {got!r}")

    print("\n" + "-" * 60)
    report = {}
    for stage in ("raw", "final"):
        c = totals[stage]
        n = sum(c.values())
        report[stage] = {"field_accuracy": c["correct"] / n, "hallucination_rate": c["hallucinated"] / n}
        print(f"{stage.upper():6s} accuracy {c['correct'] / n:6.1%}   hallucinated {c['hallucinated']}"
              f"   wrong {c['wrong']}   missed {c['missed']}   (of {n} fields)")
    fin = report["final"]
    print(f"\nfield_accuracy        {fin['field_accuracy']:6.1%}  "
          f"{'PASS' if fin['field_accuracy'] >= BARS['field_accuracy'] else 'FAIL'} (bar {BARS['field_accuracy']:.0%})")
    print(f"hallucination_rate    {fin['hallucination_rate']:6.1%}  "
          f"{'PASS' if fin['hallucination_rate'] <= BARS['hallucination_rate'] else 'FAIL'} (max {BARS['hallucination_rate']:.0%})")
    print(f"unreadable handled    {'PASS' if unreadable_ok else 'FAIL'}")
    u = dict(llm.USAGE)
    print(f"API usage             {u}")
    passed = (fin["field_accuracy"] >= BARS["field_accuracy"]
              and fin["hallucination_rate"] <= BARS["hallucination_rate"] and unreadable_ok)
    print(f"\nRESULT: {'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m evals.deck_eval <folder with PDFs + labels.jsonl>")
    sys.exit(0 if main(sys.argv[1]) else 1)

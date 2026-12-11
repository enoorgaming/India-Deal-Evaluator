"""Generic eval runner: score any module against a labelled JSONL file.

Each line of the file is {"input": {...}, "expected": "<label>"}.
Usage:
    python -m evals.runner triage evals/data/triage_smoke.jsonl      (keyword baseline)
    python -m evals.runner triage_llm evals/data/triage_100.jsonl    (Module 1, Gemini)

It reports overall accuracy, recall per label (how many of each true label we
caught), the "needs human" rate, and every miss. It exits non-zero if the module
falls below its pass bar, so a failing module can't quietly move forward.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evaluator.contracts import Email
from evaluator import decision, llm
from evaluator.modules import jev_triage, keyword_triage, llm_triage

# name -> (input contract, function, field to compare, pass bars)
MODULES = {
    "triage": (
        Email,
        keyword_triage.triage,
        "category",
        # Missing a real deal costs more than misfiling a newsletter, so deal
        # recall gets its own, stricter bar.
        {"accuracy": 0.90, "recall:deal_inbound": 0.95},
    ),
    # Module 1: same contract, same bars, but an LLM instead of keywords.
    "triage_llm": (
        Email,
        llm_triage.triage,
        "category",
        {"accuracy": 0.90, "recall:deal_inbound": 0.95},
    ),
    # Module 1b: same again, with Jev (a decision model) instead of an LLM.
    "triage_jev": (
        Email,
        jev_triage.triage,
        "category",
        {"accuracy": 0.90, "recall:deal_inbound": 0.95},
    ),
}

# Where each module's API usage is counted, for the cost line in the report.
USAGE = {"triage_llm": llm.USAGE, "triage_jev": decision.USAGE}

WORKERS = 5  # LLM calls are slow, so run a few at once


def run(module: str, data_path: str) -> bool:
    contract, fn, field, bars = MODULES[module]
    rows = [json.loads(l) for l in Path(data_path).read_text(encoding="utf-8").splitlines() if l.strip()]

    correct, needs_human = 0, 0
    per_label: dict[str, Counter] = defaultdict(Counter)
    misses = []
    started = time.time()
    with ThreadPoolExecutor(WORKERS) as pool:
        outs = list(pool.map(lambda r: fn(contract(**r["input"])), rows))
    for row, out in zip(rows, outs):
        got = getattr(out, field)
        got = got.value if hasattr(got, "value") else got
        exp = row["expected"]
        per_label[exp]["total"] += 1
        needs_human += bool(getattr(out, "needs_human", False))
        if got == exp:
            correct += 1
            per_label[exp]["hit"] += 1
        else:
            misses.append((row["input"].get("id", "?"), exp, got, getattr(out, "reason", "")))

    scores = {"accuracy": correct / len(rows)}
    for label, c in per_label.items():
        scores[f"recall:{label}"] = c["hit"] / c["total"]

    print(f"\n== {module} on {data_path} ({len(rows)} examples) ==")
    for k, v in sorted(scores.items()):
        bar = bars.get(k)
        flag = "" if bar is None else ("  PASS" if v >= bar else f"  FAIL (bar {bar:.0%})")
        print(f"{k:28s} {v:6.1%}{flag}")
    print(f"{'needs_human rate':28s} {needs_human / len(rows):6.1%}")
    print(f"{'wall time':28s} {time.time() - started:6.1f}s ({WORKERS} in parallel)")
    if module in USAGE:
        u = dict(USAGE[module])
        print(f"{'API usage':28s} {u}")
        print(f"{'  input tokens per email':28s} {u.get('input_tokens', 0) / len(rows):6.0f}")
    if misses:
        print("\nMisses:")
        for i, exp, got, why in misses:
            print(f"  {i}: expected {exp}, got {got} ({why})")

    passed = all(scores.get(k, 0) >= b for k, b in bars.items())
    print(f"\nRESULT: {'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in MODULES:
        sys.exit(f"usage: python -m evals.runner {{{','.join(MODULES)}}} <data.jsonl>")
    # Optional engines: skip cleanly (exit 0) when their key isn't set, instead of
    # scoring 100 fallback answers and calling that a result.
    if sys.argv[1] == "triage_jev" and not decision.has_key():
        print("SKIPPED triage_jev: AIMLAPI_KEY not set in .env (Jev is optional).")
        sys.exit(0)
    sys.exit(0 if run(sys.argv[1], sys.argv[2]) else 1)

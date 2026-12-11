"""How much has the Gemini API cost? Reads logs/usage.jsonl (written by llm.py).

    python -m evaluator.cost            # by command you ran, plus total
    python -m evaluator.cost --days     # by day
    python -m evaluator.cost --budget   # spend vs the BUDGET_INR cap in .env

Rows marked "estimated" were added by hand for runs made before logging existed.
These are ESTIMATES from token counts at list prices. The real bill is in Google
AI Studio (aistudio.google.com, Usage / Billing) or Google Cloud Billing. If your
key is on the free tier, you pay nothing within its limits.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict

from evaluator.llm import USAGE_LOG, USD_TO_INR, budget_inr, budget_since, spent_inr


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if "--budget" in sys.argv:
        spent, cap = spent_inr(), budget_inr()
        print(f"Since {budget_since()}: ₹{spent:.1f} spent of ₹{cap:.0f} cap, ₹{cap - spent:.1f} left (estimates at list prices).")
        return
    if not USAGE_LOG.exists():
        sys.exit("No usage logged yet.")
    rows = [json.loads(l) for l in USAGE_LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_day = "--days" in sys.argv
    groups: dict[str, list] = defaultdict(lambda: [0, 0, 0, 0.0, False])  # calls, in, out, usd, estimated
    for r in rows:
        key = r["time"][:10] if by_day else (r.get("label") or f'{r["run"]}  {r["cmd"]}')
        g = groups[key]
        g[0] += r.get("calls", 1)
        g[1] += r["input_tokens"]
        g[2] += r["output_tokens"]
        g[3] += r["usd"] or 0
        g[4] |= bool(r.get("estimated"))
    print(f"{'':72s} {'calls':>6s} {'in tok':>9s} {'out tok':>9s} {'₹':>8s}")
    tot = [0, 0, 0, 0.0]
    for k, (c, i, o, usd, est) in groups.items():
        print(f"{(k + (' (estimated)' if est else ''))[:72]:72s} {c:6d} {i:9,d} {o:9,d} {usd * USD_TO_INR:8.1f}")
        tot = [tot[0] + c, tot[1] + i, tot[2] + o, tot[3] + usd]
    print("-" * 108)
    print(f"{'TOTAL':72s} {tot[0]:6d} {tot[1]:9,d} {tot[2]:9,d} {tot[3] * USD_TO_INR:8.1f}")
    print(f"\n(${tot[3]:.2f} at ₹{USD_TO_INR:g}/$. List prices; check AI Studio for the real bill.)")


if __name__ == "__main__":
    main()

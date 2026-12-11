"""Module 6: India context. The project's real AGENT.

Given a deal's facts and an as-of date, it decides for itself which searches to
run and which sums to do, to produce:
  - 3 to 5 Indian comparable companies and how they did (as of the date),
  - a bottom-up India market size (units x price x frequency), compared with
    the deck's own market claim,
  - flags, e.g. "TAM claim is 10x the bottom-up estimate".

Two modes:
  live      today's view, for a deal in the inbox now.
  backtest  for an old deck. Searches are told to use only sources from before
            the as-of date, AND code drops every comp whose source is dated after
            it (or has no date). Telling a model "don't peek" isn't a guarantee;
            a filter in code is. This is the leakage guardrail.

Blind mode: the company's own name is hidden, so the agent researches the
market, not this company's later headlines.

Cost note: one run is several Gemini calls (each web search is one), roughly
₹30 (measured: 18 calls on Meesho, 2026-12-08). It only runs when you press the button in the review app, or before a memo.
"""

from __future__ import annotations

import ast
import operator
from datetime import date

from pydantic import BaseModel, Field

from evaluator import llm
from evaluator.contracts import Comparable, DealFacts, IndiaContext
from evaluator.modules.screener import _blind

MAX_STEPS = 8
TAM_FLAG_RATIO = 3.0  # deck's market claim more than 3x our bottom-up = flag


# ---------- tools the agent can call (plain Python) ----------

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def calculate(expression: str) -> str:
    """Safe arithmetic: numbers and + - * / ** ( ) only. No code runs."""
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("only numbers and + - * / ** ( ) are allowed")
    value = ev(ast.parse(expression.replace(",", "").replace("_", ""), mode="eval").body)
    return f"{expression} = {value:,.2f}"


def make_tools(mode: str, as_of: date) -> list[llm.Tool]:
    before = as_of.isoformat() if mode == "backtest" else None
    return [
        llm.Tool(name="web_search",
                 description="Search the web. Use for Indian comparable companies, their funding and outcomes, "
                             "and inputs for market sizing (number of customers, prices, frequency).",
                 params={"query": "what to search for"},
                 fn=lambda query: llm.web_search(query, before=before)),
        llm.Tool(name="calculate",
                 description="Do arithmetic exactly, e.g. '6.3e7 * 0.2 * 12000 / 1e7' for a market size in crore.",
                 params={"expression": "an arithmetic expression"},
                 fn=lambda expression: calculate(expression)),
    ]


# ---------- the agent ----------

AGENT_SYSTEM = """You are an analyst at an Indian seed fund adding India context to a deal.
Today's date for this task is {as_of}. Treat that as now: nothing after it exists.

Do three things, using the tools:
1. Find 3 to 5 INDIAN comparable companies (same customer, model or market) and
   how each had done by {as_of}: funding, scale, shut down, acquired. Do NOT
   research the company in the deck itself.
2. Build a bottom-up India market size: number of target customers x price x
   purchases per year. Use web_search for each input and calculate for the
   arithmetic. Convert to ₹ crore (1 crore = 10,000,000).
3. Find the deck's own market-size claim (TAM) if it has one, in ₹ crore.

Every comp needs a source URL and that source's publication date. If you can't
verify something, say so instead of guessing. When done, write up what you found.
"""

STRUCT_SYSTEM = """Turn the analyst's notes into the requested JSON. Use only what the notes
say. A comp without a source URL is left out. Dates as YYYY-MM-DD (use the 1st of
the month or year if only that is known). Numbers in ₹ crore."""


class _Structured(BaseModel):
    comps: list[Comparable]
    bottom_up_market_inr_cr: float | None = None
    bottom_up_working: str = Field("", description="The arithmetic, in words and numbers")
    deck_market_claim_inr_cr: float | None = None
    flags: list[str] = Field(default_factory=list)


def guard(ans: _Structured, as_of: date, mode: str) -> tuple[list[Comparable], list[str], list[str]]:
    """Code checks, no model involved. Returns (comps kept, dropped for leakage, extra flags)."""
    kept, dropped, flags = [], [], []
    for c in ans.comps:
        if not c.source.startswith("http"):
            dropped.append(f"{c.name}: no source link")
        elif mode == "backtest" and (c.source_date is None or c.source_date > as_of):
            dropped.append(f"{c.name}: source dated {c.source_date or 'unknown'}, after/unknown vs {as_of}")
        else:
            kept.append(c)
    if len(kept) < 3:
        flags.append(f"Only {len(kept)} verifiable comps; treat the comparison as thin")
    bu, claim = ans.bottom_up_market_inr_cr, ans.deck_market_claim_inr_cr
    if bu and claim and bu > 0 and claim / bu >= TAM_FLAG_RATIO:
        flags.append(f"Deck's market claim (₹{claim:,.0f} cr) is {claim / bu:.0f}x our bottom-up estimate (₹{bu:,.0f} cr)")
    return kept, dropped, flags


def build_context(facts: DealFacts, pages: list[str], as_of: date, mode: str = "live") -> IndiaContext:
    assert mode in ("live", "backtest")
    names = [facts.company.value or ""]
    facts_json = _blind(facts.model_dump_json(exclude={"unreadable"}), names)
    deck_text = _blind("\n\n".join(f"=== Page {i} ===\n{t}" for i, t in enumerate(pages, 1)), names)
    prompt = f"The deal's facts:\n{facts_json}\n\nThe deck:\n{deck_text}"
    try:
        notes, trace = llm.run_agent(AGENT_SYSTEM.format(as_of=as_of.isoformat()), prompt,
                                     make_tools(mode, as_of), max_steps=MAX_STEPS)
        ans = llm.ask_json(STRUCT_SYSTEM, f"Analyst's notes:\n{notes}", _Structured)
    except Exception as e:  # fallback: say we couldn't, never invent context
        return IndiaContext(comps=[], flags=[f"India context failed ({type(e).__name__}); needs a human"],
                            as_of=as_of, mode=mode)
    kept, dropped, extra = guard(ans, as_of, mode)
    return IndiaContext(comps=kept, bottom_up_market_inr_cr=ans.bottom_up_market_inr_cr,
                        bottom_up_working=ans.bottom_up_working,
                        deck_market_claim_inr_cr=ans.deck_market_claim_inr_cr,
                        flags=ans.flags + extra, as_of=as_of, mode=mode,
                        dropped_for_leakage=dropped, tool_calls=trace)

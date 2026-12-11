"""The one place in the project that talks to an LLM.

Why a wrapper?
  Every module (triage, deck reader, screener, ...) calls `ask_json()` below and
  never imports a provider SDK itself. So switching from Gemini to Claude or
  OpenAI later means editing THIS file only; no module changes, and the evals
  tell us whether the new provider is better or worse. It is the same idea as
  the contracts in contracts.py, applied to the model call.

What it does:
  You give it a system prompt, a user prompt and a Pydantic class (a contract).
  It asks the model to answer in JSON matching that class, then validates the
  answer with Pydantic. A bad shape raises an error here, at the boundary,
  instead of breaking a module further down.

Settings come from the .env file in the project root:
  GEMINI_API_KEY   your key (never commit it; .env is in .gitignore)
  GEMINI_MODEL     optional, defaults to DEFAULT_MODEL below

Check your key works:
  python -m evaluator.llm
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from datetime import datetime
from collections import Counter
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DEFAULT_MODEL = "gemini-3.8-flash"  # newest Flash on this key as of 2026-12-07

T = TypeVar("T", bound=BaseModel)

# Cost tracking. Every call is appended to logs/usage.jsonl; see evaluator/cost.py.
# Prices are USD per 1M tokens (input, output incl. thinking), standard paid tier.
# Gemini 3.8 Flash intro prices run to 31 Dec 2026; Google says they double on 1 Jan 2027.
PRICES_USD_PER_M = {"gemini-3.8-flash": (0.75, 3.75)}
USD_TO_INR = 95.0  # approximate, Dec 2026
USAGE_LOG = Path(__file__).resolve().parent.parent / "logs" / "usage.jsonl"
RUN_ID = datetime.now().strftime("%Y-%m-%d %H:%M:%S")  # one id per command you run
RUN_CMD = " ".join(Path(a).name if i == 0 else a for i, a in enumerate(sys.argv))[:200]
_log_lock = threading.Lock()


SEARCH_USD = 0.014  # assumed charge per grounded Google Search call (~₹1.3); check AI Studio billing


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    # A model without a listed price (e.g. a Flash-Lite you switched on) is costed
    # at the most expensive listed price: the budget guard should over-count, never under-count.
    price = PRICES_USD_PER_M.get(model) or max(PRICES_USD_PER_M.values(), key=lambda p: p[1])
    return (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000


def _log_call(model: str, input_tokens: int, output_tokens: int, extra_usd: float = 0.0) -> None:
    row = {"time": datetime.now().isoformat(timespec="seconds"), "run": RUN_ID, "cmd": RUN_CMD,
           "model": model, "input_tokens": input_tokens, "output_tokens": output_tokens,
           "usd": cost_usd(model, input_tokens, output_tokens) + extra_usd}
    with _log_lock:
        USAGE_LOG.parent.mkdir(exist_ok=True)
        with USAGE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")


# ---------------------------------------------------------------- budget guard
#
# Before EVERY call: (spent since BUDGET_SINCE, from logs/usage.jsonl) + (calls
# already in flight) + (this call's estimated cost) must stay under BUDGET_INR,
# or the call is refused. Set both in .env:
#   BUDGET_INR=120                      the cap in rupees
#   BUDGET_SINCE=2026-12-08T16:30:00    count spend from this moment (the default)
# The estimate is deliberately pessimistic, so the cap stops a little early
# rather than a little late. See where you stand: python -m evaluator.cost --budget

EST_OUTPUT_TOKENS = 4000   # answer + thinking, assumed per call
EST_PDF_TOKENS = 25000     # assumed per PDF sent as pages


class BudgetExceeded(BaseException):
    """Stops the whole run. It's a BaseException on purpose: modules catch normal
    exceptions and fall back ("needs human"), which would quietly fill the results
    with fallbacks once the money ran out. This one goes straight to the top."""


def budget_inr() -> float:
    return float(os.getenv("BUDGET_INR", "").strip() or 120)


def budget_since() -> str:
    return os.getenv("BUDGET_SINCE", "").strip() or "2026-12-08T16:30:00"


def spent_inr(since: str | None = None) -> float:
    since = since or budget_since()
    if not USAGE_LOG.exists():
        return 0.0
    total = 0.0
    for line in USAGE_LOG.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r["time"] >= since:
                total += r.get("usd") or cost_usd(r.get("model", ""), r["input_tokens"], r["output_tokens"])
    return total * USD_TO_INR


def _approx_tokens(x) -> int:
    if x is None:
        return 0
    if isinstance(x, str):
        return len(x) // 3 + 1  # ~4 chars a token in English; 3 to be safe
    if isinstance(x, (list, tuple)):
        return sum(_approx_tokens(i) for i in x)
    if getattr(x, "inline_data", None) is not None:
        return EST_PDF_TOKENS
    if getattr(x, "parts", None) is not None:
        return _approx_tokens(x.parts)
    if getattr(x, "function_response", None) is not None:
        return _approx_tokens(str(x.function_response.response))
    if getattr(x, "text", None):
        return _approx_tokens(x.text)
    return 200


_reserved_inr = 0.0
_budget_lock = threading.Lock()


def _reserve(model: str, contents, config, extra_usd: float) -> float:
    global _reserved_inr
    est = (cost_usd(model, _approx_tokens(contents) + _approx_tokens(getattr(config, "system_instruction", None)),
                    EST_OUTPUT_TOKENS) + extra_usd) * USD_TO_INR
    with _budget_lock:
        spent, cap = spent_inr(), budget_inr()
        if spent + _reserved_inr + est > cap:
            raise BudgetExceeded(
                f"Budget guard: ₹{spent:.1f} spent since {budget_since()}, this call would add about ₹{est:.1f}, "
                f"cap is ₹{cap:.0f} (BUDGET_INR in .env). Nothing was sent to Gemini.")
        _reserved_inr += est
    return est


def _release(est: float) -> None:
    global _reserved_inr
    with _budget_lock:
        _reserved_inr = max(0.0, _reserved_inr - est)

_client = None
USAGE: Counter = Counter()  # calls, input_tokens, output_tokens: read by the eval runner
_usage_lock = threading.Lock()
_client_lock = threading.Lock()  # evals call us from several threads at once


def _gemini_client():
    global _client
    with _client_lock:  # without this, parallel first calls each build a client and close each other's
        if _client is None:
            _client = _make_client()
    return _client


def _make_client():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Copy .env.example to .env and paste your key after the = sign."
        )
    from google import genai  # imported here so modules without an LLM still run without the SDK

    return genai.Client(api_key=key)


def model_name() -> str:
    return os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL


def ask_json(system: str, prompt: str, schema: type[T], temperature: float = 0.0,
             pdf: bytes | None = None, model: str | None = None) -> T:
    """Ask the model for an answer shaped like `schema` and return it validated.

    `pdf`: optional PDF bytes sent alongside the prompt. Gemini reads the pages
    as images too, so it can read scanned decks that have no text layer.
    `model`: use a different model for this call (e.g. a cheaper one); default model_name().
    """
    from google.genai import errors, types

    contents = [prompt] if pdf is None else [
        types.Part.from_bytes(data=pdf, mime_type="application/pdf"), prompt
    ]

    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=temperature,
        response_mime_type="application/json",
        response_schema=schema,
    )
    return schema.model_validate_json(_generate(contents, config, model=model).text)


def _thinking(config) -> None:
    """THINKING_LEVEL in .env (minimal/low/medium/high) caps how long the model
    thinks. Thinking is billed as output, so lower = cheaper. Unset = model default."""
    level = os.getenv("THINKING_LEVEL", "").strip().upper()
    if level and getattr(config, "thinking_config", None) is None:
        from google.genai import types
        config.thinking_config = types.ThinkingConfig(thinking_level=level)


def _generate(contents, config, model: str | None = None, extra_usd: float = 0.0):
    """One Gemini call with the budget check, retries and cost logging. Every function here uses it."""
    from google.genai import errors

    model = model or model_name()
    _thinking(config)
    est = _reserve(model, contents, config, extra_usd)  # raises BudgetExceeded before anything is sent
    try:
        # Retry briefly on rate limits (429) and overloaded servers (5xx). Anything
        # else, or a 4th failure, is raised so the calling module can fall back.
        for attempt in range(4):
            try:
                resp = _gemini_client().models.generate_content(model=model, contents=contents, config=config)
                um = resp.usage_metadata
                tin = (um.prompt_token_count or 0) if um else 0
                tout = ((um.candidates_token_count or 0) + (um.thoughts_token_count or 0)) if um else 0  # thinking is billed as output
                with _usage_lock:
                    USAGE["calls"] += 1
                    USAGE["input_tokens"] += tin
                    USAGE["output_tokens"] += tout
                _log_call(model, tin, tout, extra_usd)
                return resp
            except errors.APIError as e:
                code = getattr(e, "code", 0) or 0
                if attempt == 3 or not (code == 429 or code >= 500):
                    raise
                time.sleep(2 ** attempt * 5)
        raise AssertionError("unreachable")
    finally:
        _release(est)


# ---------------------------------------------------------------- agents
#
# An AGENT is a model in a loop: it decides which tool to call, we run the tool
# in Python and hand back the result, and it decides what to do next, until it
# answers or runs out of steps. Modules 1-4 are workflows (fixed steps we wrote);
# Module 6 is an agent (the model picks the steps). The loop is written out
# below instead of hidden in the SDK, so every tool call is visible and logged.

class Tool(BaseModel):
    name: str
    description: str
    params: dict[str, str]  # parameter name -> description (all strings, all required)
    fn: object  # the Python function to run: fn(**params) -> str

    model_config = {"arbitrary_types_allowed": True}


def run_agent(system: str, prompt: str, tools: list[Tool], max_steps: int = 8) -> tuple[str, list[str]]:
    """Run the tool loop. Returns (the model's final text, a trace of every tool call)."""
    from google.genai import types

    decls = [types.FunctionDeclaration(
        name=t.name, description=t.description,
        parameters=types.Schema(type=types.Type.OBJECT,
                                properties={k: types.Schema(type=types.Type.STRING, description=v)
                                            for k, v in t.params.items()},
                                required=list(t.params)))
        for t in tools]
    by_name = {t.name: t for t in tools}
    config = types.GenerateContentConfig(
        system_instruction=system, temperature=0.0,
        tools=[types.Tool(function_declarations=decls)],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),  # we run the loop ourselves
    )
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]
    trace: list[str] = []
    for _ in range(max_steps):
        resp = _generate(contents, config)
        calls = resp.function_calls or []
        if not calls:
            return resp.text or "", trace
        contents.append(resp.candidates[0].content)  # keep the model's turn (incl. its thought signatures)
        parts = []
        for fc in calls:
            args = dict(fc.args or {})
            tool = by_name.get(fc.name)
            try:
                result = str(tool.fn(**args)) if tool else f"Unknown tool {fc.name}"
            except Exception as e:  # a failing tool is reported to the model, not fatal
                result = f"Tool error: {type(e).__name__}: {e}"
            trace.append(f"{fc.name}({', '.join(f'{k}={v!r}' for k, v in args.items())})")
            parts.append(types.Part.from_function_response(name=fc.name, response={"result": result[:6000]}))
        contents.append(types.Content(role="user", parts=parts))
    # Out of steps: ask for a final answer with no more tools.
    contents.append(types.Content(role="user", parts=[types.Part.from_text(
        text="You are out of tool calls. Write your final answer now from what you found.")]))
    final = _generate(contents, types.GenerateContentConfig(system_instruction=system, temperature=0.0))
    trace.append("(step limit reached)")
    return final.text or "", trace


def web_search(query: str, before: str | None = None) -> str:
    """Google Search through Gemini's built-in search tool. Returns findings + source links.

    `before` (YYYY-MM-DD): backtest mode. The search is asked to use only sources
    published before that date; Module 6 then also drops any comp whose source is
    dated later, in code, because an instruction alone isn't a guarantee.
    """
    from google.genai import types

    ask = query
    if before:
        ask += (f"\n\nUse ONLY sources published before {before}. Describe things as they stood"
                f" on {before}; ignore anything that happened later. Give each source's publication date.")
    else:
        ask += "\n\nGive each source's publication date."
    resp = _generate(ask, types.GenerateContentConfig(
        temperature=0.0, tools=[types.Tool(google_search=types.GoogleSearch())]), extra_usd=SEARCH_USD)
    sources = []
    try:
        for ch in resp.candidates[0].grounding_metadata.grounding_chunks or []:
            if ch.web:
                sources.append(f"{ch.web.title}: {ch.web.uri}")
    except (AttributeError, IndexError, TypeError):
        pass
    return (resp.text or "") + ("\n\nSOURCES:\n" + "\n".join(sources) if sources else "")


if __name__ == "__main__":
    # Key check: list the Flash models this key can use, then make one tiny call.
    client = _gemini_client()
    names = [m.name.removeprefix("models/") for m in client.models.list() if "flash" in m.name]
    print("Flash models available to your key:")
    for n in sorted(names):
        print("  ", n)

    class Ping(BaseModel):
        ok: bool
        message: str

    print(f"\nTest call to {model_name()} ...")
    print(ask_json("You are a test.", "Reply ok=true and a five-word greeting.", Ping))

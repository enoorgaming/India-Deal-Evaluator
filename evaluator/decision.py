"""The one place in the project that calls a DECISION model (Jev, via AI/ML API).

LLM vs decision model, in plain words:
  - An LLM (Gemini, Claude) is "System 2": it reads, reasons and WRITES text.
    Flexible, can explain itself, but slower and costs more per call.
  - A decision model like Jev is "System 1": it reads, then PICKS from options
    you give it and returns a probability for each. It never writes prose, so
    it can't hallucinate a category that doesn't exist, and it is fast and cheap.
    The catch: it can't explain why, and it only answers the question you shape.

Same design as evaluator/llm.py: modules call `choose()` and never touch the
HTTP API themselves, so the provider can change without touching a module.

Settings (.env):
  AIMLAPI_KEY   key from aimlapi.com (never commit it; .env is in .gitignore)
  JEV_MODEL     optional, defaults to DEFAULT_MODEL

Docs: https://docs.aimlapi.com/api-references/decision-models/typesafe/jev
"""

from __future__ import annotations

import os
import threading
import time
from collections import Counter
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

URL = "https://api.aimlapi.com/v1/decisions"
DEFAULT_MODEL = "typesafe/jev"  # floating alias; resolves to the newest Jev

USAGE: Counter = Counter()  # calls, input_tokens, usd: read by the eval runner
_usage_lock = threading.Lock()


class Choice(BaseModel):
    choice: str
    confidence: float
    probabilities: dict[str, float]


def has_key() -> bool:
    """Jev is optional: callers check this and skip it when no key is set."""
    return bool(os.getenv("AIMLAPI_KEY", "").strip())


def _key() -> str:
    key = os.getenv("AIMLAPI_KEY", "").strip()
    if not key:
        raise RuntimeError("AIMLAPI_KEY is missing. Add it to .env (see .env.example).")
    return key


def choose(state: str, instructions: str, criteria: dict[str, str | None]) -> Choice:
    """Ask Jev to pick exactly one key from `criteria` for the text in `state`."""
    body = {
        "model": os.getenv("JEV_MODEL", "").strip() or DEFAULT_MODEL,
        "state": state,
        "questions": {
            "q": {"type": "choice", "instructions": instructions, "criteria": criteria}
        },
    }
    headers = {"Authorization": f"Bearer {_key()}"}
    for attempt in range(4):
        r = httpx.post(URL, json=body, headers=headers, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            if attempt < 3:
                time.sleep(2 ** attempt * 5)
                continue
        r.raise_for_status()
        break
    data = r.json()
    ans = Choice.model_validate(data["answers"]["q"])
    if ans.choice not in criteria:  # contract check at the boundary
        raise ValueError(f"Jev returned unknown option {ans.choice!r}")
    with _usage_lock:
        USAGE["calls"] += 1
        USAGE["input_tokens"] += data.get("usage", {}).get("input_tokens", 0)
        USAGE["usd"] += (data.get("meta", {}).get("usage", {}) or {}).get("usd_spent", 0) or 0
    return ans


if __name__ == "__main__":
    print(choose(
        "Hi, we are raising a pre-seed round for our fintech startup. Deck attached.",
        "Which kind of email is this?",
        {"pitch": "a founder pitching their startup", "spam": None},
    ))
    print(dict(USAGE))

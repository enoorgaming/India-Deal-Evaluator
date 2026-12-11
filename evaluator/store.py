"""Where the pipeline and the app keep their state: plain JSON files you can open.

  data/deals/<id>.json    one DealRecord per email
  data/overrides.jsonl    every time a human disagreed with the screener (future eval data)

JSON files instead of a database: easy to read, easy to diff, plenty for one person.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from evaluator.contracts import DealRecord, Override, Verdict

DATA = Path(__file__).resolve().parent.parent / "data"
DEALS = DATA / "deals"
OVERRIDES = DATA / "overrides.jsonl"


def save(rec: DealRecord) -> None:
    DEALS.mkdir(parents=True, exist_ok=True)
    (DEALS / f"{rec.id}.json").write_text(rec.model_dump_json(indent=2), encoding="utf-8")


def load(deal_id: str) -> DealRecord | None:
    p = DEALS / f"{deal_id}.json"
    return DealRecord.model_validate_json(p.read_text(encoding="utf-8")) if p.exists() else None


def load_all() -> list[DealRecord]:
    if not DEALS.exists():
        return []
    return sorted((DealRecord.model_validate_json(p.read_text(encoding="utf-8")) for p in DEALS.glob("*.json")),
                  key=lambda r: r.email.id)


def record_decision(rec: DealRecord, verdict: Verdict, reason: str) -> bool:
    """Save the human's call. Returns True if it overrides the screener (and logs it)."""
    rec.human_verdict = verdict
    save(rec)
    if rec.screen and rec.screen.verdict != verdict:
        o = Override(deal_id=rec.id, screener_verdict=rec.screen.verdict, human_verdict=verdict,
                     reason=reason, at=datetime.now().isoformat(timespec="seconds"))
        DATA.mkdir(exist_ok=True)
        with OVERRIDES.open("a", encoding="utf-8") as f:
            f.write(o.model_dump_json() + "\n")
        return True
    return False

"""Contracts: the fixed input and output shapes every module agrees on.

Modules never pass free text to each other, only these objects. That gives us:
  1. Validation: if an LLM returns a bad shape, Pydantic raises an error at the
     boundary instead of the bug surfacing three modules later.
  2. Swappability: we can rewrite a module (keyword rules -> Claude -> a better
     prompt) and nothing downstream changes, as long as the contract holds.
  3. Evals: a labelled example is just an input contract plus an expected output.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


# ---------- shared pieces ----------

class Cited(BaseModel, Generic[T]):
    """A value plus where it came from. `value=None` means 'not in the deck',
    which is a correct answer, never a failure. Inventing a value is the failure."""
    value: Optional[T] = None
    page: Optional[int] = Field(None, description="Deck page the value was read from")
    quote: Optional[str] = Field(None, description="Short exact text supporting it")


class NeedsHuman(BaseModel):
    """The fallback every module can return instead of guessing."""
    reason: str


# ---------- Module 1: inbox triage ----------

class Email(BaseModel):
    id: str
    sender: str
    subject: str
    body: str
    attachments: list[str] = []


class Category(str, Enum):
    deal_inbound = "deal_inbound"
    warm_intro = "warm_intro"
    portfolio_founder = "portfolio_founder"
    lp = "lp"
    hiring = "hiring"
    other = "other"


class TriageResult(BaseModel):
    email_id: str
    category: Category
    confidence: float = Field(ge=0, le=1)
    reason: str
    has_deck: bool
    needs_human: bool = False


# ---------- Module 2: deck reader ----------

class DealFacts(BaseModel):
    company: Cited[str]
    sector: Cited[str]
    stage: Cited[str]
    round_size_inr_cr: Cited[float]
    round_size_usd_m: Cited[float]
    revenue_inr_cr_annual: Cited[float]
    gmv_inr_cr_annual: Cited[float] = Field(description="Kept separate from revenue on purpose")
    growth: Cited[str]
    monthly_burn_inr_lakh: Cited[float]
    customers: Cited[str]
    team: Cited[str]
    location: Cited[str]
    dpiit_recognised: Cited[bool]
    market_focus: Cited[str] = Field(description="Who the target customer is, with tier/geography if given, e.g. small farmers in Tier 3 towns")
    deck_date: Optional[date] = None
    unreadable: Optional[NeedsHuman] = None
    # Filled by code, not by the model (see deck_reader.verify):
    grounding_checked: bool = Field(False, description="True if quotes were checked against the deck text")
    unverified_fields: list[str] = Field(default_factory=list,
                                         description="Fields whose quote was not found in the deck; their value was set to None")
    unchecked_fields: list[str] = Field(default_factory=list,
                                        description="Fields cited from a page with no text layer: kept, but not verified")


# ---------- Module 3: thesis screener ----------

class Verdict(str, Enum):
    pass_ = "pass"
    track = "track"
    meet = "meet"


class RuleScore(BaseModel):
    rule_id: str = Field(description="Thesis rule id, e.g. R1")
    score: Optional[int] = Field(None, ge=0, le=5,
                                 description="0-5; None = the deck gives no evidence either way")
    reason: str
    deck_pages: list[int] = []


class ScreenResult(BaseModel):
    verdict: Verdict  # decided by code from the scores, never by the model
    verdict_reason: str
    rule_scores: list[RuleScore]
    red_flags: list[str] = Field(default_factory=list, description="Serious problems; any one blocks Meet")
    missing_info: list[str] = []
    thesis_version: str
    needs_human: bool = False


# ---------- Module 4: devil's advocate ----------

class BullCase(BaseModel):
    argument: str = Field(description="The strongest honest case FOR meeting this company")
    strength: int = Field(ge=0, le=5, description="How strong the bull case is, 0-5")
    rules_underrated: list[str] = Field(default_factory=list,
                                        description="Thesis rule ids the screener may have scored too low")
    deck_pages: list[int] = Field(default_factory=list, description="Deck pages the argument relies on")
    rough_diamond: bool = Field(False, description="Set by code: a human should look despite the Pass/Track")


# ---------- Module 5: backtest ----------

class Outcome(str, Enum):
    big_winner = "big_winner"
    decent = "decent"
    small = "small"
    shut_down = "shut_down"


class BacktestCase(BaseModel):
    deck_path: str
    as_of: date = Field(description="Deck date. Nothing after this may be used.")
    outcome: Outcome
    outcome_source: str = Field(description="Link proving the outcome")


# ---------- Module 6: India context ----------

class Comparable(BaseModel):
    name: str
    why_similar: str
    how_it_did: str = Field(description="As of the as_of date, never later")
    source: str = Field(description="URL the facts came from")
    source_date: Optional[date] = Field(None, description="Publication date of the source")


class IndiaContext(BaseModel):
    comps: list[Comparable]
    bottom_up_market_inr_cr: Optional[float] = None
    bottom_up_working: str = Field("", description="The arithmetic: units x price x frequency")
    deck_market_claim_inr_cr: Optional[float] = None
    flags: list[str] = []
    as_of: date
    mode: str = Field("live", description="live, or backtest (sources after as_of are dropped)")
    dropped_for_leakage: list[str] = Field(default_factory=list,
                                           description="Comps removed because their source is dated after as_of")
    tool_calls: list[str] = Field(default_factory=list, description="What the agent searched/calculated, in order")


# ---------- Module 7: memo (on demand) ----------

class Memo(BaseModel):
    company: str
    snapshot: str
    thesis_fit: str
    risks: list[str]
    founder_questions: list[str]
    unverified_numbers: list[str] = Field(default_factory=list,
                                          description="Set by code: numbers in the memo not found in the inputs")


# ---------- Module 8: review app ----------

class Override(BaseModel):
    """A human disagreeing with the screener. Every override is future eval data."""
    deal_id: str
    screener_verdict: Verdict
    human_verdict: Verdict
    reason: str
    at: str


class DealRecord(BaseModel):
    """Everything the pipeline knows about one inbound email, saved as data/deals/<id>.json."""
    id: str
    email: Email
    triage: TriageResult
    deck_file: Optional[str] = None
    deck_date: Optional[str] = None
    thesis_file: Optional[str] = Field(None, description="Thesis file the deal was screened against")
    facts: Optional[DealFacts] = None
    screen: Optional[ScreenResult] = None
    bull_case: Optional[BullCase] = None
    context: Optional[IndiaContext] = None
    memo: Optional[Memo] = None
    human_verdict: Optional[Verdict] = None
    notes: list[str] = Field(default_factory=list, description="What the pipeline did or skipped, and why")

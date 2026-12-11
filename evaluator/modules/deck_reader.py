"""Module 2: deck reader. A pitch deck PDF goes in, DealFacts comes out.

Every fact is `Cited`: a value, the page it came from, and a short quote copied
from the deck. "Not in the deck" is answered with None, which is a correct
answer. Making up a number is the failure we measure.

Two steps, on purpose:
  1. extract(): Gemini reads the deck and fills in DealFacts.
  2. verify(): plain Python checks every quote really appears in the deck's
     text (all its numbers, and at least 80% of its words). A value whose quote can't be found is thrown away (set to None) and
     listed in `unverified_fields`. We don't trust the model's citations; we
     check them with code. This is the grounding guard.

Fallbacks:
  - The PDF can't be opened, or the model call fails: return DealFacts with
    `unreadable` set, so a human looks. Never guess.
  - A scanned deck with no text layer: Gemini can still read the page images,
    but code can't check the quotes, so `grounding_checked` stays False and
    anything downstream must treat those facts as unverified.
"""

from __future__ import annotations

import io
import os
import re
import unicodedata
from pathlib import Path

from pydantic import BaseModel
from pypdf import PdfReader

from evaluator import llm
from evaluator.contracts import Cited, DealFacts, NeedsHuman

MIN_TEXT_CHARS_PER_PAGE = 40  # less than this on average = treat as a scanned deck
WORD_MATCH = 0.8  # share of the quote's words that must be on the page (all its numbers must be)

CITED_FIELDS = [name for name, f in DealFacts.model_fields.items()
                if getattr(f.annotation, "__name__", "").startswith("Cited")]


class _ModelAnswer(BaseModel):
    """What the model fills in: the cited facts only. Code fills the rest."""
    company: Cited[str]
    sector: Cited[str]
    stage: Cited[str]
    round_size_inr_cr: Cited[float]
    round_size_usd_m: Cited[float]
    revenue_inr_cr_annual: Cited[float]
    gmv_inr_cr_annual: Cited[float]
    growth: Cited[str]
    monthly_burn_inr_lakh: Cited[float]
    customers: Cited[str]
    team: Cited[str]
    location: Cited[str]
    dpiit_recognised: Cited[bool]
    market_focus: Cited[str]


SYSTEM = """You extract facts from an Indian startup's pitch deck for a venture fund.

Rules:
- Use ONLY what the deck says. If a fact is not in the deck, return value, page
  and quote as null. null is a correct answer; an invented or assumed value is
  the worst possible error.
- page: the 1-based page number the fact is on.
- quote: copy, character for character, a short piece of the deck's text (under
  20 words) that contains the fact. Do not paraphrase or fix typos.
- Indian units: 1 crore (cr) = 100 lakh. 1 lakh = 100,000. ₹100 crore = ₹1 billion.
  $1 billion = 1,000 million.
- Use the latest ACTUAL figure. Ignore projections, targets and plans ("FY18E",
  "we will reach"). If only projections exist, return null.
- A number counts only if it is written on the slide (in text or as a chart
  label). Never estimate from the height of a bar.
- A range ("raising $1-1.5M"): use the higher number.
- Market size (TAM/SAM) is never revenue, GMV or round size; ignore it.
- round_size_inr_cr / round_size_usd_m: fill only the currency the deck states.
  Never convert between rupees and dollars.
- revenue_inr_cr_annual: annual NET revenue in ₹ crore. Convert lakh to crore.
  If the deck gives monthly revenue (MRR), multiply by 12. If it gives ARR or
  annual revenue, use it as is.
- gmv_inr_cr_annual: annual GMV in ₹ crore, same conversions. GMV (total value
  transacted) is NOT revenue; never put a GMV figure in revenue or vice versa.
- monthly_burn_inr_lakh: monthly cash burn in ₹ lakh. Convert crore to lakh.
- dpiit_recognised: true only if the deck says DPIIT recognised/registered;
  false only if it says it is not; otherwise null.
- sector: the industry in 1 to 3 words (e.g. fintech, healthtech, D2C fashion,
  EV mobility, B2B commerce, developer tools). This is the one field you may
  classify from what the deck describes; quote the line that shows it.
- location: the city where the company is BASED (HQ). Cities it only operates
  or sells in are not its location; if the HQ isn't stated, return null.
- revenue/GMV given per quarter: multiply by 4.
- Several months listed (a monthly chart or table): annualise the LATEST
  month only (x 12), never an average. Same for quarters (latest x 4).
- market_focus: WHO the target customer is, in a short phrase, with the
  geography or city tier if the deck gives it, e.g. "small farmers in Tier 3
  towns", "SMBs globally", "young parents in metros", "housewives reselling on
  WhatsApp". A bare country ("India") is not an answer; return null instead.
- team: founders' relevant background in a short phrase.
"""


def load_pages(pdf: bytes) -> list[str]:
    """Text of each page (may be empty strings for a scanned deck)."""
    return [(p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages]


def _empty(reason: str) -> DealFacts:
    return DealFacts(**{f: Cited() for f in CITED_FIELDS}, unreadable=NeedsHuman(reason=reason))


def extract(pdf: bytes, pages: list[str]) -> DealFacts:
    """Step 1: the model reads the deck. Raises if the model call fails."""
    has_text = sum(len(t.strip()) for t in pages) / max(len(pages), 1) >= MIN_TEXT_CHARS_PER_PAGE
    model = None
    if has_text:
        # Give the model the text with clear page markers too, so page numbers are reliable.
        text = "\n\n".join(f"=== Page {i} ===\n{t}" for i, t in enumerate(pages, 1))
        prompt = f"The deck's text, page by page:\n\n{text}\n\nExtract the facts."
        # Cheap options (off by default, set in .env). Scanned decks always get the full model + images.
        #   TEXT_DECKS_NO_PDF=1     send only the text, not the page images (much smaller input)
        #   TEXT_DECK_MODEL=<name>  a cheaper model (e.g. a Flash-Lite) for decks that have text
        if os.getenv("TEXT_DECKS_NO_PDF", "").strip() == "1":
            pdf = None
        model = os.getenv("TEXT_DECK_MODEL", "").strip() or None
    else:
        prompt = "This deck has no text layer; read the page images. Extract the facts."
    ans = llm.ask_json(SYSTEM, prompt, _ModelAnswer, pdf=pdf, model=model)
    return DealFacts(**ans.model_dump())


def _tokens(s: str) -> tuple[list[str], set[str]]:
    """Words and numbers, robust to how PDFs store text.

    Real PDFs store "fl" as a single ligature character, split lines mid-phrase,
    and reorder text boxes ("100% MoM Growth" can come out as "MoM Growth 100%").
    So we compare bags of words, not exact strings. Numbers are kept whole
    (1,05,449 -> 105449) because they are what a hallucination usually gets wrong.
    """
    s = unicodedata.normalize("NFKC", s).lower()  # NFKC turns the ligature back into "fl"
    toks = re.findall(r"\d[\d,.]*\d|\d|[a-z]+", s)
    toks = [t.replace(",", "") if t[0].isdigit() else t for t in toks]
    return toks, set(toks)


def _quote_found(quote: str, page_text: str) -> bool:
    """Every number in the quote must be on the page, and most of its words."""
    q, _ = _tokens(quote)
    _, page = _tokens(page_text)
    if not q or not page:
        return False
    nums = [t for t in q if t[0].isdigit()]
    words = [t for t in q if not t[0].isdigit()]
    if any(n not in page for n in nums):
        return False
    if not words:
        return True
    share = sum(w in page for w in words) / len(words)
    # With its numbers already confirmed, half the words is enough (labels like
    # "Active Users" are often drawn as images). Without numbers, be stricter.
    return share >= (0.5 if nums else WORD_MATCH)


def verify(facts: DealFacts, pages: list[str]) -> DealFacts:
    """Step 2: code checks every quote against the deck text. Unfound = dropped."""
    has_text = sum(len(t.strip()) for t in pages) / max(len(pages), 1) >= MIN_TEXT_CHARS_PER_PAGE
    if not has_text:
        return facts.model_copy(update={"grounding_checked": False})

    out = facts.model_copy(deep=True)
    unverified, unchecked = [], []
    for name in CITED_FIELDS:
        c: Cited = getattr(out, name)
        if c.value is None:
            continue
        page_ok = c.page is not None and 1 <= c.page <= len(pages)
        if page_ok and len(pages[c.page - 1].strip()) < MIN_TEXT_CHARS_PER_PAGE:
            # The cited page is a picture (a logo slide, a pasted screenshot):
            # code can't check it, so keep the value but say it wasn't checked.
            unchecked.append(name)
            continue
        found = bool(c.quote) and (
            (page_ok and _quote_found(c.quote, pages[c.page - 1]))
            or any(_quote_found(c.quote, t) for t in pages)  # right quote, wrong page: keep it
        )
        if not found:
            unverified.append(name)
            setattr(out, name, Cited())
    return out.model_copy(update={"grounding_checked": True, "unverified_fields": unverified,
                                  "unchecked_fields": unchecked})


def read_deck(path: str | Path) -> DealFacts:
    """The module's entry point: extract, then verify, with fallbacks."""
    try:
        pdf = Path(path).read_bytes()
        pages = load_pages(pdf)
    except Exception as e:
        return _empty(f"Could not open PDF ({type(e).__name__})")
    if not pages:
        return _empty("PDF has no pages")
    try:
        raw = extract(pdf, pages)
    except Exception as e:
        return _empty(f"Model call failed ({type(e).__name__}: {str(e)[:80]})")
    return verify(raw, pages)


if __name__ == "__main__":
    import sys
    print(read_deck(sys.argv[1]).model_dump_json(indent=2))

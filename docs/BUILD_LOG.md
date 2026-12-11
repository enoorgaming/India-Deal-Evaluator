# Build log: module by module

An AI first-look analyst for an Indian seed fund: sorts the inbox, reads decks,
judges them against an editable thesis, argues the other side before every Pass,
and is backtested on real Indian decks.

Build plan: https://claude.ai/artifact/Xk4czK43kbdWGEUZ8cd4WV

## Status

| Module | State |
|---|---|
| 0 Foundations | Done |
| 1 Inbox triage | Done (on synthetic data) |
| 1b Jev triage (optional) | Built, skipped until AIMLAPI_KEY is set |
| 2 Deck reader | Done: 96.4% on 10 real decks labelled by hand, 0 hallucinations |
| 3 Thesis screener | Built: consistency 90%, sensitivity 4/4; agreement with Eknoor's verdicts pending |
| 4 Devil's advocate | Built, not yet run against the API |
| 5 Backtest | Built; needs outcome labels |
| 6 India context agent | Built, tested offline with a fake model only |
| 7 Memo | Built, tested offline (number check) |
| 8 Pipeline + review app | Built; runs offline on a demo inbox (`streamlit run app.py`) |
| 9 Write-up | Draft file only (`WRITEUP_DRAFT.md`), not part of the app |

**Next steps and costs: see `WALKTHROUGH.md`.**

## Layout

```
config/thesis.md              the default fund thesis (edit this, not code)
config/theses/                other funds' theses; use with --thesis <name>
evaluator/contracts.py        input/output shapes for every module
evaluator/thesis.py           loads thesis.md into numbered rules
evaluator/llm.py              the only file that calls an LLM (Gemini today, swappable)
evaluator/modules/            one file per module
evals/runner.py               scores any module against labelled data
evals/data/                   labelled examples
evaluator/pipeline.py         joins the modules, saves data/deals/<id>.json
app.py                        the review app
data/                         your decisions and overrides (gitignored)
```

## Run

```
pip install -r requirements.txt
python -m evals.runner triage evals/data/triage_smoke.jsonl     # Module 0 baseline
python -m evaluator.llm                                         # check your Gemini key
python -m evals.runner triage_llm evals/data/triage_100.jsonl   # Module 1
python -m evals.runner triage_jev evals/data/triage_100.jsonl   # Module 1b, optional (needs AIMLAPI_KEY)
python -m evals.data.build_decks                                # rebuild the synthetic test decks
python -m evals.deck_eval evals/data/decks                      # Module 2
python -m evals.test_grounding                                  # proves the grounding guard fires
python -m evals.data.verdict_sheet build evals/data/real_decks   # your Meet/Track/Pass labels
python -m evals.screen_eval evals/data/real_decks                # Module 3
python -m evals.screen_eval evals/data/real_decks --agreement-only   # Module 3 agreement, no API
python -m evals.backtest evals/data/real_decks [--advocate]      # Modules 4-5
python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks [--offline]  # Module 8
streamlit run app.py                                            # Module 8 review app (6, 7 are buttons)
python -m evals.memo_eval make                                  # Module 7 number check + rating sheet
```

Put your key in `.env` (copy `.env.example`). `.env` is gitignored.

## Module 0 result

The keyword baseline scores 87.5% on 8 smoke-test emails and FAILS the bar.
It missed e07, a quantum-sensing founder asking for a meeting without using
the words "deck" or "raising". It flagged that email "needs human" instead of
guessing, so the fallback worked. Module 1's Claude version must beat this
baseline on a 100-email set.

## Concepts from Module 0

- **Contracts.** Modules exchange typed objects (Pydantic), never free text.
- **Grounding.** Every deck fact is `Cited`: value, page, quote. `None` is an
  honest answer; an invented value is the failure we measure.
- **Config vs code.** The thesis lives in markdown with rule ids the screener
  must cite.
- **Evals with pass bars.** No module moves on until it passes. Recall on real
  deals has a stricter bar because missing a deal costs more than misfiling spam.
- **Baselines.** A no-AI version sets the number the AI has to beat.
- **Fallbacks.** Low confidence returns "needs human" instead of a guess.

## Module 1 result

Same contract and pass bars as the baseline, on 100 labelled emails
(`evals/data/triage_100.jsonl`, built by `evals/data/build_triage_100.py`),
with deliberately hard cases: founders who never say "deck", forwarded decks
(warm intros), bankers and pitch-deck agencies (other), portfolio founders
asking for intros.

| | Keyword baseline | Gemini (gemini-3.8-flash) |
|---|---|---|
| Accuracy | 49% | 100% |
| Deal recall | 30% | 100% |
| Needs human | 46% | 0% |

Caveat: the same author wrote the category definitions and the test emails, so
this set is easier than a real inbox. The honest next test is a holdout set of
real emails labelled by someone else.

## Concepts from Module 1

- **One wrapper for the model.** `evaluator/llm.py` is the only file that talks
  to an LLM. Swap providers there; the evals say whether it helped.
- **Structured output.** The model must answer in a Pydantic shape, which is
  validated before anything uses it.
- **Code for facts, model for judgement.** `has_deck` is computed from the
  attachment names; the model only decides category and confidence.
- **Fallback that was tested.** Forcing an API failure returns the keyword
  answer marked "needs human". Testing it found a real race condition in
  parallel calls (fixed with a lock), which a 100% score had hidden.

## Module 2 result

`evaluator/modules/deck_reader.py`: PDF in, `DealFacts` out, every fact cited
(value, page, verbatim quote). Gemini extracts; then plain Python checks each
quote really is in the deck and drops any value whose quote isn't
(`unverified_fields`). Unopenable PDFs come back `unreadable`; scanned decks are
read from the page images but marked `grounding_checked: false`.

Test set: 6 synthetic decks with known answers plus one corrupt file
(`evals/data/build_decks.py`). Traps: lakh/crore and monthly-to-annual
conversion, GMV vs net revenue, $-only figures that must not be converted to ₹,
a competitor's round and a TAM figure that aren't the company's, a pre-revenue
deck with nothing to report, an image-only deck.

| | Result | Bar |
|---|---|---|
| Field accuracy | 98.8% (83/84) | 85% |
| Hallucinations | 0 | at most 2% |
| Corrupt PDF flagged, not guessed | Yes | Yes |

The one miss: the scanned VoltBike deck names the cities it operates in, not
where it is based, so the reader left location empty. Arguably right.

Caveat: synthetic decks, same author as the labels. The plan's real test is 15
real Indian decks labelled by hand (`labels.jsonl` format is in `evals/deck_eval.py`).

## Concepts from Module 2

- **Grounding and citations.** A fact without a page and a quote is not accepted.
- **Verify with code, not trust.** A separate step checks every quote against
  the PDF text. `evals/test_grounding.py` plants a fake to prove it fires.
- **`null` is a good answer.** The eval scores "not in the deck" as correct when
  it is true, and a made-up value as the worst outcome.
- **Raw vs final scoring.** The eval scores the model alone and the model plus
  the guard, so each layer's value is visible.

## Module 2 on real decks (2026-12-08)

10 real Indian decks (Acko, BlueStone, Freshdesk, Mamaearth, Meesho, Razorpay,
Spinny, Swiggy, Zetwerk, ixigo), labelled by hand in `evals/data/real_decks/labels.xlsx`
following `LABELLING_GUIDE.md`, then `python -m evals.data.label_sheet build evals/data/real_decks`.

| Run | Field accuracy | Hallucinations |
|---|---|---|
| First run | 86.4% | 0 (guard removed 1) |
| After fixing the quote checker and the market-focus definition | 96.4% | 0 |

What real decks taught us:
- **The guard was too strict, not too loose.** Real PDFs store ligatures ("ﬂ"),
  reorder text boxes and draw logos as images, so exact quote matching threw away
  correct facts (raw 91.4% vs guarded 86.4%). Now: every number in the quote must
  be on the page, plus most of its words. Facts cited from an image-only page are
  kept but listed in `unchecked_fields`.
- **The guard earned its keep once:** it removed "General Insurance is rapidly
  growing in India" (Acko), a quote that isn't in the deck.
- **Definitions matter more than prompts.** "Market focus" meant geography to the
  model and customer segment to the labeller; 6 of the first run's misses were that.
  It now means who the target customer is.
- Results move by a point or two between runs: the model isn't fully deterministic.

## Module 3: thesis screener

`evaluator/modules/screener.py`. The model scores each thesis rule 0-5 (or "no
evidence") with a reason and deck pages; **code** turns the scores into
Meet / Track / Pass using the verdict guide in `config/thesis.md`.

- **Blind mode:** the company name is hidden, so the model judges the deck, not
  what it has read about Swiggy since (data leakage).
- **Self-consistency:** each deck is scored 3 times; the median per rule is used.
  Single runs wobbled a point on the 3/4 line, which flipped Meesho between
  Meet and Track. Consistency went from 80% to 90%.
- **No evidence is not weakness:** Razorpay's deck has no team slide; that makes
  it Track ("ask about the team"), not Pass.

| Test | Result | Bar |
|---|---|---|
| Consistency (same verdict in 3 runs) | 90% (9/10) | 90% |
| Thesis sensitivity (rewrite R5 to Series B $15-50M; right decks flip) | 4/4 | 4/4 |
| Agreement with Eknoor's blind verdicts | pending | 70% |

Cost: about 3 Gemini calls per deck, roughly ₹3.

## Test results, 2026-12-08 (₹64.7 spent of a ₹120 cap)

| Test | Result |
|---|---|
| Screener vs Eknoor's blind verdicts | 5/10 agree (bar 70%: FAIL) |
| Backtest: winners sent to a meeting | 6/10 screener alone, 9/10 with the devil's advocate (Eknoor: 4/10) |
| Cheap screener (1 run, 3 only if borderline) | same verdict on 10/10 decks, 20 calls instead of 30 |
| Deck reader, text only (no page images) | 97.1% vs 96.4% with images, 0 hallucinations |
| Code gate (cheque range in code) | agreed with the model on 10/10, no AI call |
| India context agent (Meesho, as of 2017) | 4 real Indian comps, all sources pre-2017; flagged a 3x TAM claim; cost ~₹30, 3-6x the estimate |
| Memo (Meesho) | every number traced to the inputs after fixing a page-ref false alarm; under ₹1 |

Caveats: all 10 decks are winners (survivorship bias), the 10 outcomes have no
source links, and 10 decks is a hint, not a finding. Thinking tokens are most of
the cost of every call.

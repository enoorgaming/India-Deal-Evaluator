# Walkthrough: Modules 4 to 9

Everything below is built. Per your instruction, **nothing new has called Gemini**:
no API spend since the cost check (the usage log still has the same rows). The
only things I ran were offline checks: imports, pure-code tests, the pipeline in
`--offline` mode and the app with no buttons pressed.

All commands run from the project folder with the venv active
(`.venv\Scripts\activate`).

## Do this first (before you open the app)

**1. Fill `evals/data/real_decks/verdicts.xlsx`.** Your own Meet/Track/Pass for
the 10 labelled decks, from the deck alone. Do it *before* opening the app,
because the app shows the screener's verdicts, and once you've seen them your
labels aren't blind any more. Then:

```
python -m evals.data.verdict_sheet build evals/data/real_decks
```

**2. Open the app (free).**

```
streamlit run app.py
```

It's already loaded with a demo inbox: 20 emails from the triage test set plus
one made-up pitch email per real deck (`evals/data/demo_inbox.jsonl`). Click
through a few deals. Nothing costs money until you press a button that says ₹.

## What each module does

| Module | File | What it does | Cost when run |
|---|---|---|---|
| 4 Devil's advocate | `evaluator/modules/devils_advocate.py` | For every Pass or Track, writes the strongest honest case *for* meeting. If that case is strong (4+/5) and cites real deck pages, code marks it a 💎 rough diamond: look again. Skips Meets and hard gate fails (wrong stage). | ~₹1-2 per deal |
| 5 Backtest | `evals/backtest.py` | Would we have picked the winners, from the deck alone, on the deck's date? Scorecard by outcome group, with and without the devil's advocate, plus every winner we'd have dropped and why. | Free on saved results; `--advocate` ~₹1-2 per deal |
| 6 India context | `evaluator/modules/india_context.py` | The real agent: it decides its own web searches and sums to find 3-5 Indian comps and build a bottom-up market size (customers × price × frequency), then flags a TAM claim 3×+ bigger. Backtest mode keeps only sources dated before the deck (enforced in code, not just asked). | ~₹30 per deal (measured) |
| 7 Memo | `evaluator/modules/memo.py` | First-look memo for Meet deals only, from a button. Code then checks every number in it against the inputs and lists any it can't find in red. | under ₹1 per memo (measured) |
| 8 Pipeline + app | `evaluator/pipeline.py`, `evaluator/store.py`, `app.py` | Pipeline: email → triage → deck reader → screener → devil's advocate, saved to `data/deals/`. App: inbox, deal card with citations, your Meet/Track/Pass. When you disagree with the screener you must write why; that's logged to `data/overrides.jsonl` as future eval data. | Pipeline with API: ~₹4-6 per new deck; offline: free |
| 9 Write-up | `WRITEUP_DRAFT.md` | Draft LinkedIn/Substack post. Numbers marked TBD fill in after the tests below. | Free |

## Test order when you're ready to spend (about ₹60-80 total)

1. **Screener agreement (free):** after step 1 above, run
   ```
   python -m evals.screen_eval evals/data/real_decks --agreement-only
   ```
   It compares your verdicts with the screener's saved ones, no API. (Without the flag it re-runs all three screener tests, ~₹90, which you don't need.)
2. **Devil's advocate + backtest (~₹10-20):** add `outcome` and `outcome_source` for each deck in `labels.xlsx` (columns already there), rebuild labels, then
   ```
   python -m evals.data.label_sheet build evals/data/real_decks
   python -m evals.backtest evals/data/real_decks --advocate
   ```
3. **One India context (~₹30):** in the app, pick one Meet deal, choose *backtest*, press *Get India context*. Check: are the comps real and Indian? Is the bottom-up maths sensible? Did anything get dropped for leakage?
4. **One memo (under ₹1):** on the same deal, press *Write memo*. Then `python -m evals.memo_eval make` for the number check and the rating sheet.
5. **Full pipeline with the API (optional):** `python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks` (Gemini triage instead of keywords; saved deck results are reused, so it's cheap).

## Choices I made while you were away

- **India context and memo are buttons, not pipeline steps.** They're the expensive parts and only matter for deals a human cares about.
- **The devil's advocate only argues against Pass/Track**, and never against a stage-gate Pass: a Series C deck for a seed fund isn't a missed gem.
- **Overriding the screener needs a one-line reason.** That line is the most valuable data the app collects.
- **Plain JSON files, not a database** (`data/`, gitignored): easy to read and diff.
- **The demo inbox uses keyword triage offline**, so some emails are misfiled (e.g. a newsletter counted as a deal). That's the 49% baseline doing its thing; the Gemini run fixes it.
- **Pipeline reuses saved results** (`results.jsonl`, `screen_results.jsonl`, `bull_cases.jsonl`) instead of paying twice.

## Not yet tested against the live API

- `llm.run_agent` (the tool-calling loop) and `llm.web_search` were tested with a fake client only. The first India context run is their real test; if it fails, the app shows "needs a human" rather than crashing or inventing context.
- The devil's advocate and memo prompts have never seen a real Gemini answer.

## What still needs you

- `verdicts.xlsx` (screener agreement).
- `outcome` + `outcome_source` in `labels.xlsx` (backtest).
- **Survivorship bias:** all 10 labelled decks are companies that made it. A backtest on winners only can't show we'd Pass on losers. Labelling 2-3 of the scanned decks from companies that struggled or shut down (Cubeit, Urjakart, AdPushup are candidates; check their outcomes) would make the backtest honest. The deck reader handles scanned pages, it just can't double-check quotes on them.
- Rating the first memos in `evals/data/memo_ratings.xlsx`.

## Screening for another fund's thesis

The thesis is a file, not code. Nothing about the rules is written into the
Python any more: even "R5 is the stage gate" and "Meet needs two strong core
rules" now come from the `## Decision settings` section of the thesis file.

To add a fund:

1. Copy `config/theses/example_series_a_b2b.md` (a made-up example) to
   `config/theses/<fund>.md`, e.g. `config/theses/blume.md`.
2. Rewrite the fund facts and the rules (`R1.`, `R2.`, ...) from that fund's
   public criteria. Keep the `R<number>.` format; that's how rules are found.
3. Fill `## Decision settings`: which rule is the gate (or `none`), which rules
   are core, and how many must be strong for a Meet.
4. Check it parses (free): `python -m evaluator.thesis blume`
5. Run with `--thesis blume` on any command: `evaluator.pipeline`,
   `evals.screen_eval`, `evals.backtest`. Results are saved per thesis
   (`screen_results.blume.jsonl`), so funds never mix. Screening against a new
   thesis is a fresh Gemini run (~₹3 per deck); `--offline` won't reuse another
   fund's verdicts.

`config/thesis.md` (our Peak XV Surge reading) stays the default when no
`--thesis` is given. The app shows which thesis each deal was judged against,
and the memo uses that same thesis.

Note: the thesis-sensitivity test in `screen_eval` rewrites the Peak XV round-size
rule, so it only runs on the default thesis and is skipped for others.

## Module 9

`WRITEUP_DRAFT.md` is kept as a file only. It isn't part of the app or the
pipeline, and nothing reads it.

## Finishing on ₹140: the budget guard and the plan

**Budget guard (on by default).** Before every Gemini call the code adds up what
was spent since `BUDGET_SINCE` (from `logs/usage.jsonl`), plus this call's
estimated cost. If that would pass `BUDGET_INR` (default ₹120, leaving ₹20 of
your ₹140 as a buffer for estimate error), the call is refused and the run stops
with a message. Nothing is sent. Check where you stand any time (free):

```
python -m evaluator.cost --budget
```

To change it, add these lines to your `.env` (see `.env.example`):
`BUDGET_INR=120` and `BUDGET_SINCE=2026-12-08T16:30:00`. The estimates are list
prices; Google's billing page is the truth, so glance at it after the first runs.

**Cheaper settings (all off by default).** Each is one line in `.env`:

| Setting | What it does | Saves |
|---|---|---|
| `SCREEN_MODE=cheap` | One screener run per deck; three only when the verdict is borderline (one point would flip it) | ~60% of screening |
| `CODE_GATE=1` | A round clearly outside the thesis cheque range (`Round USD M` in the thesis) is a Pass in code, no AI call | 100% on those decks |
| `TEXT_DECKS_NO_PDF=1` | Decks with real text are sent as text only, not page images | most of the deck reader's input |
| `TEXT_DECK_MODEL=<name>` | A cheaper model (Flash-Lite) for text decks; scanned decks keep Flash. `python -m evaluator.llm` lists the names (one tiny call) | more on deck reading |
| `THINKING_LEVEL=low` | Less thinking, which is billed as output | varies |

Cheaper only counts if accuracy holds: switch one on, re-run that module's eval,
keep it only if the score doesn't drop.

**Suggested plan (about ₹80-95, inside the ₹120 cap):**

| Step | Cost |
|---|---|
| Your verdicts + `screen_eval --agreement-only` | free |
| Outcomes in `labels.xlsx`, then `backtest --advocate` | ~₹10-15 |
| 2-3 struggling/failed companies' decks: read + screen | ~₹15 |
| Cheap settings test: deck reader with `TEXT_DECKS_NO_PDF=1`, screener with `SCREEN_MODE=cheap` | ~₹20 |
| India context on 2 deals | ~₹10-20 |
| Memo on 2 deals | ~₹5 |
| Pipeline with Gemini triage on the demo inbox | ~₹3 |

Do the free and labelling steps first; then the paid ones in this order, so if
the money runs short, what's left undone is the least important.

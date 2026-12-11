# India Deal Evaluator

**An AI first-look analyst for an Indian seed fund, backtested on the early pitch
decks of Swiggy, Meesho, Razorpay and 7 other Indian companies.**

It sorts a fund's inbox, reads pitch decks, screens them against a written fund
thesis, argues the other side before every Pass, adds India market context and
drafts a first-look memo. Every step is measured against hand-labelled data, and
every fact it uses is cited back to a page of the deck.

Built by Eknoor Singh as a proof of work for venture capital roles.

---

## Results (December 2026)

Tested on 10 real early-stage Indian pitch decks, hand-labelled.

| What was tested | Result |
|---|---|
| **Deck reading**: 14 facts per deck (round, revenue, burn, team...), each with page and quote | **96-97%** of facts correct, **0** invented |
| **Backtest**: judged only on the deck, on the deck's date, company name hidden | **6 of 10** eventual winners sent to a meeting by the screener alone, **9 of 10** with the devil's advocate |
| The same 10 decks, judged by me blind | 4 of 10 sent to a meeting |
| **Screener consistency**: same verdict across repeated runs | 90% |
| **Thesis sensitivity**: change one rule, check exactly the right decks flip | 4 of 4 |
| **Agreement** between the screener and my own verdicts | 5 of 10 (bar was 70%: not met) |
| **India context agent**: Meesho, as of 2017 | 4 real Indian comparables, all from sources dated before 2017; flagged a market-size claim 3× its own bottom-up estimate |
| **Memo**: every number checked against the deck by code | 0 untraceable numbers |
| **Cost** | about ₹5 per deal from email to verdict; India context about ₹30, only on demand |

**Honest caveats.** All 10 decks are from companies that succeeded, so the
backtest shows the screener doesn't drop winners. It can't yet show that it
passes on losers (survivorship bias). Ten decks is a hint, not a finding. The one
winner it drops, ixigo, was a Series B deck: outside a seed fund's mandate, so a
correct Pass on fit.

---

## How a deal flows through it

```
email ─► 1 Triage ─► 2 Deck reader ─► 3 Thesis screener ─► Meet / Track / Pass
                                              │
                         Pass or Track ─► 4 Devil's advocate ─► "rough diamond"? look again
                                              │
                          review app (8): a human decides, overrides are logged
                                              │
                    on demand: 6 India context agent    7 First-look memo
```

| Module | What it does | Key idea |
|---|---|---|
| 1 Triage | Sorts emails: deal, warm intro, portfolio, LP, hiring, other | Beats a keyword baseline (49%) |
| 2 Deck reader | PDF in, 14 cited facts out (₹ crore/lakh, GMV vs revenue, monthly ×12) | Code checks every quote is really on the page; a fact that isn't is dropped |
| 3 Thesis screener | Scores each thesis rule 0-5 with a reason and pages | **The model scores, code decides the verdict.** Company name hidden to stop hindsight |
| 4 Devil's advocate | Strongest honest case *for* every Pass or Track | Guards against missing the next Swiggy |
| 5 Backtest | Old decks, judged as of their date, against how the company turned out | Scorecard by outcome, with and without the devil's advocate |
| 6 India context | An agent that picks its own web searches to find Indian comps and size the market bottom-up | In backtest mode, sources dated after the deck are dropped **in code** |
| 7 Memo | First-look memo for Meet deals, on a button press | Every number is traced to the inputs; untraceable ones shown in red |
| 8 Review app | Streamlit inbox, deal cards with citations, your Meet/Track/Pass | Overruling the screener needs a one-line reason, saved as future training data |

## Design choices worth knowing

- **Evals first.** Every module has a pass bar and a baseline, and doesn't ship until it passes.
- **Grounding.** A fact without a page and an exact quote isn't accepted. "Not in the deck" is a correct answer; a made-up one is the failure that's measured.
- **The thesis is a file, not code.** `config/thesis.md` holds the rules (our reading of Peak XV Surge's public criteria). Another fund's thesis goes in `config/theses/`, used with `--thesis <name>`.
- **No hindsight.** The backtest hides company names and filters sources by date in code, because asking a model not to peek isn't a guarantee.
- **Missing isn't weak.** A deck with no team slide is "ask the founder" (Track), not Pass.
- **Cost control.** A budget guard refuses any API call that would pass a set rupee cap. Cheaper settings (text-only decks, one screener run unless borderline, stage gate in code) were each tested and kept accuracy.
- **One model wrapper.** Only `evaluator/llm.py` talks to the model (Google Gemini today), so the provider can be swapped and re-tested.

## Run it

```
python -m venv .venv
.venv\Scripts\activate            # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # then paste your Gemini API key into .env

streamlit run app.py              # the review app
```

Useful commands (more in [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md)):

```
python -m evals.runner triage_llm evals/data/triage_100.jsonl          # Module 1 eval
python -m evals.deck_eval evals/data/decks                             # Module 2 on synthetic decks
python -m evals.screen_eval evals/data/real_decks --agreement-only     # Module 3 vs human verdicts (no API)
python -m evals.backtest evals/data/real_decks                         # Module 5 (uses saved results, no API)
python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks --offline
python -m evaluator.cost --budget                                      # spend vs your cap
```

**About the real decks.** The 16 real pitch decks are publicly circulated but
belong to their companies, so the PDFs aren't in this repository. The labels,
extracted facts and screener results for them are (`evals/data/real_decks/`). To
re-run on them, download the decks by the file names in `labels.jsonl` into that
folder. The synthetic test decks are included and rebuilt with
`python -m evals.data.build_decks`.

## Repository layout

```
app.py                     review app (Module 8)
config/thesis.md           default fund thesis; config/theses/ for other funds
evaluator/llm.py           the only file that calls the model; budget guard; agent loop
evaluator/contracts.py     typed inputs/outputs for every module (Pydantic)
evaluator/modules/         one file per module
evaluator/pipeline.py      joins the modules end to end
evals/                     every eval, plus labelled data in evals/data/
docs/BUILD_LOG.md          what each module taught me, with numbers
docs/WALKTHROUGH.md        how to run each test, and what it costs
```

## Stack

Python, Google Gemini (structured output, function calling, Google Search grounding),
Pydantic, pypdf, Streamlit, openpyxl.

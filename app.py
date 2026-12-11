"""Module 8: the review app. Where a human reads the analyst's work and decides.

    streamlit run app.py

Reads the records the pipeline saved in data/deals/. Nothing here calls the API
until you press a button that says what it costs (India context, Write memo).
Your Meet/Track/Pass is saved; when it differs from the screener's it is also
logged to data/overrides.jsonl, which becomes eval data for the next version.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import streamlit as st

from evaluator import llm, store
from evaluator.contracts import Category, DealRecord, Verdict
from evaluator.thesis import load_thesis

ROOT = Path(__file__).resolve().parent
BADGE = {"meet": "🟢 MEET", "track": "🟡 TRACK", "pass": "🔴 PASS"}

st.set_page_config(page_title="India Deal Evaluator", layout="wide")
decks_dir = Path(st.sidebar.text_input("Deck folder", "evals/data/real_decks"))
if not decks_dir.is_absolute():
    decks_dir = ROOT / decks_dir

records = store.load_all()
if not records:
    st.title("India Deal Evaluator")
    st.info("No deals yet. Run: python -m evaluator.pipeline evals/data/demo_inbox.jsonl evals/data/real_decks --offline")
    st.stop()

# ---------- inbox ----------
cats = sorted({r.triage.category.value for r in records})
pick = st.sidebar.multiselect("Categories", cats, default=[c for c in cats if c in ("deal_inbound", "warm_intro")] or cats)
shown = [r for r in records if r.triage.category.value in pick]
st.sidebar.caption(f"{len(shown)} of {len(records)} emails")
st.sidebar.caption(f"API budget: ₹{llm.spent_inr():.1f} of ₹{llm.budget_inr():.0f} used")


def label(r: DealRecord) -> str:
    v = (r.human_verdict or (r.screen.verdict if r.screen else None))
    tag = BADGE[v.value] if v else "·"
    mine = " (you)" if r.human_verdict else ""
    return f"{tag}{mine}  {r.email.subject[:55]}"


st.title("India Deal Evaluator")
with st.expander("Inbox", expanded=False):
    st.dataframe([{"id": r.email.id, "from": r.email.sender, "subject": r.email.subject,
                   "category": r.triage.category.value, "screener": r.screen.verdict.value if r.screen else "",
                   "you": r.human_verdict.value if r.human_verdict else ""} for r in shown],
                 width="stretch", hide_index=True)
if not shown:
    st.stop()
by_id = {r.id: r for r in shown}
rec = by_id[st.sidebar.radio("Deal", list(by_id), format_func=lambda i: label(by_id[i]))]

# ---------- deal card ----------
st.header(rec.email.subject)
st.caption(f"From {rec.email.sender} · triage: {rec.triage.category.value} "
           f"({rec.triage.confidence:.0%}) · {rec.triage.reason}")
with st.expander("Email"):
    st.text(rec.email.body)
for n in rec.notes:
    st.caption(f"ℹ️ {n}")

if rec.deck_file and (decks_dir / rec.deck_file).exists():
    st.download_button("Download deck", (decks_dir / rec.deck_file).read_bytes(), rec.deck_file, "application/pdf")

if rec.screen:
    s = rec.screen
    st.subheader(f"Screener: {BADGE[s.verdict.value]}")
    st.caption(f"Judged against: {s.thesis_version}" + (f" · {Path(rec.thesis_file).name}" if rec.thesis_file else ""))
    st.write(s.verdict_reason)
    gate = load_thesis(rec.thesis_file).settings.gate if rec.thesis_file else "R5"
    if gate and any(x.rule_id == gate and x.score is None for x in s.rule_scores):
        st.warning(f"{gate} unconfirmed: round size not stated. Not a Pass; ask the founder before a Meet.")
    if s.needs_human:
        st.warning("The screener wasn't sure: needs a human.")
    st.dataframe([{"rule": x.rule_id, "score": "no evidence" if x.score is None else str(x.score),
                   "reason": x.reason, "pages": ", ".join(map(str, x.deck_pages))} for x in s.rule_scores],
                 width="stretch", hide_index=True)
    c1, c2 = st.columns(2)
    c1.markdown("**Red flags**\n" + ("\n".join(f"- {f}" for f in s.red_flags) or "\nNone"))
    c2.markdown("**Missing info**\n" + ("\n".join(f"- {f}" for f in s.missing_info) or "\nNone"))

if rec.bull_case:
    b = rec.bull_case
    title = "Devil's advocate: 💎 rough diamond, look again" if b.rough_diamond else "Devil's advocate"
    with st.expander(f"{title} (strength {b.strength}/5)", expanded=b.rough_diamond):
        st.write(b.argument)
        st.caption(f"Rules it thinks were underrated: {', '.join(b.rules_underrated) or 'none'} · "
                   f"pages {', '.join(map(str, b.deck_pages)) or '-'}")

if rec.facts:
    f = rec.facts
    with st.expander("Facts from the deck (every one cited)"):
        rows = []
        for name in type(f).model_fields:
            c = getattr(f, name)
            if not hasattr(c, "quote"):
                continue
            status = ("dropped: quote not on page" if name in f.unverified_fields else
                      "unchecked: image page" if name in f.unchecked_fields else
                      "verified" if f.grounding_checked and c.value is not None else "")
            rows.append({"field": name, "value": "" if c.value is None else str(c.value),
                         "page": str(c.page or ""), "quote": c.quote or "", "check": status})
        st.dataframe(rows, width="stretch", hide_index=True)

# ---------- your decision ----------
st.subheader("Your call")
current = rec.human_verdict or (rec.screen.verdict if rec.screen else Verdict.track)
choice = Verdict(st.radio("Verdict", [v.value for v in Verdict], index=list(Verdict).index(current),
                          format_func=lambda v: BADGE[v], horizontal=True, key=f"v-{rec.id}"))
why = st.text_input("Why (required if you disagree with the screener)", key=f"why-{rec.id}")
if st.button("Save decision", key=f"save-{rec.id}"):
    if rec.screen and choice != rec.screen.verdict and not why.strip():
        st.error("You're overriding the screener: write one line on why. That line is the training data.")
    else:
        overrode = store.record_decision(rec, choice, why.strip())
        st.success("Saved. Logged as an override." if overrode else "Saved.")

# ---------- paid actions (only on a button press) ----------
if rec.facts and not rec.facts.unreadable:
    st.subheader("India context")
    if rec.context:
        ctx = rec.context
        st.caption(f"Mode: {ctx.mode}, as of {ctx.as_of}")
        for c in ctx.comps:
            st.markdown(f"- **{c.name}**: {c.how_it_did} _(why similar: {c.why_similar})_ "
                        f"[source]({c.source}) {c.source_date or ''}")
        if ctx.bottom_up_market_inr_cr:
            st.markdown(f"Bottom-up India market: **₹{ctx.bottom_up_market_inr_cr:,.0f} cr**. {ctx.bottom_up_working}")
        if ctx.deck_market_claim_inr_cr:
            st.markdown(f"Deck's claim: ₹{ctx.deck_market_claim_inr_cr:,.0f} cr")
        for fl in ctx.flags:
            st.warning(fl)
        if ctx.dropped_for_leakage:
            st.caption("Dropped by the leakage guard: " + "; ".join(ctx.dropped_for_leakage))
        with st.expander("What the agent did"):
            st.text("\n".join(ctx.tool_calls) or "-")
    mode = st.radio("Mode", ["live", "backtest"], horizontal=True, key=f"mode-{rec.id}",
                    help="Backtest: only sources dated before the deck date are kept.")
    default_asof = date.fromisoformat(rec.deck_date) if (mode == "backtest" and rec.deck_date) else date.today()
    as_of = st.date_input("As of", default_asof, key=f"asof-{rec.id}")
    if st.button("Get India context (about ₹30, uses the API)", key=f"ctx-{rec.id}"):
        from evaluator.modules import deck_reader, india_context
        try:
            with st.spinner("Researching comps and market size..."):
                pages = deck_reader.load_pages((decks_dir / rec.deck_file).read_bytes())
                rec.context = india_context.build_context(rec.facts, pages, as_of, mode)
                store.save(rec)
            st.rerun()
        except llm.BudgetExceeded as e:
            st.error(str(e))

    from evaluator.modules import memo as memo_mod
    st.subheader("Memo")
    ok, why_not = memo_mod.can_write(rec.screen, rec.human_verdict)
    if rec.memo:
        st.markdown(memo_mod.to_markdown(rec.memo))
        st.download_button("Download memo (.md)", memo_mod.to_markdown(rec.memo), f"{rec.id}-memo.md")
    if not ok:
        st.caption(why_not)
    elif st.button("Write memo (under ₹1, uses the API)" if not rec.memo else "Rewrite memo (under ₹1)",
                   key=f"memo-{rec.id}"):
        if rec.screen is None:
            st.error("No screener result to write from.")
        else:
            try:
                with st.spinner("Writing..."):
                    rec.memo = memo_mod.write_memo(rec.facts, rec.screen, rec.bull_case, rec.context, rec.deck_date,
                                                  load_thesis(rec.thesis_file))
                    store.save(rec)
                st.rerun()
            except llm.BudgetExceeded as e:
                st.error(str(e))

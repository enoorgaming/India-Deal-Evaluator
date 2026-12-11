"""Eval for Module 3 (thesis screener). Three tests:

  1. CONSISTENCY  Screen every deck 3 times. A screener that says Meet on Monday
                  and Pass on Tuesday is useless, so this is tested first.
  2. SENSITIVITY  Rewrite one thesis rule (the round-size gate) and check that
                  exactly the decks it should affect flip. Proves the screener
                  follows the thesis, not its own taste.
  3. AGREEMENT    Compare with YOUR verdicts (verdicts.jsonl), if you've made them.

Usage:
    python -m evals.screen_eval evals/data/real_decks                    # all three tests (~₹90)
    python -m evals.screen_eval evals/data/real_decks --agreement-only   # test 3 on saved runs, no API
    python -m evals.screen_eval evals/data/real_decks --thesis my_fund   # another fund's thesis (config/theses/my_fund.md)

Needs results.jsonl in that folder (written by `python -m evals.deck_eval ...`),
so the decks aren't read again: Module 2's output is Module 3's input.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evaluator import llm
from evaluator.contracts import DealFacts, Verdict
from evaluator.modules import deck_reader, screener
from evaluator.thesis import Thesis, load_thesis, results_file, strip_thesis_arg, thesis_arg

RUNS = 3
BARS = {"consistency": 0.9, "sensitivity": 1.0, "agreement": 0.7}


def variant_thesis(base: Thesis) -> Thesis:
    """Same fund, but it now only writes $15M-$50M Series B+ cheques."""
    raw = (base.raw.replace("$500k to $5M", "$15M to $50M")
                   .replace("roughly ₹4 cr to ₹42 cr", "roughly ₹125 cr to ₹420 cr")
                   .replace("Raising a seed round whose size fits", "Raising a Series B or later round whose size fits")
                   .replace("Stage: seed, including pre-launch and idea stage.", "Stage: Series B and later only."))
    assert raw != base.raw
    tmp = Path(__file__).parent / "data" / "_thesis_variant.md"
    tmp.write_text(raw, encoding="utf-8")
    try:
        from evaluator.thesis import load_thesis as _load
        t = _load(tmp)
    finally:
        tmp.unlink()
    return t.model_copy(update={"version": base.version + "-variant-series-b"})


def gate_failed(r) -> bool:
    return screener.is_fit_pass(r)


def main(folder: str, thesis_path: str | None = None) -> bool:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(folder)
    facts = {}
    for line in (folder / "results.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            facts[row["deck"]] = DealFacts.model_validate(row["final"])
    labels = {json.loads(l)["deck"]: json.loads(l) for l in
              (folder / "labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    decks = [d for d in labels if d in facts and facts[d].unreadable is None]
    pages = {d: deck_reader.load_pages((folder / d).read_bytes()) for d in decks}
    date = {d: str(labels[d].get("deck_date") or "") or None for d in decks}
    thesis = load_thesis(thesis_path)

    jobs = [(d, i) for d in decks for i in range(RUNS)]
    with ThreadPoolExecutor(5) as pool:
        outs = list(pool.map(lambda j: screener.screen(facts[j[0]], pages[j[0]], date[j[0]], thesis), jobs))
    runs: dict[str, list] = {d: [] for d in decks}
    for (d, _), r in zip(jobs, outs):
        runs[d].append(r)

    # ---- 1. consistency
    print(f"\n== screener on {folder} ({len(decks)} decks x {RUNS} runs, thesis v{thesis.version}) ==\n")
    stable = 0
    final: dict[str, Verdict] = {}
    for d in decks:
        vs = [r.verdict.value for r in runs[d]]
        top, n = Counter(vs).most_common(1)[0]
        final[d] = Verdict(top)
        stable += n == RUNS
        spread = {}
        for rid in [r.id for r in thesis.rules]:
            s = [x.score for r in runs[d] for x in r.rule_scores if x.rule_id == rid and x.score is not None]
            if len(s) > 1 and max(s) - min(s) >= 2:
                spread[rid] = s
        nh = sum(r.needs_human for r in runs[d])
        print(f"{d[:42]:42s} {' / '.join(vs):22s}" + (f" scores moved by 2+: {spread}" if spread else "")
              + (f" NEEDS HUMAN x{nh}" if nh else ""))
    consistency = stable / len(decks)

    # ---- 2. sensitivity: which decks state a $ round, and should flip under a Series B-only thesis?
    # This test rewrites the default thesis's round-size rule, so it only runs on that thesis.
    usd = ({d: facts[d].round_size_usd_m.value for d in decks if facts[d].round_size_usd_m.value}
           if thesis.is_default else {})
    if not thesis.is_default:
        print("\nSensitivity: skipped (only defined for the default thesis, config/thesis.md)")
    var = variant_thesis(thesis) if usd else None
    with ThreadPoolExecutor(5) as pool:
        var_out = dict(zip(usd, pool.map(lambda d: screener.screen(facts[d], pages[d], date[d], var), usd)))
    if usd:
        print(f"\nSensitivity: rewrite R5 from 'seed, $500k-$5M' to 'Series B+, $15M-$50M'")
    sens_ok = 0
    for d, size in usd.items():
        expect_fail_orig, expect_fail_var = not (0.5 <= size <= 5), not (15 <= size <= 50)
        got_orig = sum(gate_failed(r) for r in runs[d]) > RUNS / 2
        got_var = gate_failed(var_out[d])
        ok = got_orig == expect_fail_orig and got_var == expect_fail_var
        sens_ok += ok
        print(f"  {d[:40]:40s} ${size:g}M  seed thesis: {'gate FAIL' if got_orig else 'gate ok'}"
              f"  -> Series B thesis: {'gate FAIL' if got_var else 'gate ok'}   {'OK' if ok else 'WRONG'}")
    sensitivity = sens_ok / len(usd) if usd else 1.0

    # ---- 3. agreement with your verdicts
    agreement = None
    vpath = folder / "verdicts.jsonl"
    if vpath.exists():
        mine = {json.loads(l)["deck"]: json.loads(l) for l in vpath.read_text(encoding="utf-8").splitlines() if l.strip()}
        both = [d for d in decks if d in mine]
        hit = 0
        print(f"\nAgreement with your verdicts ({len(both)} decks):")
        for d in both:
            yours, ours = mine[d]["verdict"], final[d].value
            hit += yours == ours
            costly = yours == "meet" and ours == "pass"
            print(f"  {d[:40]:40s} you: {yours:5s} screener: {ours:5s} {'' if yours == ours else ('  <- COSTLY: it would Pass your Meet' if costly else '  <- differs')}"
                  + f"\n      why: {runs[d][0].verdict_reason}")
        agreement = hit / len(both) if both else None
    else:
        print("\nAgreement: skipped (no verdicts.jsonl yet; fill verdicts.xlsx, then"
              " `python -m evals.data.verdict_sheet build " + str(folder) + "`)")

    results_file(folder, "screen_results", thesis).write_text("\n".join(
        json.dumps({"deck": d, "runs": [r.model_dump(mode="json") for r in runs[d]]}, ensure_ascii=False)
        for d in decks) + "\n", encoding="utf-8")

    print("\n" + "-" * 60)
    print(f"consistency     {consistency:6.1%}  {'PASS' if consistency >= BARS['consistency'] else 'FAIL'} (bar {BARS['consistency']:.0%}: same verdict all {RUNS} runs)")
    print(f"sensitivity     {sensitivity:6.1%}  {'PASS' if sensitivity >= BARS['sensitivity'] else 'FAIL'} (bar 100%, {len(usd)} decks with a $ round)")
    if agreement is not None:
        print(f"agreement       {agreement:6.1%}  {'PASS' if agreement >= BARS['agreement'] else 'FAIL'} (bar {BARS['agreement']:.0%})")
    print(f"API usage       {dict(llm.USAGE)}")
    passed = consistency >= BARS["consistency"] and sensitivity >= BARS["sensitivity"] and (
        agreement is None or agreement >= BARS["agreement"])
    print(f"\nRESULT: {'PASS' if passed else 'FAIL'}" + ("" if agreement is not None else " (agreement not yet tested)"))
    return passed


def agreement_only(folder: str, thesis_path: str | None = None) -> bool:
    """Your verdicts vs the screener's saved majority verdicts. Pure code, no API."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from evals.backtest import majority_screen
    folder = Path(folder)
    read = lambda p: [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not (folder / "verdicts.jsonl").exists():
        sys.exit("No verdicts.jsonl: fill verdicts.xlsx, then `python -m evals.data.verdict_sheet build " + str(folder) + "`")
    mine = {r["deck"]: r["verdict"] for r in read(folder / "verdicts.jsonl")}
    ours = {r["deck"]: majority_screen(r["runs"]) for r in read(results_file(folder, "screen_results", load_thesis(thesis_path)))}
    both = [d for d in ours if d in mine]
    hit = 0
    for d in both:
        y, o = mine[d], ours[d].verdict.value
        hit += y == o
        tag = "" if y == o else ("  <- COSTLY: it would Pass your Meet" if y == "meet" and o == "pass" else "  <- differs")
        print(f"{d[:40]:40s} you: {y:5s} screener: {o:5s}{tag}\n      why: {ours[d].verdict_reason}")
    agreement = hit / len(both) if both else 0.0
    print(f"\nagreement {agreement:.1%} over {len(both)} decks: {'PASS' if agreement >= BARS['agreement'] else 'FAIL'} (bar {BARS['agreement']:.0%})")
    return agreement >= BARS["agreement"]


if __name__ == "__main__":
    args = [a for a in strip_thesis_arg(sys.argv[1:]) if not a.startswith("--")]
    if len(args) != 1:
        sys.exit("usage: python -m evals.screen_eval <deck folder> [--agreement-only] [--thesis <file>]")
    run = agreement_only if "--agreement-only" in sys.argv else main
    sys.exit(0 if run(args[0], thesis_arg()) else 1)

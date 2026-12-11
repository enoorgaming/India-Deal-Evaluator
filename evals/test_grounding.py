"""Proves the grounding guard works, without calling any API.

The real model made no citation mistakes on our test decks, so the guard never
fired in the eval. A guard you've never seen fire is a guard you don't know
works, so here we plant a fake value and check the guard throws it out.

Run:  python -m evals.test_grounding
"""

from pathlib import Path

from evaluator.contracts import Cited
from evaluator.modules import deck_reader as d

pdf = Path(__file__).parent / "data" / "decks" / "stackops.pdf"
pages = d.load_pages(pdf.read_bytes())
facts = d._empty("test").model_copy(update={
    "unreadable": None,
    "revenue_inr_cr_annual": Cited(value=10.0, page=2, quote="Revenue: ₹10 Cr ARR"),     # invented
    "round_size_usd_m": Cited(value=2.5, page=3, quote="Raising a $2.5M seed round"),   # real, wrong page
    "team": Cited(value="ex-Google", page=3, quote="Kartik Rao, CEO: ex-Google SRE, 9 years"),  # real
})
out = d.verify(facts, pages)
assert out.unverified_fields == ["revenue_inr_cr_annual"], out.unverified_fields
assert out.revenue_inr_cr_annual.value is None
assert out.round_size_usd_m.value == 2.5 and out.team.value == "ex-Google"
print("PASS: guard dropped the invented revenue and kept the two real facts")

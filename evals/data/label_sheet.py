"""The labelling sheet for real decks: make it, then turn it into labels.jsonl.

    python -m evals.data.label_sheet make  evals/data/real_decks   # creates labels.xlsx
    python -m evals.data.label_sheet build evals/data/real_decks   # labels.xlsx -> labels.jsonl

Then score the deck reader on your labels:
    python -m evals.deck_eval evals/data/real_decks
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

# (field, kind, header shown in the sheet, help text)
FIELDS = [
    ("company", "text", "Company", "Company name as the deck writes it"),
    ("sector", "text", "Sector", "Industry in 1-3 words, e.g. fintech | payments. Use | for alternatives"),
    ("stage", "text", "Stage", "As the deck says: idea, pre-seed, seed, Series A... NA if the deck doesn't say"),
    ("round_size_inr_cr", "number", "Round size ₹ crore", "ONLY if the deck states it in ₹. Convert lakh to crore (50 lakh = 0.5). NA if only in $ or not stated"),
    ("round_size_usd_m", "number", "Round size $ million", "ONLY if the deck states it in $. $500k = 0.5. NA if only in ₹ or not stated"),
    ("revenue_inr_cr_annual", "number", "Revenue ₹ crore / year", "NET revenue, annual, in ₹ crore. Monthly x 12. NA if only in $, or not stated. Never GMV"),
    ("gmv_inr_cr_annual", "number", "GMV ₹ crore / year", "Annual GMV in ₹ crore. Monthly x 12. NA if not stated"),
    ("growth", "text", "Growth", "A growth figure as written, e.g. 30% MoM. NA if none"),
    ("monthly_burn_inr_lakh", "number", "Burn ₹ lakh / month", "Monthly burn in ₹ lakh (1 crore = 100 lakh). NA if not stated"),
    ("customers", "text", "Customers", "A key word or number about customers/users, e.g. 2,000 | 2000"),
    ("team", "text", "Team", "One or two words that must appear, e.g. IIT | Amazon"),
    ("location", "text", "Location (HQ)", "Where the company is based. NA if the deck doesn't say"),
    ("dpiit_recognised", "bool", "DPIIT recognised", "yes / no / NA. yes only if the deck says so"),
    ("market_focus", "text", "Market focus", "e.g. Tier 1 India | metros, or global | US. NA if not stated"),
]
EXTRA = [  # not scored now; collected once for the Module 5 backtest
    ("deck_date", "Deck date (YYYY-MM or year)", "When the deck was made. For the backtest later"),
    ("outcome", "Outcome today", "big_winner / decent / small / shut_down. For the backtest later"),
    ("outcome_source", "Outcome source link", "A link proving the outcome. For the backtest later"),
]


def make(folder: Path) -> None:
    decks = sorted(p.name for p in folder.glob("*.pdf"))
    wb = Workbook()
    ws = wb.active
    ws.title = "Labels"
    headers = ["Deck file"] + [h for _, _, h, _ in FIELDS] + [h for _, h, _ in EXTRA]
    helps = ["Don't edit"] + [t for *_, t in FIELDS] + [t for *_, t in EXTRA]
    ws.append(headers)
    bold, blue = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
    for i, (h, t) in enumerate(zip(headers, helps), start=1):
        c = ws.cell(row=1, column=i)
        c.font, c.fill, c.alignment = bold, blue, Alignment(wrap_text=True, vertical="top")
        c.comment = Comment(t, "label sheet")
        ws.column_dimensions[c.column_letter].width = 22
    ws.column_dimensions["A"].width = 44
    for d in decks:
        ws.append([d])
    yn = DataValidation(type="list", formula1='"yes,no,NA"', allow_blank=True)
    ws.add_data_validation(yn)
    col = 2 + [f for f, *_ in FIELDS].index("dpiit_recognised")
    yn.add(f"{ws.cell(row=2, column=col).coordinate}:{ws.cell(row=len(decks) + 1, column=col).coordinate}")
    ws.freeze_panes = "B2"

    how = wb.create_sheet("How to label")
    for line in [
        "How to label a deck",
        "",
        "1. Open the deck. Fill one row per deck, BEFORE running the deck reader on it.",
        "2. Write only what the deck says. If a fact isn't in the deck, write NA. Never leave a cell blank.",
        "3. Numbers: just the number, in the unit in the header. 50 lakh = 0.5 crore. $500k = 0.5. Monthly x 12 for annual.",
        "4. Don't convert currencies. If the deck only says $2M, the ₹ round size is NA.",
        "5. GMV is not revenue. If the deck only gives GMV, revenue is NA.",
        "6. Text: a word or two that must appear in the answer. Use | between acceptable options, e.g. fintech | payments.",
        "7. Hover over a column header to see its rule.",
        "8. The last three columns are for the backtest later. Fill them if you know, else leave blank.",
        "",
        "Why by hand? These labels are the answer key. If an AI fills them, we'd be grading the AI",
        "against another AI's guesses, and its mistakes (like converting $ to ₹) would count as right.",
    ]:
        how.append([line])
    how["A1"].font = Font(bold=True, size=14)
    how.column_dimensions["A"].width = 110
    out = folder / "labels.xlsx"
    wb.save(out)
    print(f"Wrote {out} with {len(decks)} decks")


def _parse(kind: str, raw, deck: str, field: str):
    if raw is None or str(raw).strip() == "":
        raise ValueError(f"{deck}: '{field}' is blank. Write NA if it isn't in the deck.")
    s = str(raw).strip()
    if s.upper() == "NA":
        return None
    if kind == "number":
        try:
            return float(s.replace(",", ""))
        except ValueError:
            raise ValueError(f"{deck}: '{field}' should be a number or NA, got {s!r}") from None
    if kind == "bool":
        if s.lower() not in ("yes", "no"):
            raise ValueError(f"{deck}: '{field}' should be yes, no or NA, got {s!r}")
        return s.lower() == "yes"
    return [w.strip() for w in s.split("|") if w.strip()]


def _cell_value(cell):
    """Excel stores a typed '70%' as 0.7 with a % format. Turn it back into '70%'."""
    v = cell.value
    if isinstance(v, (int, float)) and not isinstance(v, bool) and "%" in (cell.number_format or ""):
        return f"{v * 100:g}%"
    return v


def build(folder: Path) -> None:
    ws = load_workbook(folder / "labels.xlsx")["Labels"]
    rows, errors, skipped = [], [], []
    for cells_row in ws.iter_rows(min_row=2):
        r = [_cell_value(c) for c in cells_row]
        deck = r[0]
        if not deck:
            continue
        cells = r[1:1 + len(FIELDS)]
        if all(c is None or str(c).strip() == "" for c in cells):
            skipped.append(deck)  # not labelled yet: leave it out
            continue
        try:
            expected = {f: _parse(k, c, deck, f) for (f, k, _, _), c in zip(FIELDS, cells)}
        except ValueError as e:
            errors.append(str(e))
            continue
        extra = dict(zip([f for f, *_ in EXTRA], r[1 + len(FIELDS):]))
        rows.append({"deck": deck, "expected": expected, **{k: v for k, v in extra.items() if v}})
    for e in errors:
        print("FIX:", e)
    if errors:
        sys.exit(f"{len(errors)} problem(s) above; nothing written.")
    (folder / "labels.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False, default=str) for x in rows) + "\n", encoding="utf-8")
    print(f"Wrote labels.jsonl: {len(rows)} labelled decks" + (f", {len(skipped)} not labelled yet" if skipped else ""))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[1] not in ("make", "build"):
        sys.exit("usage: python -m evals.data.label_sheet {make|build} <deck folder>")
    {"make": make, "build": build}[sys.argv[1]](Path(sys.argv[2]))

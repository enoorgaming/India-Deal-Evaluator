"""Your verdict labels for Module 3: what YOU would decide on each deck.

    python -m evals.data.verdict_sheet make  evals/data/real_decks   # creates verdicts.xlsx
    python -m evals.data.verdict_sheet build evals/data/real_decks   # verdicts.xlsx -> verdicts.jsonl
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HEADERS = ["Deck file", "Deck date", "Your verdict", "Why, in one line", "Confidence"]


def make(folder: Path) -> None:
    labelled = [json.loads(l) for l in (folder / "labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    wb = Workbook()
    ws = wb.active
    ws.title = "Verdicts"
    ws.append(HEADERS)
    for i, w in enumerate([44, 12, 14, 70, 12], start=1):
        c = ws.cell(row=1, column=i)
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
        ws.column_dimensions[c.column_letter].width = w
    for row in labelled:
        ws.append([row["deck"], str(row.get("deck_date") or "")])
    n = len(labelled) + 1
    for col, options in (("C", "Meet,Track,Pass"), ("E", "High,Medium,Low")):
        dv = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{n}")
    ws.freeze_panes = "B2"

    how = wb.create_sheet("How to decide")
    for line in [
        "You are a Peak XV Surge partner on the DATE of the deck, with only the deck in front of you.",
        "",
        "1. Open config/thesis.md and read rules R1 to R7 and the verdict guide.",
        "2. For each deck: Meet, Track or Pass, plus one line on why.",
        "     Meet  = R5 fits, and at least two of R1 (founders), R2 (founder-market fit), R3 (market) are strong, no serious red flag.",
        "     Track = interesting but too early or missing evidence; you'd revisit at the next milestone.",
        "     Pass  = the round doesn't fit R5 ($500k to $5M), or weak on R1 to R3.",
        "3. Confidence: how sure you are. Low-confidence calls are the interesting ones.",
        "",
        "THE HARD PART: forget what happened next. You know Swiggy and Meesho became giants.",
        "A partner in 2014 didn't. Judge the deck, not the logo. If you can't un-know it,",
        "write that in 'Why' and mark Confidence Low. That's honest, and the backtest in",
        "Module 5 is where outcomes come in.",
        "",
        "R5 note: if the deck doesn't say how much they're raising, that's missing info, not a Pass.",
        "A deck raising $20M (ixigo, Series B) is a Pass on fit for a seed fund, however good it is.",
    ]:
        how.append([line])
    how.column_dimensions["A"].width = 120
    wb.save(folder / "verdicts.xlsx")
    print(f"Wrote {folder / 'verdicts.xlsx'} with {len(labelled)} decks")


def build(folder: Path) -> None:
    ws = load_workbook(folder / "verdicts.xlsx")["Verdicts"]
    rows = []
    for deck, date, verdict, why, conf in ws.iter_rows(min_row=2, max_col=5, values_only=True):
        if not deck or not verdict:
            continue
        v = str(verdict).strip().lower()
        if v not in ("meet", "track", "pass"):
            sys.exit(f"{deck}: verdict must be Meet, Track or Pass, got {verdict!r}")
        rows.append({"deck": deck, "deck_date": date, "verdict": v, "why": why, "confidence": conf})
    (folder / "verdicts.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, default=str) for r in rows) + "\n", encoding="utf-8")
    print(f"Wrote verdicts.jsonl with {len(rows)} verdicts")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("make", "build"):
        sys.exit("usage: python -m evals.data.verdict_sheet {make|build} <deck folder>")
    {"make": make, "build": build}[sys.argv[1]](Path(sys.argv[2]))

"""Load a fund thesis (markdown) into rules plus the settings code decides with.

The thesis is configuration, not code. A partner edits the markdown; the screener
reads whatever rules are there and must cite them by id. To screen for another
fund, copy a thesis file into config/theses/ and pass --thesis to the commands.

Which file is used, in order:
  1. the path passed in (e.g. from --thesis on the command line),
  2. the THESIS_FILE environment variable,
  3. config/thesis.md (the default: our Peak XV Surge reading).
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "config" / "thesis.md"
THESES_DIR = ROOT / "config" / "theses"


class Rule(BaseModel):
    id: str
    text: str


class Settings(BaseModel):
    """The '## Decision settings' section: how code turns rule scores into a verdict.
    Defaults are the original Peak XV Surge settings, so older files still work."""
    gate: str | None = "R5"            # a rule that is pass/fail on fit (stage, cheque); "none" for no gate
    gate_fail: int = 1                 # gate scored this or lower = Pass on fit
    core: list[str] = ["R1", "R2", "R3"]  # the rules that decide quality
    strong: int = 4                    # a score this or higher is strong
    weak: int = 2                      # a score this or lower is weak
    meet_needs: int = 2                # how many core rules must be strong for Meet
    round_usd_m: list[float] | None = None  # cheque range for the free code gate (CODE_GATE=1), e.g. [0.5, 5]


class Thesis(BaseModel):
    name: str
    version: str
    rules: list[Rule]
    settings: Settings
    path: str
    raw: str  # the full file, given to the LLM as context

    @property
    def label(self) -> str:
        return f"{self.name} (v{self.version})"

    @property
    def is_default(self) -> bool:
        return Path(self.path).resolve() == DEFAULT_PATH.resolve()


def _settings(raw: str) -> Settings:
    sec = re.search(r"^## Decision settings\s*$(.*?)(?=^## |\Z)", raw, re.M | re.S)
    if not sec:
        return Settings()
    vals = dict(re.findall(r"^-\s*([A-Za-z ]+?)\s*:\s*(.+?)\s*$", sec.group(1), re.M))
    vals = {k.strip().lower().replace(" ", "_"): v for k, v in vals.items()}
    out: dict = {}
    if "gate" in vals:
        out["gate"] = None if vals["gate"].lower() in ("none", "-", "") else vals["gate"].split()[0]
    if "core" in vals:
        out["core"] = re.findall(r"R\d+", vals["core"])
    if "round_usd_m" in vals:
        nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", vals["round_usd_m"])][:2]
        out["round_usd_m"] = nums if len(nums) == 2 else None
    for k in ("gate_fail", "strong", "weak", "meet_needs"):
        if k in vals:
            out[k] = int(re.match(r"\d+", vals[k]).group())
    return Settings(**out)


def resolve(path: str | Path | None = None) -> Path:
    p = Path(path or os.environ.get("THESIS_FILE") or DEFAULT_PATH)
    if not p.exists() and (THESES_DIR / p).exists():  # allow just the file name
        p = THESES_DIR / p
    if not p.exists() and (THESES_DIR / f"{p}.md").exists():
        p = THESES_DIR / f"{p}.md"
    if not p.is_absolute():
        p = (Path.cwd() / p) if (Path.cwd() / p).exists() else (ROOT / p)
    return p


def load_thesis(path: str | Path | None = None) -> Thesis:
    p = resolve(path)
    raw = p.read_text(encoding="utf-8")
    version = re.search(r"Version:\s*(\S+)", raw)
    title = re.search(r"^# (.+)$", raw, re.M)
    rules: list[Rule] = []
    # A rule starts with "R<n>." and runs until the next rule or heading.
    for m in re.finditer(r"^(R\d+)\.\s+(.*?)(?=^R\d+\.|^## |\Z)", raw, re.M | re.S):
        rules.append(Rule(id=m.group(1), text=" ".join(m.group(2).split())))
    if not rules:
        raise ValueError(f"No rules (R1., R2., ...) found in {p}")
    s = _settings(raw)
    ids = {r.id for r in rules}
    bad = [r for r in [s.gate, *s.core] if r and r not in ids]
    if bad:
        raise ValueError(f"Decision settings in {p} name rules that don't exist: {bad}")
    if s.meet_needs > len(s.core):
        raise ValueError(f"meet needs {s.meet_needs} strong core rules but only {len(s.core)} are core")
    name = re.sub(r"\s*\(v[^)]*\)\s*$", "", title.group(1)).strip() if title else p.stem
    return Thesis(name=name, version=version.group(1) if version else "unknown",
                  rules=rules, settings=s, path=str(p), raw=raw)


def results_file(folder: Path, base: str, thesis: Thesis) -> Path:
    """Saved screener/advocate results are per thesis: screen_results.jsonl for the
    default, screen_results.<file name>.jsonl for any other, so funds never mix."""
    return folder / (f"{base}.jsonl" if thesis.is_default else f"{base}.{Path(thesis.path).stem}.jsonl")


def thesis_arg(argv: list[str] | None = None) -> str | None:
    """Reads --thesis <file> or --thesis=<file> from the command line."""
    argv = sys.argv if argv is None else argv
    for i, a in enumerate(argv):
        if a.startswith("--thesis="):
            return a.split("=", 1)[1]
        if a == "--thesis" and i + 1 < len(argv):
            return argv[i + 1]
    return None


def strip_thesis_arg(argv: list[str]) -> list[str]:
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        if a == "--thesis":
            skip = True
            continue
        if not a.startswith("--thesis="):
            out.append(a)
    return out


if __name__ == "__main__":  # python -m evaluator.thesis [file]: check a thesis file parses
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t = load_thesis(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"{t.label}  from {t.path}\nRules: {', '.join(r.id for r in t.rules)}\nDecision settings: {t.settings.model_dump()}")
    for f in sorted(THESES_DIR.glob("*.md")) if THESES_DIR.exists() else []:
        print(f"Also available: --thesis {f.stem}")

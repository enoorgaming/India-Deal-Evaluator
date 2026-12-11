"""Build a demo inbox for the review app: 20 emails from the triage test set plus
one pitch email for each real deck you labelled.

    python -m evals.data.build_demo_inbox

The pitch emails are made up (sender addresses use the reserved .example domain);
only the attached decks are real. Every email body is deliberately plain, so the
facts the app shows come from the deck, not from the email.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PICK = ["e01", "e02", "e03", "e04", "e05", "e06", "e07", "e08",
        "e009", "e015", "e024", "e027", "e031", "e036", "e041", "e046", "e051", "e058", "e066", "e075"]
TEMPLATES = [
    ("{name}: our deck", "Hi, I'm one of the founders of {name}. Sharing our pitch deck, attached. We'd love 30 minutes with your team."),
    ("Raising: {name}", "Hello, we're raising our next round for {name}. Deck attached. Happy to walk you through it."),
    ("Fwd: {name} deck", "Forwarding the {name} deck from a founder I know well. Worth a look? Happy to intro."),
]


def main() -> None:
    triage = {json.loads(l)["input"]["id"]: json.loads(l)["input"]
              for l in (HERE / "triage_100.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    emails = [triage[i] for i in PICK if i in triage]
    labels = [json.loads(l) for l in (HERE / "real_decks" / "labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for n, row in enumerate(labels):
        deck = row["deck"]
        name = (row["expected"].get("company") or [re.split(r"[ '’-]", deck)[0]])[0]
        subj, body = TEMPLATES[n % len(TEMPLATES)]
        slug = re.sub(r"[^a-z0-9]", "", name.lower())
        emails.append({"id": f"d{n + 1:02d}", "sender": f"founders@{slug}.example",
                       "subject": subj.format(name=name), "body": body.format(name=name), "attachments": [deck]})
    out = HERE / "demo_inbox.jsonl"
    out.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in emails) + "\n", encoding="utf-8")
    print(f"Wrote {len(emails)} emails to {out}")


if __name__ == "__main__":
    main()

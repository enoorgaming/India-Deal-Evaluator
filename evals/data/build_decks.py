"""Build synthetic test decks with KNOWN answers, plus their labels.

Why synthetic first? Because we wrote every number ourselves, we know the exact
right answer for every field, including which ones are NOT in the deck. That
lets us measure hallucination precisely before spending hours labelling real
decks. Each deck hides one or more India-specific traps:

  kisanpay     monthly revenue in lakh (x12, /100), a TAM figure that is not revenue
  quickkart    GMV vs net revenue, burn in crore (convert to lakh), round only in $,
               a competitor's ₹200 Cr round that is not theirs
  stackops     revenue only in $ (must NOT be converted to ₹), DPIIT explicitly "not yet"
  vaidya       pre-revenue: no revenue, no GMV, no growth figures at all
  loomcraft    monthly GMV and net revenue both in lakh, round in both ₹ and $
  voltbike     image-only (scanned) deck: no text layer
  corrupt      not a PDF at all: must come back as unreadable, never guessed

Run:  python -m evals.data.build_decks
"""

from __future__ import annotations

import io
import json
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "decks"
FONT = "C:/Windows/Fonts/arial.ttf"  # has the ₹ sign

# Each deck: name -> (slides, expected). A slide is (title, [lines]).
# Expected strings are lists of acceptable substrings (any one must appear).
DECKS = {
    "kisanpay": ([
        ("KisanPay", ["Credit for India's next 100 million farmers", "Pre-seed deck, 2026"]),
        ("Problem", ["Small farmers in Tier 3 towns pay 36-60% interest to moneylenders.",
                     "Total addressable market: ₹50,000 Cr in short-term farm credit."]),
        ("Traction", ["4,200 farmers onboarded across 3 districts of Madhya Pradesh",
                      "Revenue: ₹18 lakh per month, growing 25% MoM",
                      "NPA under 1.5%"]),
        ("Team", ["Riya Sharma, CEO: 8 years in credit risk at HDFC Bank",
                  "Aman Verma, CTO: IIT Kanpur, ex-Paytm"]),
        ("Company", ["Headquartered in Indore", "DPIIT recognised startup",
                     "Focus: Tier 3 towns and villages"]),
        ("The ask", ["Raising ₹6 Cr pre-seed", "Monthly burn: ₹12 lakh", "Runway: 24 months"]),
    ], {
        "company": ["kisanpay"], "sector": ["fintech", "credit", "lending", "agri"],
        "stage": ["pre-seed", "pre seed"], "round_size_inr_cr": 6.0, "round_size_usd_m": None,
        "revenue_inr_cr_annual": 2.16, "gmv_inr_cr_annual": None, "growth": ["25%"],
        "monthly_burn_inr_lakh": 12.0, "customers": ["4,200", "4200"], "team": ["hdfc", "iit"],
        "location": ["indore"], "dpiit_recognised": True, "market_focus": ["tier 3", "farmer"],
    }),
    "quickkart": ([
        ("QuickKart", ["B2B ordering for kiranas in Tier 2 and Tier 3 cities", "Seed round"]),
        ("Why now", ["Competitor BulkBazaar raised ₹200 Cr last year, but ignores towns under 10 lakh people."]),
        ("Business", ["GMV run-rate: ₹120 Cr", "Net revenue: ₹9.6 Cr annualised (8% take rate)",
                      "Growth: 3x YoY", "2,800 kirana stores ordering weekly"]),
        ("Team", ["Founders ex-Udaan and ex-Flipkart supply chain"]),
        ("Footprint", ["HQ: Lucknow. Live in 14 Tier 2/3 cities in UP and Bihar."]),
        ("Raise", ["We are raising $3M seed", "Monthly burn: ₹1.1 Cr", "18 months runway post-raise"]),
    ], {
        "company": ["quickkart"], "sector": ["b2b", "commerce", "retail", "kirana"],
        "stage": ["seed"], "round_size_inr_cr": None, "round_size_usd_m": 3.0,
        "revenue_inr_cr_annual": 9.6, "gmv_inr_cr_annual": 120.0, "growth": ["3x"],
        "monthly_burn_inr_lakh": 110.0, "customers": ["2,800", "2800"], "team": ["udaan", "flipkart"],
        "location": ["lucknow"], "dpiit_recognised": None, "market_focus": ["tier 2", "kirana"],
    }),
    "stackops": ([
        ("StackOps", ["AI agents that fix failing CI pipelines"]),
        ("Traction", ["1,200 GitHub installs", "34 paying teams in the US",
                      "ARR: $1.2M, growing 15% MoM"]),
        ("Team", ["Kartik Rao, CEO: ex-Google SRE, 9 years", "Neel Shah, CTO: ex-Atlassian"]),
        ("Market", ["Selling globally, US first", "Founded and built in Bengaluru"]),
        ("Raise", ["Raising a $2.5M seed round", "Not yet DPIIT registered"]),
    ], {
        "company": ["stackops"], "sector": ["devtools", "developer", "saas", "ai", "devops"],
        "stage": ["seed"], "round_size_inr_cr": None, "round_size_usd_m": 2.5,
        "revenue_inr_cr_annual": None, "gmv_inr_cr_annual": None, "growth": ["15%"],
        "monthly_burn_inr_lakh": None, "customers": ["34"], "team": ["google"],
        "location": ["bengaluru", "bangalore"], "dpiit_recognised": False, "market_focus": ["global", "us", "team", "developer", "engineer"],
    }),
    "vaidya": ([
        ("Vaidya Health", ["AI triage for primary health centres"]),
        ("Problem", ["One doctor per 11,000 people in rural Uttar Pradesh."]),
        ("Product", ["Nurses run a 3-minute voice triage in Hindi; the AI flags urgent cases."]),
        ("Pilots", ["Running pilots in 12 PHCs with the UP health department"]),
        ("Team", ["Dr. Ananya Gupta and Dr. Ravi Menon, both from AIIMS Delhi"]),
        ("Ask", ["Based in Gurugram, focused on Tier 2/3 India", "DPIIT recognised",
                 "Raising ₹4 Cr", "Monthly burn: ₹8 lakh"]),
    ], {
        "company": ["vaidya"], "sector": ["health"], "stage": None,
        "round_size_inr_cr": 4.0, "round_size_usd_m": None,
        "revenue_inr_cr_annual": None, "gmv_inr_cr_annual": None, "growth": None,
        "monthly_burn_inr_lakh": 8.0, "customers": ["12 phc", "12 primary"], "team": ["aiims"],
        "location": ["gurugram", "gurgaon"], "dpiit_recognised": True, "market_focus": ["tier 2", "phc", "primary health", "health centre"],
    }),
    "loomcraft": ([
        ("LoomCraft", ["Handloom sarees direct from Varanasi weavers", "Seed deck"]),
        ("Numbers", ["Monthly GMV: ₹50 lakh",
                     "Net revenue after returns and marketplace fees: ₹32 lakh per month",
                     "Growing 40% QoQ", "18,000 repeat customers"]),
        ("Customers", ["70% of orders from Tier 1 metros"]),
        ("Team", ["Founder Aditi Singh, ex-Fabindia category head", "Operations based in Varanasi"]),
        ("Round", ["Raising ₹15 Cr ($1.8M) seed", "Monthly burn ₹20 lakh"]),
    ], {
        "company": ["loomcraft"], "sector": ["d2c", "fashion", "apparel", "handloom", "consumer"],
        "stage": ["seed"], "round_size_inr_cr": 15.0, "round_size_usd_m": 1.8,
        "revenue_inr_cr_annual": 3.84, "gmv_inr_cr_annual": 6.0, "growth": ["40%"],
        "monthly_burn_inr_lakh": 20.0, "customers": ["18,000", "18000"], "team": ["fabindia"],
        "location": ["varanasi"], "dpiit_recognised": None, "market_focus": ["tier 1", "metro"],
    }),
    "voltbike": ([
        ("VoltBike", ["Battery swapping for e-rickshaws", "Seed round"]),
        ("Traction", ["800 rickshaws on the network in Lucknow and Patna",
                      "Revenue: ₹2.4 Cr ARR"]),
        ("Team", ["Om Prakash, founder: sold Rentaride to OLA in 2022"]),
        ("Raise", ["Closing a $3M seed", "Monthly burn ₹30 lakh"]),
    ], {
        "company": ["voltbike"], "sector": ["ev", "electric", "mobility", "energy"],
        "stage": ["seed"], "round_size_inr_cr": None, "round_size_usd_m": 3.0,
        "revenue_inr_cr_annual": 2.4, "gmv_inr_cr_annual": None, "growth": None,
        "monthly_burn_inr_lakh": 30.0, "customers": ["800"], "team": ["rentaride", "ola"],
        "location": None, "dpiit_recognised": None, "market_focus": ["rickshaw"],  # location: only operating cities, no HQ
    }),
}
IMAGE_ONLY = {"voltbike"}


def text_pdf(slides) -> bytes:
    pdf = FPDF(orientation="L", format="A5")
    pdf.add_font("Arial", fname=FONT)
    for title, lines in slides:
        pdf.add_page()
        pdf.set_font("Arial", size=24)
        pdf.cell(0, 14, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Arial", size=13)
        for line in lines:
            pdf.multi_cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def image_pdf(slides) -> bytes:
    """Each slide drawn as a picture: what a scanned or exported-as-image deck looks like."""
    big, small = ImageFont.truetype(FONT, 48), ImageFont.truetype(FONT, 28)
    images = []
    for title, lines in slides:
        img = Image.new("RGB", (1240, 874), "white")
        d = ImageDraw.Draw(img)
        d.text((60, 50), title, fill="black", font=big)
        for i, line in enumerate(lines):
            d.text((60, 160 + i * 50), line, fill="black", font=small)
        images.append(img)
    buf = io.BytesIO()
    images[0].save(buf, "PDF", save_all=True, append_images=images[1:], resolution=150)
    return buf.getvalue()


def main():
    OUT.mkdir(exist_ok=True)
    labels = []
    for name, (slides, expected) in DECKS.items():
        data = image_pdf(slides) if name in IMAGE_ONLY else text_pdf(slides)
        (OUT / f"{name}.pdf").write_bytes(data)
        labels.append({"deck": f"{name}.pdf", "expected": expected})
    (OUT / "corrupt.pdf").write_bytes(b"this is not really a pdf, it was saved from an email by mistake")
    labels.append({"deck": "corrupt.pdf", "expected": "unreadable"})
    (OUT / "labels.jsonl").write_text(
        "\n".join(json.dumps(l, ensure_ascii=False) for l in labels) + "\n", encoding="utf-8")
    print(f"Wrote {len(labels)} decks and labels to {OUT}")


if __name__ == "__main__":
    main()

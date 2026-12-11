# How to label a deck

These are the same rules the deck reader follows (`evaluator/modules/deck_reader.py`).
If you change a rule here, change it there too, or the eval compares apples to oranges.

## Six rules that apply everywhere

1. **Only what the deck says.** Your own knowledge doesn't count ("I know Swiggy is in Bengaluru"). Not on a slide = **NA**.
2. **NA, never blank.** Blank means "I haven't labelled this yet."
3. **Latest actual figure, never projections.** Ignore "FY18E", "target", "we will reach". If only projections exist, write NA.
4. **Only numbers written on the slide** (in text or as a chart label). Don't estimate from a bar's height.
5. **Never convert currencies.** A $ figure never goes in a ₹ column, and the reverse.
6. **Market size (TAM/SAM/SOM) goes nowhere.** It isn't revenue, GMV or round size.

## Unit cheat sheet

| Deck says | You write |
|---|---|
| ₹50 lakh | 0.5 (crore) |
| ₹1 billion | 100 (crore) |
| ₹2.5 crore per month | 30 (crore per year: x 12) |
| ₹10 crore per quarter | 40 (crore per year: x 4) |
| ₹1.1 crore burn per month | 110 (lakh per month) |
| $500k | 0.5 (million) |
| $1.2 billion | 1200 (million) |
| "Raising $1-1.5M" | 1.5 (the higher number) |

## The 14 fields

| # | Field | What it means | Write NA when |
|---|---|---|---|
| 1 | Company | The company's name | never: it is always there |
| 2 | Sector | The industry in 1-3 words. The ONE field you may judge yourself from what they do. Give options: `fintech \| payments` | never |
| 3 | Stage | The round as the deck names it: angel, pre-seed, seed, Series A, B... | the deck doesn't name the round |
| 4 | Round size ₹ crore | How much they're raising, if stated in ₹ | it's only in $, or not stated |
| 5 | Round size $ million | How much they're raising, if stated in $ | it's only in ₹, or not stated |
| 6 | Revenue ₹ crore/year | Net revenue (what the company keeps), annual, in ₹ | only in $, only GMV, only projections, or not stated |
| 7 | GMV ₹ crore/year | Total value of everything sold through the platform, annual, in ₹ | not stated, or only in $ |
| 8 | Growth | A growth figure as written, e.g. `30% MoM`. Several? Pick the headline one; options with `\|` | no growth figure |
| 9 | Burn ₹ lakh/month | Monthly cash burn | not stated (runway alone isn't burn) |
| 10 | Customers | A distinctive number or word about users/customers: `2,000 \| 2000` | no customer or user figure |
| 11 | Team | 1-2 words from the founders' background that should appear: `IIT \| Amazon` | no team slide/background |
| 12 | Location (HQ) | The city where the company is BASED | the deck only lists cities it operates in |
| 13 | DPIIT recognised | yes / no only if the deck says so | almost always (and always for pre-2016 decks: DPIIT recognition started in 2016) |
| 14 | Market focus | Who they sell to: `metros \| Tier 1`, `Tier 2 \| Tier 3`, `global \| US` | the deck doesn't say |

## Revenue vs GMV, the most common trap

If a marketplace sells ₹100 of goods and keeps ₹10 as commission: **GMV = ₹100, revenue = ₹10.**
Words that usually mean GMV: GMV, GTV, TPV, bookings, sales through platform, order value.
Words that usually mean revenue: revenue, net revenue, take, commission income, ARR, MRR.
ARR and "run-rate" already are annual figures: don't multiply them.
Several months shown (e.g. Jan ₹10L, Feb ₹12L, Mar ₹15L)? Take the LATEST month x 12 (here 15 lakh x 12 = 1.8 crore), never the average.

## Text fields: how they're scored

The eval checks whether ANY of your options appears inside the reader's answer. So write a short,
distinctive piece (`IIT`, not `Founders from IIT Bombay with 10 years of experience`), and add
options with `|` for different spellings (`Bengaluru | Bangalore`).

## Old decks

Many decks here are from 2012-2016. Expect lots of NA: no DPIIT, often no round size or burn.
That's fine: a correct NA scores exactly as well as a correct number, and it's where an AI is most
tempted to make something up.

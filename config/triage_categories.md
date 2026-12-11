# Inbox triage categories (v1)

The triage module sorts every email into exactly one category. Both the AI and
the person labelling eval data follow these definitions, so if a definition
changes, relabel the eval set too.

- **deal_inbound**: a founder (or co-founder) writes directly about their OWN
  company, to raise money or get a meeting with the fund. A deck or the word
  "raising" is not required: "Would love 20 minutes to show what we're building"
  from a founder counts. Includes follow-ups on a pitch they already sent.
- **warm_intro**: a third person (friend, angel, another VC, accelerator, a
  portfolio founder) introduces or forwards a company that is not their own.
  A forwarded deck is a warm_intro, not a deal_inbound.
- **portfolio_founder**: a founder of a company the fund has ALREADY invested in
  writes about that company: investor updates, board matters, asks for help,
  bad news. Tell-tale signs: "our board", "as our investor", monthly updates.
- **lp**: limited partners or prospective LPs, fund administration, capital
  calls, fund reporting, family offices about investing IN the fund.
- **hiring**: someone applying for a job or internship at the fund, or a
  recruiter about fund roles.
- **other**: everything else: newsletters, event invites, vendors selling
  services, spam, media requests, and service providers (bankers, agencies) who
  are not founders pitching their own startup.

## When to say "needs human"
If two categories are genuinely plausible, pick the likelier one, give low
confidence, and say why. A human checks anything below the confidence floor.
Missing a real deal is the costliest mistake, so when an email might be a
founder pitching, lean toward deal_inbound.

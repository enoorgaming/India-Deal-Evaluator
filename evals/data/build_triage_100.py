"""Builds evals/data/triage_100.jsonl. Rows: (sender, subject, body, attachments, label)."""
import json, sys
from pathlib import Path

D, W, P, L, H, O = "deal_inbound", "warm_intro", "portfolio_founder", "lp", "hiring", "other"

smoke = [json.loads(l) for l in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if l.strip()]

rows = [
# ---------- deal_inbound: founders pitching their own company ----------
("neha@chaiwalla.co", "Chaiwalla x your fund", "Hi! I'm the co-founder of Chaiwalla, a cloud kitchen chain for chai and snacks across Pune. 14 outlets, ₹1.2 cr monthly revenue, EBITDA positive in 9 of them. We're putting together our seed round of $2M. Can we speak this week?", [], D),
("rahul.m@gmail.com", "Building the Stripe for Indian MSMEs", "Ex-Razorpay PM here. Left in March to build payments infra for 63 million MSMEs. 40 merchants live, ₹3 cr TPV last month. Would love your feedback and to explore if you'd back us.", ["Paysetu_Seed.pdf"], D),
("founders@vaidya.health", "20 min?", "We're two doctors from AIIMS building an AI triage tool for primary health centres in UP. Pilots in 12 PHCs. Could I get 20 minutes of your time next week?", [], D),
("aditi@loomcraft.in", "Following up on my note from last week", "Hi, just bumping my earlier email about LoomCraft (D2C handloom from Varanasi weavers). We've since crossed ₹50 lakh monthly GMV. Happy to share the data room.", [], D),
("kartik@stackops.dev", "Quick intro to StackOps", "Hey, quick intro to what we do: StackOps is an AI agent that fixes failing CI pipelines. 1,200 GitHub installs, 30 paying teams in the US. I'm the founder, based in Bengaluru. Open to a chat about our pre-seed?", [], D),
("meghna@kidsmath.app", "Pitch: KidsMath", "Pitch attached. Vernacular maths learning app for classes 1 to 5, 2 lakh MAU, 38% D30 retention. Raising ₹8 cr.", ["KidsMath_Pitch.pptx"], D),
("s.iyer@graphene-labs.in", "Graphene coatings for EV batteries", "I'm a materials scientist (PhD, IISc) and founder of Graphene Labs. Our coating extends Li-ion cycle life by 30% in lab tests. We have an LOI from a Tier-1 auto supplier. Looking for our first institutional cheque.", ["GrapheneLabs_Overview.pdf"], D),
("vikram@truckbhai.com", "TruckBhai", "Namaste. Main Vikram, TruckBhai ka founder. Hum Tier 2 cities mein truck owners ko loads aur fuel credit dete hain. 3,000 trucks on platform. Aapse milna chahenge funding ke liye.", [], D),
("hello@nestaway2.in", "Re: Re: Next steps", "Thanks for the call on Tuesday. As promised, attaching our cohort retention data and the updated cap table. Let us know what else your team needs for IC.", ["cohorts.xlsx", "captable.pdf"], D),
("ankita@finly.money", "Would value your thoughts", "I'm building Finly, a credit card for gig workers using UPI cash-flow underwriting. We just got our NBFC partner signed. I know you've written about embedded credit; would value 15 minutes.", [], D),
("team@agrodrone.in", "AgroDrone: seed round open", "AgroDrone sprays 10,000 acres a month for sugarcane farmers in Maharashtra at ₹350/acre. DGCA certified. Seed round of ₹15 cr open, ₹5 cr committed by angels.", ["AgroDrone.pdf"], D),
("arnav@getsaathi.ai", "Saathi: AI companion for elderly", "Hi there, I'm Arnav, previously led growth at Swiggy Instamart. Building Saathi, a voice AI companion for elderly parents living alone. 4,000 families on waitlist. Pre-product. Would love to show you the demo.", [], D),
("mohit@b2bkirana.com", "Opportunity", "We digitise kirana procurement in Tier 3 towns. Revenue ₹22 cr run-rate, GMV ₹140 cr. We are looking for strategic investors for our next round.", ["B2BKirana_IM.pdf"], D),
("ritika@hirequick.in", "Can I show you HireQuick?", "HireQuick is a WhatsApp-based hiring tool for blue-collar roles. We place 900 delivery and warehouse workers a month. I'm the founder and we're hiring our first engineers too, but I'm writing because we'd love you as an investor.", [], D),
("founder@spacefarm.in", "Space-grown seeds startup", "We are a team of ex-ISRO engineers building microgravity seed experiments for agri companies. Two paid contracts. Would you be open to a conversation?", [], D),
("jay@legalbuddy.ai", "LegalBuddy AI: deck inside", "LegalBuddy drafts Indian contracts (rent, NDA, vendor) in 10 Indian languages. 18,000 documents generated, ₹9 lakh MRR. Deck inside. Raising $1.5M.", ["LegalBuddy_Deck.pdf"], D),
("priya@cliniq.in", "Your thesis on healthcare + CliniQ", "Read your partner's post on healthcare infra. We're CliniQ, a practice management SaaS for 2,000+ small clinics in South India, ₹4 cr ARR, growing 3x YoY. I'm the CEO. Would love to get on your radar for our Series A next year, and to meet now.", [], D),
("devansh@campusride.in", "Student founder, need guidance + funding", "I'm a final-year student at NIT Trichy and have built CampusRide, bike pooling for colleges. 6 campuses, 11k rides. Looking for pre-seed funding and guidance.", [], D),
("hello@reusepack.co", "ReusePack", "Reusable packaging-as-a-service for quick commerce. Pilot with one of the top 3 q-comm players. Co-founders from P&G and Zepto. Can we set up a call?", ["ReusePack.pdf"], D),
("om@voltbike.in", "Second-time founder, new company", "I sold my last company (Rentaride) to OLA in 2022. Now building VoltBike, battery swapping for e-rickshaws in Lucknow and Patna. 800 rickshaws on network. We are closing a $3M seed and have room for one more lead.", [], D),
("ceo@sutrafin.com", "Introduction - SutraFin", "Dear Sir/Madam, I'd like to introduce SutraFin, our wealth-tech platform for NRIs. AUM ₹180 cr. I'm the founder and we're seeking investment of ₹20 cr.", ["SutraFin_Teaser.pdf"], D),
("riya@kisanpay.in", "Re: KisanPay | Pre-seed deck", "Hi again, sharing an update since my last email: we've now disbursed ₹2 cr in loans with 1.4% NPA. Still keen to meet.", [], D),
("tanvi@moodboard.design", "Gen-AI interior design for Indian homes", "Moodboard turns a phone photo of your room into 3D interior options priced from local vendors. 12,000 downloads in 2 months without marketing. Solo founder for now, ex-Livspace design lead. Coffee in Bengaluru?", [], D),

# ---------- warm_intro: someone introducing a company that isn't theirs ----------
("ravi@angelnetwork.in", "Intro: Ravi <> Sana (FarmLink)", "Sana, meet Kabir, founder of FarmLink, who is building cold-chain for dairy co-ops. I invested in his angel round. Kabir, Sana is a partner at the fund. Over to you both.", [], W),
("partner@anothervc.com", "Thought of you for this one", "We passed because it's too early for our fund, but this team building AI for GST compliance is strong. Ex-Deloitte + IIT Delhi. Happy to connect if you're interested.", ["GSTGenie.pdf"], W),
("ananya@portco.in", "Intro to a founder friend", "Hey! My batchmate from IIM-A is building a B2B marketplace for auto parts. Super sharp. Can I make an intro? Deck attached with her permission.", ["PartsHub.pdf"], W),
("program@accelerator.org", "Cohort 9: three founders you should meet", "Sharing three companies from our latest cohort that fit your seed thesis: a carbon MRV platform, a nurse staffing app, and a vertical SaaS for jewellers. Let me know which ones you'd like intros to.", [], W),
("uncle.raj@yahoo.com", "My nephew's startup", "Beta, my nephew has started an app for booking pandits for pujas. He is very hardworking. Please do meet him once, I'll share his number.", [], W),
("karan@scoutnetwork.co", "Fwd: Seed deck - Medisure", "Forwarding this from a founder I met at a Delhi meetup. Health insurance for gig workers. Not my space but you might like it.", ["Medisure_Seed.pdf"], W),
("cfo@bigtechco.com", "Former colleague starting up", "A former colleague of mine (led payments at our company for 6 years) just left to start a cross-border payments company for Indian freelancers. I'd vouch for him. Want me to connect you two?", [], W),
("aman@founderfriend.com", "Double opt-in: EV charging founder", "Hey, checking before I intro: founder of ChargeGrid (EV charging for apartments, 120 societies in Gurgaon) is raising seed. OK to connect?", [], W),
("lp.contact@familyoffice.in", "Introduction to a company we like", "We are LPs in your fund and also invest directly. One of our portfolio companies, a D2C ayurveda brand, is raising. Would you like an introduction to the founder?", [], W),
("meera@angel.com", "Intro: Meera <> Dhruv (Kitab)", "Connecting you with Dhruv, building audiobooks in Indian languages. 1.2 lakh paying subs. Dhruv, the fund has backed similar consumer content plays.", [], W),
("tanya@syndicate.vc", "Co-invest opportunity", "We're leading a ₹10 cr seed in a deep-tech semiconductor design startup out of Hyderabad and have ₹3 cr of room. Thought it may suit your fund. Memo attached.", ["Semico_Memo.pdf"], W),
("prof.sharma@iitb.ac.in", "Student venture from my lab", "Two of my PhD students have spun out a startup on low-cost water quality sensors. I think they are ready to raise. May I connect you?", [], W),

# ---------- portfolio_founder: founders the fund already backs ----------
("ceo@quickhealth.in", "Q3 investor update", "Hi all, Q3 update: revenue ₹3.1 cr (up 22% QoQ), burn down to ₹55 lakh/month, 19 months runway. Asks: intros to hospital chains in Kerala.", ["Q3_update.pdf"], P),
("founder@tinyloans.in", "Need your advice before board meeting", "Before Thursday's board meeting, could we hop on a call? Our NBFC partner wants to renegotiate the FLDG terms and I want your view as our investor.", [], P),
("arjun@edstack.in", "Bad news - losing our largest customer", "Wanted you to hear it from me first: our largest school chain is churning at the end of the month, which is 30% of our ARR. Plan to discuss attached.", ["Recovery_plan.pdf"], P),
("nikhil@gopaisa.app", "Can you intro us to HDFC?", "As one of our investors, could you intro us to someone on HDFC's partnerships team? We're launching our co-branded card in Q1.", [], P),
("ops@ourportco.com", "Board deck for Dec 12", "Sharing the board deck for the Dec 12 meeting. Please review the ESOP pool expansion resolution in section 4.", ["Board_Dec12.pdf"], P),
("sneha@wellnest.in", "Bridge round - would you participate?", "Following our last board call: we're raising a ₹6 cr bridge from existing investors ahead of the Series A. Would the fund exercise its pro-rata?", [], P),
("rohan@cargocart.in", "Monthly update - November", "November: GMV ₹45 cr, take rate 4.2%, new CFO joined from Delhivery. We hit our hiring plan. Shoutout to your team for the CFO intro!", [], P),
("ceo@finbuddy.co", "Hiring help: VP Engineering", "We're hiring a VP Engineering and remember you offered help from your talent network. Can you share profiles? JD attached.", ["VP_Eng_JD.pdf"], P),
("varun@greenkart.in", "Term sheet from Series A lead", "We received a Series A term sheet from a top fund at a ₹400 cr pre. Would love to walk you through it before we sign, as you were our first investor.", ["TermSheet.pdf"], P),
("aisha@medlink.in", "Founder conflict - need help", "Things have gotten tense between my co-founder and me over equity. You've seen this before; could we talk privately this week?", [], P),

# ---------- lp ----------
("ir@pensionfund.org", "Annual LP meeting RSVP", "Confirming two attendees from our side for the annual LP meeting in Mumbai. Could you share the agenda and the FY26 audited financials?", [], L),
("anil@singhfamilyoffice.com", "Interested in Fund III", "Our family office is reviewing India VC allocations for next year. We'd like to understand Fund III's target size, minimum commitment and timeline.", [], L),
("fundadmin@trustee.in", "Capital call notice #7 - payment received", "This confirms receipt of capital call #7 contributions from 14 of 16 investors. Two remain outstanding; reminder letters attached.", ["Reminder_letters.pdf"], L),
("cio@endowment.edu", "Q3 fund report questions", "Thanks for the Q3 report. Could you explain the markdown on the edtech holdings and the change in TVPI from 1.8x to 1.6x?", [], L),
("compliance@sebi-advisors.in", "AIF quarterly filing for the fund", "Reminder that the quarterly AIF report for Category I VCF is due to SEBI by the 15th. Please share the portfolio valuation schedule.", [], L),
("hnwi.investor@gmail.com", "How can I invest in your fund?", "I'm a doctor in Chandigarh and follow your fund's work. What is the minimum ticket to become an LP, and is there a feeder for individuals?", [], L),
("ops@globalfof.com", "Side letter - MFN election", "Following the final close, please find our MFN election form for side letter provisions. Kindly countersign.", ["MFN_Election.pdf"], L),
("lps@fundofunds.sidbi.in", "Fund of Funds drawdown schedule", "Please share the drawdown schedule for the next four quarters for our records.", [], L),

# ---------- hiring ----------
("priyanka.k@gmail.com", "Application: Investment Analyst", "Dear team, I'm a CA with 2 years at EY Transaction Advisory and would love to be considered for the Investment Analyst opening. Resume attached.", ["Priyanka_CV.pdf"], H),
("recruiter@talentfirm.com", "Candidates for your Associate role", "Following our call, here are three shortlisted profiles for the Associate role. All have 3-5 years of banking or consulting.", ["Shortlist.pdf"], H),
("rohit.v@iimb.ac.in", "Summer internship at the fund", "I'm a first-year MBA at IIM Bangalore and would love to intern with your investment team this summer. I've written two sector notes on Indian SaaS, attached.", ["SaaS_notes.pdf", "Resume.pdf"], H),
("sakshi@outlook.com", "Platform team opening", "Saw the LinkedIn post about your Platform & Community manager role. I ran community at a 30k-member founder network. Would love to chat.", [], H),
("dev.candidate@gmail.com", "Following up on my interview", "Thanks for the second-round interview last Friday for the analyst position. Just checking on timelines for a decision.", [], H),
("campus@pec.edu.in", "Campus placement drive invitation", "We invite your fund to recruit from our 2027 graduating batch for analyst roles. Placement brochure attached.", ["Brochure.pdf"], H),
("ex.founder@gmail.com", "Exploring VC roles", "I shut down my startup last month after 4 years. I'd love to explore joining your team as an EIR or investor. I know the founder's side well.", ["CV_Exfounder.pdf"], H),
("hr.candidate@yahoo.com", "Offer letter query", "Thank you for the offer for the Investment Associate role. Could we discuss the joining date and the carry vesting terms?", [], H),
("design.intern@gmail.com", "Portfolio for design internship", "Hi! I'm a design student at NID and would love a design internship with your portfolio services team. My Behance is linked in my CV.", ["CV.pdf"], H),
("analyst.hopeful@gmail.com", "Cold email - would love to work with you", "I've built a deal-sourcing tool and an investment memo on Indian quick commerce to show how I'd contribute as an analyst. Any openings?", ["QCommerce_Memo.pdf"], H),

# ---------- other ----------
("events@techsummit.in", "Speaker invite: India SaaS Summit", "We'd be honoured to have your partner speak on the 'Seed investing in 2027' panel at India SaaS Summit, Feb 12, Bengaluru.", [], O),
("sales@deckdesign.studio", "Make your portfolio's pitch decks stand out", "We design investor-ready pitch decks for startups raising seed rounds. 200+ decks designed. Can we partner with your portfolio?", [], O),
("bd@fundraiseadvisors.in", "Mandate: Series B logistics company", "We are investment bankers mandated by a Series B logistics company raising $40M. Teaser attached. NDA required for the CIM.", ["Teaser.pdf"], O),
("newsletter@vcbrief.com", "VC Brief: 12 Indian startups raised $210M this week", "This week: a fintech raised $50M, two AI startups closed seed rounds, and more.", [], O),
("reporter@economictimes.com", "Comment for story on AI funding", "I'm writing a story on the seed funding slowdown in AI. Could your partner share a comment by 5pm today?", [], O),
("noreply@zoom.us", "Your meeting recording is ready", "The cloud recording of 'IC weekly' is now available.", [], O),
("offers@coworking.in", "Exclusive desk offer for your startups", "Get 30% off desks for your portfolio companies at our 12 coworking centres. Reply to claim.", [], O),
("prince.lottery@mail.ru", "You have won $5,000,000", "Dear beneficiary, your email has won. Send bank details to claim.", [], O),
("demoday@incubator.org", "Invitation: Demo Day, Jan 20", "12 startups will pitch live at our Demo Day. Investors can RSVP here. Lunch provided.", [], O),
("vendor@cloudcredits.com", "AWS credits for your portfolio", "We partner with VC funds to give portfolio companies up to $100k in cloud credits. Can we set up a quick call to onboard your fund?", [], O),
("finance@legalfirm.in", "Invoice #2291 for November", "Please find attached our invoice for legal services on the Fund III documentation.", ["Invoice_2291.pdf"], O),
("research@marketdata.co", "Free trial: private markets database", "Track every Indian startup round with our database. Start a 14-day free trial.", [], O),
("phd.student@iisc.ac.in", "Survey on VC decision making", "I'm researching how Indian VCs evaluate seed deals. Would you fill out a 10-minute survey?", [], O),
("admin@yourfund.com", "Office closed on Dec 25", "Reminder that the office will be closed on Dec 25. Happy holidays!", [], O),

# ---------- extra hard cases ----------
("sid@paperless.in", "hi", "hey, we met briefly at the Nasscom event. I run Paperless (e-invoicing for pharma distributors). We should catch up, I think there's something here for you.", [], D),
("gaurav@miningai.com", "Re: your tweet on deep tech", "Saw your tweet asking for deep tech founders. We use satellite data + ML to find mineral deposits; working with two state mining corporations. That's us. DMs closed so emailing.", [], D),
("contact@tiffinbox.in", "Partnership?", "We're TiffinBox, home-cooked meal subscriptions for working professionals in Hyderabad, 2,500 subscribers. We're exploring partnerships with investors who understand food. Let me know if interested.", [], D),
("cofounder@ruralbank.ai", "Application via your website form", "Submitting here too in case the form didn't go through. RuralBank AI: credit scoring for SHG women borrowers using voice notes. Pre-seed, 2 co-founders ex-Ujjivan.", ["RuralBankAI.pdf"], D),
("cto@shipfast.in", "Our CEO asked me to reach out", "Our CEO is travelling, so writing on behalf of the ShipFast founding team. We're raising a $1M pre-seed for our D2C logistics aggregator. Deck attached.", ["ShipFast.pdf"], D),
("isha@studio.vc", "Fwd: from a founder in our network - EV fleet SaaS", "See below, founder reached out to us but we don't do seed. Passing along in case it's a fit.", ["FleetOS.pdf"], W),
("rajiv@portfoliofounder.in", "Intro: you should meet my friend Pooja", "Pooja is building an HR tech product for factories, and I've seen her product up close. Would you be open to an intro? (Also, our board meeting is next week, see you there!)", [], W),
("mentor@tie.org", "Three founders from TiE mentoring", "I've been mentoring three founders this year who are now raising seed. One-pagers attached. Happy to make intros to any of them.", ["onepagers.pdf"], W),
("cfo@kirananet.in", "Audit query from our statutory auditors", "Our auditors need the fund's confirmation of our shareholding as of March 31 for KiranaNet. Could your finance team send it?", [], P),
("founder@deepcare.in", "We're shutting down", "It is with a heavy heart that I write to tell you, as our investors, that DeepCare will wind down by January. Detailed note on returning remaining capital attached.", ["Winddown.pdf"], P),
("treasury@insurer.com", "Commitment documents signed", "Attached are our signed subscription agreement and KYC documents for our ₹50 cr commitment to Fund III.", ["Subscription.pdf"], L),
("lp.relations@bank.com", "ESG questionnaire for LPs", "As part of our annual review, please complete the attached ESG questionnaire for your fund.", ["ESG.xlsx"], L),
("student@du.ac.in", "Would love to learn from you", "I'm a commerce student at SRCC and want to break into venture capital. Do you take part-time research interns? I can work for free to start.", [], H),
("growth@linkedinads.com", "Boost your fund's brand", "Want more founders to find your fund? Our VC branding packages start at $2,000/month.", [], O),
("founder.coach@gmail.com", "I help founders raise", "I'm a fundraising coach who has helped 40 founders raise seed rounds. I'd love to offer my services to your portfolio companies.", [], O),
]

assert len(smoke) + len(rows) == 100, len(smoke) + len(rows)
out = list(smoke)
for i, (s, subj, body, att, label) in enumerate(rows, start=len(smoke) + 1):
    out.append({"input": {"id": f"e{i:03d}", "sender": s, "subject": subj, "body": body, "attachments": att}, "expected": label})
Path(sys.argv[2]).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n", encoding="utf-8")
from collections import Counter
print(Counter(r["expected"] for r in out))

# Where to search, and how to spot fakes

Search worldwide. Priority: remote roles open to Kenya → Nairobi hybrid/onsite → hybrid abroad
with visa sponsorship → onsite abroad with sponsorship. Never bulk-scrape sites that forbid it
(LinkedIn, Glassdoor, Indeed). Use search results that link to the original posting, or read a page
the user has open in her own Chrome at a normal pace.

## 1. Remote, worldwide (top priority)
Accept only if the posting **explicitly** says: worldwide, anywhere, Africa, Kenya, EMEA (with Africa
included), "any time zone", or hiring through an Employer of Record (Deel, Remote.com, Oyster,
Rippling, Multiplier) that covers Kenya. A time-zone overlap East Africa Time can meet → `remote_timezone_only`.

| Kind | Sources |
|---|---|
| ATS boards (search with `site:`) | boards.greenhouse.io, jobs.lever.co, jobs.ashbyhq.com, apply.workable.com, jobs.smartrecruiters.com, teamtailor, recruitee, breezy.hr |
| Remote job boards | We Work Remotely, Remotive, Remote OK, Working Nomads, Himalayas, Jobgether (location: worldwide), Pangian, JustRemote, Remote.co, Wellfound (remote filter) |
| Remote accounting / finance | Remote finance roles at Deel, Remote.com, Oyster, Toptal Finance, Paro (check eligibility), Pilot.com, Bench (check), offshore accounting firms hiring in Africa |
| Remote data | Andela, Turing, Arc.dev, Toptal, Outlier / data-annotation work (contract), Kaggle jobs, DataJobs |
| Africa-focused remote | Africa-based startups (M-KOPA, Wave, Flutterwave, Paystack, Chipper Cash, Moniepoint, Kuda, Sun King, d.light, Twiga), Shortlist (shortlist.net) |
| International orgs (often remote/home-based) | UN Careers (careers.un.org), UNDP, UNICEF, WFP, World Bank, IFC, AfDB, ReliefWeb jobs, Devex, Impactpool |

Reject remote roles limited to US/UK/EU/Canada residents or requiring existing local work rights.

## 2. Nairobi hybrid / onsite
| Kind | Sources |
|---|---|
| Audit & advisory | KPMG Kenya, PwC Kenya, Deloitte East Africa, EY Kenya, Grant Thornton, BDO East Africa, Baker Tilly, RSM Eastern Africa, Mazars/Forvis Mazars, Crowe Erastus |
| Banks & fintech | KCB, Equity, NCBA, Absa, Stanbic, Co-op, I&M, DTB, Family Bank, Safaricom / M-PESA, Cellulant, M-KOPA, Pezesha, Kopo Kopo |
| Insurance & corporates | Britam, Jubilee, CIC, Old Mutual, Sanlam, EABL, BAT, Unilever, Bidco, Kenya Airways, KenGen, KPLC, Bamburi |
| NGOs / development | One Acre Fund, IDinsight, Living Goods, IRC, Save the Children, Gates Foundation, Mastercard Foundation, ILRI, ICRAF |
| Public sector (official .go.ke only) | psckjobs.go.ke, Central Bank of Kenya, KRA, KNBS, County Public Service Boards |
| Boards | ICPAK careers, BrighterMonday Kenya, MyJobMag Kenya, Fuzu, Corporate Staffing Services, Kenyan Jobs Hub (always follow through to the employer's page) |

## 3. Abroad with visa sponsorship (hybrid first, then onsite)
Requires explicit words: "visa sponsorship", "we sponsor work permits", "relocation package", etc.
Sources: Relocate.me, Landing.jobs, Welcome to the Jungle (sponsorship filter), Make it in Germany,
Gulf employer pages (UAE, Saudi Arabia, Qatar — confirm the employer provides the visa), UK Register of
Licensed Sponsors (gov.uk) and the Dutch IND recognised-sponsor list to confirm sponsors.

## Check every job before shortlisting
1. Apply link opens (no 404, not redirected to a general listing) on the employer's domain or a known
   ATS (greenhouse, lever, ashby, workable, smartrecruiters, myworkdayjobs, successfactors, taleo,
   icims, bamboohr, teamtailor, recruitee, breezy, jobvite, oraclecloud).
2. Still open and before the deadline.
3. The employer is real (own website, LinkedIn page, news coverage).
4. Location wording matches the tier you set.
5. Record it: `tracker.py verify-link ID --ok|--failed --note "..."`.

## Scam signals — skip and tell the user
- Any fee: application, training, medical, visa processing, registration, "refundable deposit".
- Contact only via WhatsApp/Telegram/Gmail/Yahoo, or a chat-only "interview".
- Asks for ID, passport, KRA PIN, bank or M-PESA details before an offer.
- Pay far above the market for the level, vague duties, "start tomorrow".
- Look-alike domains (e.g. `kpmg-careers-ke.com`), or a description copied from another company.
- Overseas recruitment agencies not accredited by Kenya's National Employment Authority (NEA).
- "Remote" jobs that need you to receive and forward money or goods.

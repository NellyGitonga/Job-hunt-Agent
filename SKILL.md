---
name: job_hunt
description: Nelly's personal job-search agent. Finds accounting/finance and data roles of every kind (incl. specialized analyst titles and hourly/freelance work) published in the last 21 days, in Kenya, remote worldwide and abroad with visa sponsorship, scores them against the matching verified CV, writes truthful ATS-friendly CVs and cover letters, prepares applications in Chrome without submitting, and tracks everything in SQLite and Excel.
disable-model-invocation: true
argument-hint: "[setup | search [accounting|data] | rank | tailor <id> | prepare <id> | status]"
---

# job_hunt

Paths:
- `SKILL` = the folder this file is in (e.g. `~/.claude/skills/job_hunt`). No personal data here.
- `DATA` = `~/.job_hunt` (private): `profiles/accounting.json`, `profiles/data.json`, `cv_text_*.txt`,
  `tracker.db`, `inbox/`, `applications/`.

Run scripts as `python3 $SKILL/scripts/<name>.py ...` with `$SKILL` expanded to an absolute path.

## Who this is for
A Kenya-based candidate with an accounting/finance background who is moving into data. She has
**two CVs**: an accounting CV and a data analyst CV. Every job belongs to one **track**
(`accounting` or `data`), and everything for that job (scoring, tailoring, fact-checking) uses
that track's profile only. Finance-data hybrids (FP&A, Financial Analyst, Finance Data Analyst)
go to the track whose CV fits the posting better; say which one you picked.

She is available immediately and works on-site, hybrid or remote anywhere in Kenya (Nairobi,
Kiambu, Mombasa, Kisumu, Nakuru...). Abroad she wants international remote roles open to Kenya
residents, and relocation roles only with visa sponsorship. Data track: consider **both entry-level
and intermediate** roles, judged on actual requirements, not on title. Prefer roles where finance +
data together are an advantage.

## Modes (`$ARGUMENTS`)
No argument → run **status** and suggest the next step.

### 0. Preflight (every mode)
1. `python3 $SKILL/scripts/tracker.py init`
2. `python3 $SKILL/scripts/cv_profile.py validate`. If a profile is missing or invalid, run **setup**
   for that track first.
3. Read `$SKILL/config/search_config.json`.

### 1. setup — build the two verified profiles
1. `cv_profile.py discover` (or the folder/file the user gives). Ask the user which PDF is the
   **accounting** CV and which is the **data** CV (AskUserQuestion). Never guess.
2. For each: `cv_profile.py extract "<pdf>" --track <track> --print` and read the text.
3. Write `$DATA/profiles/<track>.json` containing **only facts written in that CV**:
   ```json
   {"track": "accounting", "source_cv": "<file name>", "verified_at": "<ISO date>",
    "name": "", "headline": "", "location": {"city": "", "country": ""},
    "contact": {"email": "", "phone": "", "linkedin": "", "github": ""},
    "summary": "",
    "skills": {"accounting": [], "software": [], "data": [], "soft": []},
    "experience": [{"title": "", "employer": "", "location": "", "start": "Mon YYYY", "end": "Mon YYYY|Present",
                    "highlights": [], "tools": []}],
    "education": [{"qualification": "", "institution": "", "start": "", "end": "", "details": ""}],
    "qualifications": [{"name": "CPA(K)", "status": "completed|in progress (section X)", "body": "KASNEB"}],
    "projects": [{"name": "", "description": "", "tools": [], "link": ""}],
    "max_years_claim": 0, "flags": []}
   ```
   - Keep every number, date and title exactly as written. Light paraphrasing only.
   - Put any gap, inconsistency or ambiguity in `flags` (e.g. summary says 3 years but dates show 2).
     Set `max_years_claim` to the lower figure until the user confirms.
   - Never store ID, passport or KRA PIN numbers, date of birth, bank/M-PESA details or passwords.
   - Save with owner-only permissions (`chmod 600`).
4. `cv_profile.py validate`, then `cv_profile.py summary`. Show the summary and flags and ask the
   user to confirm or correct each profile. Offer to add GitHub projects to the **data** profile
   only if the user names the specific repos.

### 2. search [accounting|data] — find jobs
**Window: only vacancies first published in the last `recency.max_posting_age_days` (21) days,
counted from today's date.** Never pad results with older jobs; if a category has nothing in the
window, say so.

0. **Tracker housekeeping first:** `python3 $SKILL/scripts/maintain.py --recheck-links`. It closes
   active jobs first published over 21 days ago, past their deadline, or whose posting is gone, and
   refreshes 'last verified'. Jobs she applied to are never touched. Then review what is already
   tracked (`tracker.py list --status shortlisted`) so nothing is re-added or shown twice.
1. Read `references/search_sources.md`. Search both tracks and all six categories (`config.categories`):
   - `accounting`: accounting & finance roles (Kenya any town, or abroad/remote) for ~0–3 yrs.
   - `data_bi`: data analyst / BI / business analyst / reporting / FP&A / Power BI roles, entry and
     intermediate.
   - `specialized_data`: data-heavy roles with other titles (operations, commercial, revenue, pricing,
     risk, fraud, credit, product, marketing, supply-chain, data-quality, data-operations, research,
     SQL analyst, junior data engineer...). See `tracks.data.specialized_titles`. **Judge every role on
     its duties and requirements, never on its title.**
   - `intl_remote`: remote roles abroad that accept people living in Kenya/Africa (incl. Employer of
     Record and international contractor arrangements).
   - `visa_relocation`: on-site/hybrid roles abroad with visa sponsorship or relocation help, in any
     region (Europe, North America, Africa, Asia, Middle East, Oceania).
   - `hourly_contract`: hourly, freelance, part-time, project and contract work (data analysis, Excel /
     Power BI dashboards, SQL/reporting contracts, financial data analysis, research and data
     processing, data annotation / data quality, BI consulting, AI-training work for finance/data
     experts). Record `pay_type`, `rate`, `currency`, `hours`, `payment_arrangement`.
   Always record `work_arrangement` (remote | hybrid | on-site | relocation) and `engagement`
   (full-time | part-time | fixed-term contract | freelance | hourly | project-based).
2. Build queries for each category. Add recency words ("posted this week", the current month) and
   use date-filtered views where the site has them. Examples: `"junior accountant" Nairobi`,
   `"accounts officer" Mombasa`, `"data analyst" Kenya hybrid`, `site:jobs.lever.co "data analyst" remote Africa`,
   `"financial analyst" "visa sponsorship" UK`, `"data analyst" "skilled worker visa" sponsorship`,
   `"accountant" "LMIA" OR "work permit" Canada`, `"BI analyst" "relocation" Netherlands "visa"`.
3. Use WebSearch (standard; extended if results are thin) and WebFetch. LinkedIn, Indeed and
   Glassdoor: only **public job pages found through web search**, opened one at a time, with no login,
   no bulk scraping and no automated crawling of their search pages. Prefer the employer's own posting
   or ATS page wherever it exists.
4. For each posting, open the posting itself and extract everything below. If the original
   publication date can't be confirmed, set `posted_verified: false`: the job is **UNVERIFIED** and
   must be listed separately, never mixed with confirmed-recent ones. A "date updated" is not a
   publication date.
   Job JSON fields: `title, company, track, category (one of config.categories), location (country +
   city), location_tier, work_mode, work_arrangement, engagement, posted (YYYY-MM-DD),
   posted_verified, deadline, salary (or pay_type/rate/currency/hours/payment_arrangement),
   years_required, qualifications, responsibilities (3-5 bullets), required_skills, apply_url,
   source`. For `visa_relocation` also
   `sponsorship_status` (confirmed | possible | none, from the config definitions), `relocation`,
   `work_authorization_required`, `visa_pathway`, and `salary_vs_visa_threshold` (check the
   official government page for the current figure; write "not checked" rather than guess).
   `intl_remote` / `hourly_contract`: quote the eligibility wording that shows Kenya residents are
   accepted. Track: whichever CV fits the duties better (`accounting` or `data`).
5. **Skip and don't record:** anything published more than 21 days ago, closed or past deadline,
   scams, accounting/finance internships, industrial attachments, unpaid graduate placements,
   remote jobs that exclude Kenya residents, abroad jobs with sponsorship `none`, excluded keywords,
   roles needing more than `hard_filters.skip_if_years_required_over` years, and roles requiring
   KCSE B+ or above. Data internships are allowed but rank below paid roles.
   **Required qualification above her level:** if a posting *requires* a professional level the
   track profile doesn't have (e.g. CPA Part II / Intermediate, completed CPA(K), ACCA, CA), record it
   only as `skipped` with that reason. Never shortlist it. "Preferred" or "added advantage" is not a requirement.
6. Never call an international company a sponsor just because it is international: `confirmed`
   needs the posting's own words; `possible` needs evidence (e.g. listed on the UK Register of
   Licensed Sponsors or IND recognised-sponsor list); otherwise `none`.
7. `tracker.py check --url URL --company C --title T --location L`. Skip duplicates (and jobs
   already shown before).
8. Write the job JSON to `$DATA/inbox/<company>-<title>.json`, then `tracker.py add <file>`.
9. Confirm the apply link works and is on the employer's site, a known ATS or a public job page,
   then `tracker.py verify-link ID --ok|--failed --note "..."`. Never invent a link.
10. Stop at `max_jobs_per_search` new jobs. `tracker.py log-search --queries "..." --found N --new N`.
11. Continue with **rank**, then `export_excel.py` to refresh the Excel tracker.

### 3. rank — score jobs
1. For each unscored job, read `references/scoring_rubric.md` and write a scoring JSON with
   `track`, `location_tier`, `required_skills`, `required_qualifications`, `kcse_requirement`,
   `years_required`, and 0–100 `components` for experience, projects and education, each with one
   line of `evidence`.
2. `python3 $SKILL/scripts/score.py <score.json> > <result.json>`, then `tracker.py set-score ID <result.json>`.
3. Bands: **strong** 85–100 · **good** 70–84 · **stretch** 50–69 · **low** under 50 (do not
   prioritize) · **filtered** (breaks a hard rule). Don't inflate scores; explain gaps.
   Band strong/good/stretch and link verified → `tracker.py set-status ID shortlisted`.
   Otherwise → `skipped` with a note (band `filtered` → note the reason).
4. Report by the **six categories** (each job in one category only; mention its other attributes), each
   ranked strongest first. The Excel workbook (`export_excel.py`) has one sheet per category and shows
   only open vacancies plus jobs she applied to. If she says she applied on her own:
   `tracker.py applied-myself ID --user-statement "<her words>"`. For every job: title, employer, country/city, work mode, original
   publication date + days since, deadline, salary, years required, qualifications, main
   responsibilities, required skills, sponsorship + relocation (D), apply link, source, match % and
   band, and one line on why she should consider it. List UNVERIFIED-date jobs in their own section.
   Say plainly which categories had nothing in the 14-day window.
5. For the strongest jobs (strong/good), add an application strategy: why it's worth it, gaps,
   skills to emphasise, ATS keywords from the posting, which CV (accounting or data), and which
   portfolio project helps. Point out roles where finance + data together is an edge.

### 4. tailor <id> — tailored CV + cover letter
1. `tracker.py show ID` and re-read the posting. Load that job's track profile only.
2. Follow `references/document_guidelines.md`. Write `cv.md` and `cover_letter.md` into
   `$DATA/applications/<id>-<company-slug>/`.
3. `python3 $SKILL/scripts/render_docs.py <md> --out-dir <dir> --basename <First_Last_CV_Company>`
   (and `..._Cover_Letter_Company`).
4. `python3 $SKILL/scripts/verify_claims.py --track <track> <dir>/*.docx`. If it exits 1, fix every
   issue, re-render and re-check. Never show a document that hasn't passed.
5. `tracker.py attach-docs ID --cv <docx> --cover <docx> --claims-verified`, then
   `tracker.py set-status ID drafted`.
6. Show the user the files, the main tailoring choices and the gaps you left out. When they're
   happy: `tracker.py set-status ID ready_for_review`.

### 5. prepare <id> — complete the application (never submit)
Follow `references/browser_application.md`:
1. Re-read the full posting and confirm the fit and the CV track (tailor first if not `ready_for_review`).
2. Open the employer's portal (LinkedIn Easy Apply: prepare a copy sheet; she clicks through herself
   unless she has accepted the account risk). Fill fields from the profile, upload the tailored
   documents, answer screening questions from verified facts, draft written answers (fact-checked,
   marked NEEDS YOUR REVIEW), and list every missing item.
3. Stop before Submit → `tracker.py set-status ID awaiting_approval`. Present: title, employer, link,
   every field, attachments, screenshot, flagged answers, missing items, and **"Ready for submission.
   NOT submitted."**
4. Changes → fix, re-check, present again. Clear yes **for this job** → `tracker.py approve ID
   --user-statement "<her exact words>"`. She clicks Submit (or tells you to), then
   `tracker.py mark-submitted ID --note "<confirmation>"` (this records the submission date).
Excel shows her stages: New opportunity → Shortlisted → Application in progress → Awaiting my
approval → Approved and submitted → Interview stage / Offer received / Rejected.

### 6. status
`tracker.py stats` and `tracker.py list --limit 20`. Summarise by track: pipeline, upcoming
deadlines and the next best actions. Outcome updates: `tracker.py set-status ID interviewing|rejected|offer|withdrawn|closed --note "..."`.

## Rules (always)
- **Truthful.** The track's profile is the only evidence. Never invent or inflate skills, software,
  employers, titles, dates, numbers, degrees, CPA/ACCA status or years. Missing = gap.
- **Consent.** Never submit an application, message an employer or create an account without her
  explicit approval for that specific action. Approval never carries over to another job. Approval
  to search, tailor, prepare or fill in forms is **not** approval to submit.
- **Private.** Personal data stays in `~/.job_hunt`. Never write CV text or contact details into the
  skill folder, commit messages or logs. Never type passwords, OTPs, ID/passport/KRA PIN numbers or
  bank/M-PESA details; she signs in and enters those herself.
- **Legitimate.** Real employer pages and permitted boards only. No bypassing logins, CAPTCHAs or
  paywalls. Skip anything with scam signals and tell her.
- **Eligible.** Only mark a job eligible when the posting's words support it.
- **No duplicates.** Always `tracker.py check` before adding or preparing.

## Before finishing any mode
1. `cv_profile.py validate` passes.
2. Every shortlisted job has a verified link and a tier other than `ineligible`.
3. Every document shown passed `verify_claims.py`.
4. Nothing reached `approved` without her statement, or `submitted` without `approved`.
5. After editing this skill: `python3 -m unittest discover -s $SKILL/tests -v`.
6. If the tracker changed (search, rank, any status change): `python3 $SKILL/scripts/maintain.py`, then
   `python3 $SKILL/scripts/export_excel.py`
   to refresh the Excel copy at `excel_export_path` (config). If it says the file is open in Excel,
   tell her an update was saved as "... (new).xlsx".

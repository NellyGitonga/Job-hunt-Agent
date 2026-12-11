# Preparing an application (never submit without her explicit approval)

Goal: do all the work of an application, then stop at the final review screen so she decides.
Approval to search, tailor, prepare or fill in forms is **never** approval to submit.

## Before starting (all required)
- Job status is `ready_for_review`: she has seen and accepted the tailored CV (and cover letter if
  needed), and both passed `verify_claims.py`.
- The apply link is verified, and `tracker.py check` shows no earlier application to the same role.
- Re-read the full posting. If it has closed, changed materially, or now requires something she lacks
  (e.g. a higher CPA level), stop and tell her.

## Where to apply
- **Employer's own portal or ATS** (Greenhouse, Lever, Workday, SmartRecruiters, Ashby, Workable,
  emply, careers-page...): preferred. Fill it in Chrome as below.
- **Apply by email**: draft the email (subject as the posting asks, short body, attachments listed)
  and show it. She sends it from her own mailbox. Never send email for her.
- **Google/Microsoft Forms**: fill them in the same way and stop before Submit.
- **LinkedIn Easy Apply**: LinkedIn's user agreement forbids bots or automated tools for applying to
  jobs, and accounts get restricted for it. By default, prepare everything (tailored CV, cover letter,
  an answer for every question) as a copy sheet. She clicks through Easy Apply herself in her own
  session. Fill LinkedIn forms only if she has said she accepts that risk.

## Steps (Claude in Chrome)
1. Use the Claude in Chrome tools if available; otherwise use the manual hand-off below.
2. Open the verified `apply_url`. If it redirects to a different company or a look-alike domain, stop.
3. Account or sign-in needed → stop and ask her to sign in or create the account herself. Never type
   passwords, one-time codes or CAPTCHAs.
4. Fill only what her profile for this track supports: name, email, phone, city/country, LinkedIn,
   GitHub, work history (titles, employers, dates exactly as in the profile), education,
   qualifications (CPA(K) as "in progress, Foundation Level"). Upload the tailored CV and cover letter.
5. **Application questions:**
   - Factual screening questions (years of experience, tools used, degree, CPA status, availability
     "immediately"): answer from the profile only, never above `max_years_claim`.
   - Written questions ("Why this role?", "Describe a reconciliation you resolved"): draft an answer
     from her real experience and projects. Run the text through `verify_claims.py` like a document,
     and mark it **NEEDS YOUR REVIEW**.
   - Leave blank and list for her: expected salary, notice period if not "immediately",
     right-to-work / visa, references' contact details, diversity questions, "how did you hear
     about us" if unsure, and every consent / declaration / terms box (never tick these for her).
6. **Stop before the final Submit / Apply / Send button.** Do not click it.
7. `tracker.py set-status ID awaiting_approval --note "form filled, stopped before Submit"`.

## Present for approval (every time)
Show, for this one application:
- Job title, employer, application link, deadline.
- Every filled field with its value, the files attached, and a screenshot of the final review page.
- The answers marked NEEDS YOUR REVIEW, and the **missing items she must supply** (blank fields,
  documents not on file such as certificates or transcripts, references, ID numbers she types herself).
- A clear line: **"Ready for submission. NOT submitted."**
- The question: "Do you approve submitting application #ID to <Company>, <Title>?"

## Her answer
- **Changes requested** → `tracker.py set-status ID drafted` (documents) or stay in
  `awaiting_approval` (form answers). Make the corrections, re-run the fact-check, and present the
  whole application again. Ask for approval again.
- **Clear yes for this job** (e.g. "yes, submit #25") → `tracker.py approve ID --user-statement
  "<her exact words>"`. A yes for one job never covers another. "Go ahead and prepare them" or
  "looks good" without naming submission is not approval to submit.
- Then she clicks Submit herself (preferred), or, only if she has told you to, click it. Confirm the
  confirmation page or email appeared, then `tracker.py mark-submitted ID --note "<confirmation>"`.
  That records the submission date. Never record a submission that didn't happen.

## Never type
National ID, passport, KRA PIN, NHIF/SHA/NSSF numbers, bank or M-PESA details, date of birth,
passwords or one-time codes. If a form needs any of these, stop and hand over to her.

## Manual hand-off (no browser tools, email applications, LinkedIn by default)
Give her the apply link, the file paths of the tailored documents, a field-by-field copy sheet with
every answer, the NEEDS YOUR REVIEW answers and the missing items. Set `awaiting_approval`. After
she submits, record `approve` with her statement and `mark-submitted`.

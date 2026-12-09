# Filling in an application in Chrome (never submit)

## Before starting (all required)
- Job status is `ready_for_review`, the link is verified, and the documents passed the fact-check.
- She has reviewed the tailored CV and cover letter for this job.
- `tracker.py check` shows no earlier application to the same role.

## Steps
1. Use the Claude in Chrome tools if they are available. If not, skip to "Manual fallback".
2. Open the verified `apply_url`. If it redirects to a different company or a look-alike domain, stop.
3. Fill only what the profile supports: name, email, phone, city/country, LinkedIn, GitHub,
   work history, education, qualifications. Upload the tailored CV and cover letter.
4. Leave blank and list for her: salary expectation, notice period / start date, right to work,
   diversity questions, "how did you hear about us", custom essay questions. Never guess. Never tick
   consent or declaration boxes for her.
5. Sign-in or account creation needed → stop and ask her to sign in herself. Never type passwords,
   one-time codes or CAPTCHAs.
6. **Stop before the final Submit / Apply button.** Take a screenshot and show: the job, the URL,
   each filled field, the attached files, and the unanswered questions.
7. Ask: "Do you approve submitting application #ID to <Company> – <Title>?" Only a clear yes for
   this job counts.
8. Then: `tracker.py approve ID --user-statement "<her words>"`. She clicks Submit (preferred), or tells
   you explicitly to click it. Then `tracker.py mark-submitted ID --note "<confirmation>"`.

## Never type
National ID, passport, KRA PIN, NHIF/SHA/NSSF numbers, bank or M-PESA details, date of birth,
passwords or one-time codes. If a form needs any of these, stop and hand over to her.

## Manual fallback
Give her the apply link, the file paths, a field-by-field copy sheet and the open questions. She
submits; record approval and submission in the tracker afterwards.

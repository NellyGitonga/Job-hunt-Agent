# Tailored CV and cover letter rules

## Truthfulness (hard rules)
- Start from the profile for the job's track. Reword and reorder freely; never add.
- Keep every number exactly as written. Don't round up, combine, or move it to another role.
- Never state more years than `max_years_claim`.
- Never claim a qualification (CPA, ACCA...) as completed unless the profile says completed; if in
  progress, write the exact stage from the profile.
- A required skill she lacks stays out of the CV. The cover letter may say she is keen to learn it,
  only if she agrees.
- Run `verify_claims.py --track <track>` on every file and fix everything before showing it.

## ATS format
- DOCX + PDF + TXT, named `First_Last_CV_<Company>.docx` / `First_Last_Cover_Letter_<Company>.docx`.
- One column. No tables, text boxes, columns, headers/footers, photos, icons or skill bars.
- Standard headings: SUMMARY, SKILLS, EXPERIENCE, EDUCATION, and PROFESSIONAL QUALIFICATIONS / PROJECTS
  only when the profile has them.
- Contact line under the name: email · phone · Nairobi, Kenya · LinkedIn · GitHub (full URLs).
- Role line: `### Title | Employer | City, Country | Mon YYYY – Mon YYYY`.
- 1–2 pages. 3–6 bullets for recent roles, most relevant first, starting with a strong verb.
- Use the posting's exact words **only where the profile supports them** (e.g. if the ad says
  "bank reconciliations" and the profile shows reconciliations, use the ad's wording).

## Track-specific emphasis
- **Accounting jobs:** lead with accounting software, reconciliations, reporting, tax and
  compliance, IFRS, and CPA status. Data skills go lower down as "Excel / Power BI reporting".
- **Data jobs:** lead with SQL, Python, Power BI/Excel, dashboards and projects. Present the
  accounting background as domain strength ("finance and accounting domain knowledge"), backed by
  real highlights. Include GitHub projects only if they are in the data profile.
- **Remote jobs:** mention being based in Nairobi (EAT, GMT+3), with a reliable setup and experience
  working across time zones only if the profile supports it.
- **Sponsorship jobs:** state truthfully that she is Kenya-based and would need visa sponsorship.

## Steps
1. From the posting, pull out required skills, nice-to-haves, duties, keywords and level.
2. Match each to profile evidence. Anything unmatched is a gap: report it, don't write it.
3. Summary (3 lines): target title + the verified strengths matching the top 3 requirements.
4. Skills: put required ones first; drop irrelevant ones if space is tight.
5. Experience: reorder bullets by relevance and reword for keywords; keep every number.
6. Write `cv.md` and `cover_letter.md`, render, fact-check.

## Cover letter (250–400 words)
- To the hiring manager by name if the posting gives one; otherwise "Dear Hiring Team".
- P1: the role, where she found it, one-line value.
- P2–3: two or three "you need X → I did Y (with result)" pairs from the profile.
- P4: location and availability (Nairobi-based, available immediately, remote/hybrid ready;
  sponsorship needed if abroad), thanks.
- No flattery, no stacked clichés, nothing beyond the profile.

## Markdown template
```markdown
# Full Name
email@example.com · +254 7XX XXX XXX · Nairobi, Kenya · linkedin.com/in/... · github.com/...

## Summary
...

## Skills
- **Accounting:** ...
- **Software:** ...
- **Data & Reporting:** ...

## Experience
### Accountant | Employer | Nairobi, Kenya | Jan 2022 – Dec 2024
- ...

## Education
### Bachelor of Commerce (Accounting) | University | 2016 – 2020

## Professional Qualifications
- CPA(K) – ...
```

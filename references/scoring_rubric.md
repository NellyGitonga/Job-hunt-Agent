# Scoring rubric (each part 0–100)

Score = 0.30·technical + 0.25·experience + 0.20·qualifications + 0.10·projects + 0.10·education
      + 0.05·location. `score.py` does the maths. Bands: **strong** 85–100, **good** 70–84, **stretch** 50–69,
**low** < 50 (do not prioritize), **filtered** = breaks a hard rule (KCSE B+ and above, too many years).

Judge only against the profile for the job's track. Never give credit for something the profile lacks.

## technical_skills (30%) — computed
List the posting's required tools and skills in `required_skills` using plain names:
- accounting: excel, quickbooks, sage, sap, xero, dynamics, kra itax, ifrs, vat, paye,
  reconciliations, accounts payable, accounts receivable, general ledger, month-end close,
  financial statements, payroll, budgeting, variance analysis
- data: excel, sql, python, power bi, tableau, pandas, power query, dax, statistics,
  data visualization, data cleaning, dashboards
List only **required** items; nice-to-haves don't go here.

## experience (25%) — you judge
Compare years and type of work with the dated roles in the profile (use `max_years_claim`).
- 100: enough years AND the same kind of work (e.g. reconciliations and reporting for an accountant job).
- 75: enough years, related work (e.g. accounting experience for a finance-data analyst role).
- 50: 1–2 years short, or related work in a different industry.
- 25: more than 2 years short. 0: unrelated.
For a **data** role, accounting experience with heavy Excel or reporting counts as related (75),
but only if the profile's highlights show that work.

## qualifications (20%) — computed when listed
Put required professional qualifications in `required_qualifications` (cpa, acca, cima, cfa, cia...).
A completed qualification gets full credit; one marked "in progress" in the profile gets half.
None required → 100 automatically.

## projects (10%) — you judge
Use `profile.projects` (portfolio, GitHub, dashboards) and delivered results in highlights.
100 directly similar work · 60 related · 30 loosely related · 0 none.

## education (10%) — you judge
Compare with `profile.education`. 100 meets the requirement (e.g. BCom Accounting for an accountant
job; a numerate degree for a data job) · 60 "Master's preferred" · 30 Master's required · 0 required
degree missing. Put any KCSE requirement in `kcse_requirement`; B+ and above is filtered out.

## location (5%) — set `location_tier`
remote_open_to_kenya 100 · nairobi 95 · remote_timezone_only 85 · hybrid_abroad_sponsored 70 ·
kenya_other 60 · onsite_abroad_sponsored 50 · unclear 30 · ineligible 0 (also caps the total at 40).

## Example
```json
{"title": "Remote Staff Accountant", "company": "Example Inc", "track": "accounting",
 "location": "Remote (EMEA)", "location_tier": "remote_open_to_kenya",
 "required_skills": ["quickbooks", "excel", "reconciliations", "month-end close", "ifrs"],
 "required_qualifications": ["cpa"], "years_required": 2,
 "components": {"experience": 75, "projects": 30, "education": 100},
 "evidence": {"experience": "Needs 2 yrs; profile shows 2 yrs of reconciliations and reporting",
              "projects": "No accounting projects listed", "education": "BCom matches"}}
```

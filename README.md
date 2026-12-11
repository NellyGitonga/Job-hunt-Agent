# job_hunt — my AI job-search agent

A Claude Code skill that finds **accounting/finance and data roles worldwide**, ranks them against
my CVs, writes tailored CVs and cover letters that contain only true facts, and fills in
applications for me to review. **It never submits anything without my approval.**

Built by Nelly Gitonga · [github.com/NellyGitonga](https://github.com/NellyGitonga)

## What it does
| Step | What happens |
|---|---|
| Two tracks | Each job goes to the **accounting** or **data** track, and only the matching CV is used for it. |
| Search | Only jobs **published in the last 21 days**, in six categories: accounting & finance; data analytics & BI; specialized data roles (judged on duties, not titles); international remote; visa-sponsored & relocation (all regions; confirmed / possible / none); hourly, freelance & contract (with rates). Undated jobs are flagged UNVERIFIED. Scams, closed jobs, accounting internships and duplicates are dropped. |
| Score | 0–100: technical skills 30%, experience 25%, qualifications 20%, projects 10%, education 10%, location 5%. Bands: strong 85+, good 70–84, stretch 50–69, low under 50. Hard filters skip roles needing KCSE B+ and above or more than 5 years. |
| Tailor | ATS-friendly CV and cover letter (Word, PDF, TXT), checked by `verify_claims.py`, which blocks any skill, number, year count or employer that isn't in my CV. |
| Prepare | Opens the employer's portal, fills the form from my verified profile, uploads the tailored CV/cover letter, answers screening questions (written answers fact-checked and flagged for review), lists missing items, and **stops before Submit**. Nothing is submitted without my explicit yes for that specific job; LinkedIn Easy Apply is handed to me as a ready copy sheet. |
| Maintain | `maintain.py` closes vacancies first published over 21 days ago, past their deadline or removed by the employer, re-checks links ('last verified'), and never touches jobs you applied to. |
| Track | SQLite database with an enforced status flow: New opportunity → Shortlisted → Application in progress → Awaiting my approval → Approved and submitted (with the date) → Interview stage / Offer received / Rejected. After every search it is also exported to an Excel workbook (`excel_export_path`). |

## Install
You need **Claude Code** (Claude subscription or API key), **Python 3.9+** and **Git**.

```bash
# Claude Code (macOS / Linux / WSL). On Windows PowerShell: irm https://claude.ai/install.ps1 | iex
curl -fsSL https://claude.ai/install.sh | bash

# Put this folder in your Claude skills folder, named job_hunt
#   macOS/Linux: ~/.claude/skills/job_hunt      Windows: C:\Users\<you>\.claude\skills\job_hunt
git clone https://github.com/NellyGitonga/Job-hunt-Agent.git ~/.claude/skills/job_hunt

# To read CV PDFs, and to write the Excel tracker
python3 -m pip install --user pypdf openpyxl

# Health check
python3 -m unittest discover -s ~/.claude/skills/job_hunt/tests -v
```
Optional: Google Chrome (for PDF output) and the Claude in Chrome extension (for filling in forms).
Word files are created without any extra software.

## Use
1. Put both CVs as PDFs in `~/Desktop/cvs` (e.g. `Accountant_CV.pdf` and `Data_Analyst_CV.pdf`).
2. In a terminal, run `claude`, then:

| Command | What it does |
|---|---|
| `/job_hunt setup` | Reads both CVs and builds a verified profile for each. Run this first. |
| `/job_hunt search` | Searches both tracks (or `search data`, `search accounting`). |
| `/job_hunt rank` | Scores any unscored jobs. |
| `/job_hunt tailor 12` | Tailored CV and cover letter for job 12. |
| `/job_hunt prepare 12` | Fills in the application and stops before Submit. |
| `/job_hunt status` | Pipeline, deadlines and next steps. |

You can also just say things like "mark job 12 as interviewing".

### Automatic searches (Windows)
`scheduler/run_search.ps1` runs `/job_hunt search` unattended (search and rank only; LinkedIn,
Indeed and Glassdoor only via public pages found by search; writes only inside `~/.job_hunt`), then refreshes the Excel tracker. Logs go to
`~/.job_hunt/logs` (a summary `.log` per run, plus a `.stream.jsonl` of every step). Test the script
without a full search by setting `JOBHUNT_TEST_PROMPT` first. It needs the standalone Claude Code CLI (`irm https://claude.ai/install.ps1 | iex`).
To run it at 8:00 and 18:00 every day:

```powershell
$script = "$env:USERPROFILE\.claude\skills\job_hunt\scheduler\run_search.ps1"
$boot = "$env:USERPROFILE\.job_hunt\logs\task_start.txt"   # catches errors before the script's own log starts
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`" > `"$boot`" 2>&1"
$triggers = @((New-ScheduledTaskTrigger -Daily -At "08:00"), (New-ScheduledTaskTrigger -Daily -At "18:00"))
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "JobHunt Search" -Action $action -Trigger $triggers -Settings $settings
```
Pause with `Disable-ScheduledTask "JobHunt Search"`. Each run uses your Claude plan.

## Settings (`config/search_config.json`)
- `tracks`: job titles for each track
- `location_tiers` and `search_priority`: remote first, then Nairobi, then sponsorship abroad
- `ranking_weights`, `thresholds` (strong ≥ 85, good ≥ 70, stretch ≥ 50)
- `recency`, `categories`, `exclusions`, `visa_sponsorship`: the 14-day window, categories A–E, what is never returned, sponsorship rules
- `hard_filters`: KCSE requirement and maximum years
- `candidate.expected_salary_kes_monthly_gross`: optional; left empty, so salary questions are always left for you
- `excel_export_path`: where the Excel copy of the tracker is written (rebuilt after every search;
  only its yellow "My notes" column is kept between updates)
- `config/terms.txt`: words the fact-checker watches (add software and qualifications freely)

## Privacy
CVs, profiles, the tracker database and generated documents live in `~/.job_hunt`
(owner-only permissions), **outside** this folder, so nothing personal can be pushed to GitHub.
Don't put your CV inside the skill folder. The agent never types passwords, one-time codes,
ID/passport/KRA PIN numbers or bank/M-PESA details.

## Structure
```
SKILL.md                     instructions Claude follows
config/                      search settings + fact-check vocabulary
references/                  search sources, scoring rubric, CV rules, browser steps
scheduler/                   unattended twice-daily search for Windows Task Scheduler
scripts/                     cv_profile, tracker, score, verify_claims, render_docs (standard library only),
                             export_excel (needs openpyxl)
tests/                       unit tests
```

## Credit
Design inspired by [HarunMbaabu/Jo-Search-Agent](https://github.com/HarunMbaabu/Jo-Search-Agent); this
code is written separately and adapted for accounting + data job seekers searching worldwide.

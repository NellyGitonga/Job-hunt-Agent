# Twice-daily unattended job search for the job_hunt skill.
# Started by Windows Task Scheduler (task "JobHunt Search"). Logs: %USERPROFILE%\.job_hunt\logs
$ErrorActionPreference = "Continue"
$home_  = $env:USERPROFILE
$claude = Join-Path $home_ ".local\bin\claude.exe"
$logDir = Join-Path $home_ ".job_hunt\logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir ("search_{0}.log" -f (Get-Date -Format "yyyy-MM-dd_HHmm"))

$rules = @'
This is an UNATTENDED scheduled run started by Windows Task Scheduler. Nobody is watching.
- Do not ask questions. If preflight shows a CV profile is missing or invalid, do NOT run setup:
  write one line saying that /job_hunt setup is needed, and stop.
- Do NOT search for, fetch or open anything on linkedin.com (the user's choice). Cover the other
  sources in references/search_sources.md for both tracks, remote-first as the skill says.
- Search and rank only. Never tailor, prepare, open a browser, apply, message employers or create
  accounts.
- End with a short summary: new jobs added per track, then a table of new shortlisted/strong jobs
  (ID, score, title, company, location tier, deadline, link).
'@

$allowed = @(
  "WebSearch", "WebFetch", "Read", "Glob", "Grep",
  "Edit(~/.job_hunt/**)",
  "Bash(python3 *)", "Bash(python *)", "PowerShell(python3 *)", "PowerShell(python *)"
)
$denied = @("WebFetch(domain:linkedin.com)", "WebFetch(domain:www.linkedin.com)", "WebFetch(domain:ke.linkedin.com)")

Set-Location (Join-Path $home_ ".job_hunt")
"=== job_hunt search started $(Get-Date -Format s) ===" | Out-File $log -Encoding utf8
& $claude -p "/job_hunt search" --append-system-prompt $rules `
  --allowedTools $allowed --disallowedTools $denied --max-turns 200 *>&1 |
  Out-File $log -Append -Encoding utf8
"=== finished $(Get-Date -Format s), exit $LASTEXITCODE ===" | Out-File $log -Append -Encoding utf8

# Refresh the Excel tracker on the Desktop (runs even if the search above failed).
& python3 (Join-Path $home_ ".claude\skills\job_hunt\scripts\export_excel.py") *>&1 | Out-File $log -Append -Encoding utf8

# Keep the 60 most recent logs (about a month).
Get-ChildItem $logDir -Filter "search_*.log" | Sort-Object Name -Descending |
  Select-Object -Skip 60 | Remove-Item -Force

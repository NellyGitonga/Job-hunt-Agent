# Twice-daily unattended job search for the job_hunt skill.
# Started by Windows Task Scheduler (task "JobHunt Search"). Logs: %USERPROFILE%\.job_hunt\logs
#   search_<time>.log          summary: start/end, exit code, Claude's final answer, Excel export
#   search_<time>.stream.jsonl Claude's step-by-step progress (shows where a run stopped)
# Claude runs in its own hidden console (Start-Process), so a console signal inside the run
# cannot also terminate this script, and this script always records how the run ended.
$ErrorActionPreference = "Continue"
$home_  = $env:USERPROFILE
$claude = Join-Path $home_ ".local\bin\claude.exe"
$logDir = Join-Path $home_ ".job_hunt\logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$stamp  = Get-Date -Format "yyyy-MM-dd_HHmm"
$log    = Join-Path $logDir "search_$stamp.log"
$stream = Join-Path $logDir "search_$stamp.stream.jsonl"
$errlog = Join-Path $logDir "search_$stamp.stderr.txt"
function Write-Log($text) { $text | Out-File $log -Append -Encoding utf8 }

# One line, no double quotes: it is passed on a Windows command line.
$rules = "This is an UNATTENDED scheduled run started by Windows Task Scheduler. Nobody is watching. " +
  "Do not ask questions. If preflight shows a CV profile is missing or invalid, do NOT run setup: " +
  "write one line saying that /job_hunt setup is needed, and stop. " +
  "Run maintain.py first, follow the skill's 21-day recency rule and cover all six categories. LinkedIn, Indeed and Glassdoor: " +
  "only public job pages found through web search, one at a time, never logged in, no bulk scraping. " +
  "Search and rank only. Never tailor, prepare, open a browser, apply, message employers or create accounts. " +
  "End with a short summary: new jobs added per track, then a table of new shortlisted/strong jobs " +
  "(ID, score, title, company, location tier, deadline, link)."

$allowed = @("WebSearch", "WebFetch", "Read", "Glob", "Grep", "Edit(~/.job_hunt/**)",
             "Bash(python3 *)", "Bash(python *)", "PowerShell(python3 *)", "PowerShell(python *)")
$denied  = @("Edit(~/.claude/**)")   # an unattended run must never edit the skill or Claude settings
$q = { param($s) '"' + $s + '"' }
# JOBHUNT_TEST_PROMPT lets you test this script cheaply without a full search.
$prompt = if ($env:JOBHUNT_TEST_PROMPT) { $env:JOBHUNT_TEST_PROMPT } else { '/job_hunt search' }
$argline = @('-p', (& $q $prompt), '--append-system-prompt', (& $q $rules),
             '--allowedTools') + ($allowed | ForEach-Object { & $q $_ }) +
           @('--disallowedTools') + ($denied | ForEach-Object { & $q $_ }) +
           @('--max-turns', '200', '--output-format', 'stream-json', '--verbose')

Set-Location (Join-Path $home_ ".job_hunt")
Write-Log "=== job_hunt search started $(Get-Date -Format s) ==="
try {
  $p = Start-Process -FilePath $claude -ArgumentList ($argline -join ' ') -WindowStyle Hidden -Wait -PassThru `
         -RedirectStandardOutput $stream -RedirectStandardError $errlog
  $code = $p.ExitCode
} catch {
  $code = "start failed: $($_.Exception.Message)"
}
Write-Log "=== claude finished $(Get-Date -Format s), exit $code ==="

# Pull Claude's final answer out of the progress stream for the summary log.
try {
  $final = Get-Content $stream -Encoding UTF8 | Where-Object { $_ -match '"type":"result"' } | Select-Object -Last 1
  if ($final) { Write-Log (($final | ConvertFrom-Json).result) }
  else { Write-Log "No final answer: the run stopped early. Last progress lines:"; Get-Content $stream -Tail 5 | ForEach-Object { Write-Log $_ } }
} catch { Write-Log "Could not read progress stream: $($_.Exception.Message)" }
if ((Test-Path $errlog) -and (Get-Item $errlog).Length -gt 0) { Write-Log "--- stderr:"; Get-Content $errlog | ForEach-Object { Write-Log $_ } }

# Refresh the Excel tracker on the Desktop (runs even if the search above failed).
& python3 (Join-Path $home_ ".claude\skills\job_hunt\scripts\export_excel.py") *>&1 | ForEach-Object { Write-Log "$_" }
Write-Log "=== done $(Get-Date -Format s) ==="

# Keep about a month of runs (60 runs x 3 files).
Get-ChildItem $logDir -Filter "search_*" | Sort-Object Name -Descending | Select-Object -Skip 180 | Remove-Item -Force

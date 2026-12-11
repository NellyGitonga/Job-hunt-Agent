#!/usr/bin/env python3
"""Score a job (0-100) against the verified profile for its track.

Input JSON (file or - for stdin):
{
  "title": "...", "company": "...", "track": "accounting|data",
  "location_tier": "remote_open_to_kenya|nairobi|remote_timezone_only|hybrid_abroad_sponsored|kenya_other|onsite_abroad_sponsored|unclear|ineligible",
  "required_skills": ["excel", "quickbooks", "ifrs"],        # -> technical_skills computed here
  "required_qualifications": ["cpa"],                         # -> qualifications computed here (optional)
  "kcse_requirement": "B+",                                   # optional, from the posting
  "years_required": 3,                                        # optional
  "components": {"experience": 70, "projects": 40, "education": 90},   # 0-100, judged by Claude
  "evidence": {"experience": "..."}
}

Hard filters from config (e.g. KCSE B+ and above, too many years) mark the job 'filtered'.
Ineligible locations are capped at 40.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_config, load_profile, norm  # noqa: E402

COMPONENTS = ("technical_skills", "experience", "qualifications", "projects", "education",
              "location_eligibility")
KCSE_ORDER = ["E", "D-", "D", "D+", "C-", "C", "C+", "B-", "B", "B+", "A-", "A"]

ALIASES = {
    # data
    "ms excel": "excel", "microsoft excel": "excel", "advanced excel": "excel",
    "powerbi": "power bi", "microsoft power bi": "power bi", "pbi": "power bi",
    "postgres": "postgresql", "mysql server": "mysql", "ms sql": "sql server", "mssql": "sql server",
    "t-sql": "sql", "tsql": "sql", "structured query language": "sql",
    "python programming": "python", "pandas library": "pandas", "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn", "machine learning": "ml", "google sheets": "sheets",
    "data visualisation": "data visualization", "visualization": "data visualization",
    "power query editor": "power query", "vba macros": "vba", "macros": "vba",
    "looker studio": "looker studio", "google data studio": "looker studio",
    # accounting
    "quickbooks online": "quickbooks", "qbo": "quickbooks", "sage 50": "sage", "sage evolution": "sage",
    "sage 300": "sage", "sap fico": "sap", "sap fi": "sap", "microsoft dynamics": "dynamics",
    "dynamics 365": "dynamics", "ms dynamics": "dynamics", "oracle financials": "oracle",
    "international financial reporting standards": "ifrs", "ias": "ifrs",
    "cpa(k)": "cpa", "cpa k": "cpa", "certified public accountant": "cpa", "cpa-k": "cpa",
    "acca qualification": "acca", "itax": "kra itax", "i-tax": "kra itax",
    "bank reconciliation": "reconciliations", "bank reconciliations": "reconciliations",
    "account reconciliations": "reconciliations", "reconciliation": "reconciliations",
    "accounts payables": "accounts payable", "ap": "accounts payable",
    "accounts receivables": "accounts receivable", "ar": "accounts receivable",
    "vat returns": "vat", "paye returns": "paye", "withholding tax": "wht",
    "financial statements preparation": "financial statements", "financial reporting": "financial statements",
    "budgeting and forecasting": "budgeting", "forecasting": "budgeting",
    "general ledger": "general ledger", "gl": "general ledger", "month end close": "month-end close",
    "month-end": "month-end close", "payroll processing": "payroll",
}


def canon(s: str) -> str:
    n = norm(s)
    return ALIASES.get(n, n)


def profile_skills(profile: dict) -> set[str]:
    out: set[str] = set()
    for items in profile.get("skills", {}).values():
        out.update(canon(i) for i in items)
    for exp in profile.get("experience", []):
        out.update(canon(t) for t in exp.get("tools", []))
    for proj in profile.get("projects", []):
        out.update(canon(t) for t in proj.get("tools", []))
    return out


def _qual_names(q) -> set[str]:
    name = q.get("name", "") if isinstance(q, dict) else str(q)
    return {canon(name)} | {canon(w) for w in name.replace("(", " ").replace(")", " ").split()}


def profile_quals(profile: dict, completed_only: bool = False) -> set[str]:
    out: set[str] = set()
    for q in profile.get("qualifications", []):
        status = (q.get("status", "") if isinstance(q, dict) else "").lower()
        if completed_only and ("progress" in status or "pursuing" in status or "ongoing" in status):
            continue
        out |= _qual_names(q)
    return out


def qual_score(required: list[str], profile: dict) -> tuple[float, list[str], list[str], list[str]]:
    """Completed qualification = full credit, in progress = half credit."""
    req = list(dict.fromkeys(canon(r) for r in required if r.strip()))
    done, anyq = profile_quals(profile, completed_only=True), profile_quals(profile)
    pts, matched, partial, missing = 0.0, [], [], []
    for r in req:
        if r in done:
            pts += 1; matched.append(r)
        elif r in anyq:
            pts += 0.5; partial.append(r)
        else:
            missing.append(r)
    return (round(100 * pts / len(req), 1) if req else 100.0), matched, partial, missing


def overlap(required: list[str], have: set[str]) -> tuple[float, list[str], list[str]]:
    req = list(dict.fromkeys(canon(r) for r in required if r.strip()))
    if not req:
        return 0.0, [], []
    matched = [r for r in req if r in have]
    return round(100 * len(matched) / len(req), 1), matched, [r for r in req if r not in have]


def kcse_at_or_above(grade: str, threshold: str) -> bool:
    g, t = grade.strip().upper(), threshold.strip().upper()
    if g not in KCSE_ORDER or t not in KCSE_ORDER:
        return False
    return KCSE_ORDER.index(g) >= KCSE_ORDER.index(t)


def score_job(job: dict, profile: dict | None = None, config: dict | None = None) -> dict:
    config = config or load_config()
    weights = config["ranking_weights"]
    if abs(sum(weights[c] for c in COMPONENTS) - 1.0) > 1e-6:
        raise ValueError("ranking_weights must sum to 1.0")
    comps = dict(job.get("components") or {})
    detail: dict = {}
    need_profile = job.get("required_skills") or job.get("required_qualifications")
    if need_profile and profile is None:
        profile = load_profile(job["track"])

    if job.get("required_skills"):
        comps["technical_skills"], detail["matched_skills"], detail["missing_skills"] = \
            overlap(job["required_skills"], profile_skills(profile))
    if job.get("required_qualifications"):
        (comps["qualifications"], detail["matched_qualifications"],
         detail["in_progress_qualifications"], detail["missing_qualifications"]) = \
            qual_score(job["required_qualifications"], profile)
    elif "qualifications" not in comps:
        comps["qualifications"] = 100  # none required

    tier = job.get("location_tier")
    if tier:
        tiers = {t["tier"]: t["eligibility_score"] for t in config["location_tiers"]}
        if tier not in tiers:
            raise ValueError(f"unknown location_tier {tier!r}; expected one of {sorted(tiers)}")
        comps["location_eligibility"] = tiers[tier]

    for c in COMPONENTS:
        if c not in comps:
            raise ValueError(f"missing component score: {c}")
        if not 0 <= float(comps[c]) <= 100:
            raise ValueError(f"{c} must be 0-100")
    total = round(sum(float(comps[c]) * weights[c] for c in COMPONENTS), 1)

    filters = []
    hf = config.get("hard_filters", {})
    if job.get("kcse_requirement") and hf.get("skip_if_kcse_requirement_at_or_above") and \
            kcse_at_or_above(job["kcse_requirement"], hf["skip_if_kcse_requirement_at_or_above"]):
        filters.append(f"requires KCSE {job['kcse_requirement']}")
    if job.get("years_required") is not None and hf.get("skip_if_years_required_over") is not None and \
            float(job["years_required"]) > hf["skip_if_years_required_over"]:
        filters.append(f"requires {job['years_required']}+ years")
    if tier == "ineligible":
        total = min(total, 40.0)
        filters.append("location ineligible (capped at 40)")

    th = config["thresholds"]
    if any(not f.startswith("location") for f in filters):
        band = "filtered"
    else:
        # strong 85-100 · good 70-84 · stretch 50-69 · low <50 (do not prioritize)
        band = "strong" if total >= th["strong_match_score"] else \
            "good" if total >= th["good_match_score"] else \
            "stretch" if total >= th["stretch_min_score"] else "low"
    return {"score": total, "band": band, "components": comps, "filters": filters, **detail,
            "evidence": job.get("evidence", {})}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job_json")
    a = ap.parse_args()
    raw = sys.stdin.read() if a.job_json == "-" else Path(a.job_json).read_text(encoding="utf-8")
    print(json.dumps(score_job(json.loads(raw)), indent=2))


if __name__ == "__main__":
    main()

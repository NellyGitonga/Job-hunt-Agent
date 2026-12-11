#!/usr/bin/env python3
"""Export the job tracker (SQLite) to a clean Excel workbook, one sheet per category.

    python3 export_excel.py [--out PATH] [--db PATH]

Default output: `excel_export_path` in config/search_config.json (else ~/.job_hunt/job_tracker.xlsx).
Run maintain.py first: the workbook shows only ACTIVE vacancies (discovered, shortlisted, drafted,
ready_for_review, awaiting_approval) and every job she has APPLIED to. Skipped and closed jobs stay in the tracker
database (so they are never re-added) but are left out of the workbook.
Anything typed in the yellow "My notes" column is carried over between exports (matched by ID).
If the file is open in Excel, the update is saved next to it as "<name> (new).xlsx" instead.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_config, private_path  # noqa: E402

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError:  # pragma: no cover
    raise SystemExit("openpyxl is missing: python -m pip install --user openpyxl")

FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
HEAD_FONT = Font(name=FONT, bold=True, color="FFFFFF")
BODY_FONT = Font(name=FONT, size=10)
LINK_FONT = Font(name=FONT, size=10, color="0563C1", underline="single")
THIN = Border(bottom=Side(style="thin", color="D9D9D9"))

ACTIVE = ("discovered", "shortlisted", "drafted", "ready_for_review", "awaiting_approval")
APPLIED = ("approved", "submitted", "interviewing", "offer", "rejected")
STATUS_LABEL = {  # her application stages
    "discovered": "New opportunity", "shortlisted": "Shortlisted",
    "drafted": "Application in progress", "ready_for_review": "Application in progress",
    "awaiting_approval": "Awaiting my approval", "approved": "Approved - submitting",
    "submitted": "Approved and submitted", "rejected": "Rejected",
    "interviewing": "Interview stage", "offer": "Offer received",
}
STATUS_ORDER = ["offer", "interviewing", "awaiting_approval", "approved", "submitted", "ready_for_review", "drafted",
                "shortlisted", "discovered", "rejected"]
SHEETS = {  # category key -> sheet name (Excel limit: 31 characters)
    "accounting": "Accounting and Finance",
    "data_bi": "Data Analytics and BI",
    "specialized_data": "Specialized Data Roles",
    "intl_remote": "International Remote",
    "visa_relocation": "Visa and Relocation",
    "hourly_contract": "Hourly, Freelance, Contract",
}
LEGACY = {"A": "accounting", "B": "data_bi", "C": "data_bi", "D": "visa_relocation", "E": "intl_remote"}

COLUMNS = [  # header, width
    ("ID", 6), ("Title", 34), ("Employer", 28), ("Country / city", 24), ("Work arrangement", 14),
    ("Engagement", 14), ("Posted", 12), ("Days since posted", 9), ("Posting date check", 11),
    ("Last verified", 12), ("Deadline", 12), ("Salary / rate", 24), ("Experience required", 12),
    ("Sponsorship", 14), ("Match score", 8), ("Band", 9), ("Status", 18), ("Submitted on", 12), ("CV to use", 10),
    ("Apply link", 13), ("Skill gaps", 26), ("Notes (from search)", 45), ("My notes", 40),
]
COL = {h: i + 1 for i, (h, _) in enumerate(COLUMNS)}


def default_out() -> Path:
    p = (load_config() or {}).get("excel_export_path")
    return Path(p).expanduser() if p else private_path("job_tracker.xlsx")


def as_date(v):
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return str(v)


def old_notes(path: Path) -> dict[int, str]:
    """'My notes' from every sheet of a previous export (also reads the old single 'Jobs' sheet)."""
    if not path.exists():
        return {}
    wb, out = None, {}
    try:
        wb = load_workbook(path, read_only=True)  # read-only keeps the file open until close()
        for ws in wb.worksheets:
            rows = ws.iter_rows(values_only=True)
            head = list(next(rows, []) or [])
            if "ID" not in head or "My notes" not in head:
                continue
            i_id, i_note = head.index("ID"), head.index("My notes")
            for r in rows:
                if r and r[i_id] is not None and r[i_note]:
                    out[int(r[i_id])] = r[i_note]
    except Exception:
        pass
    finally:
        if wb is not None:
            wb.close()
    return out


def category(j: dict, det: dict) -> str:
    c = LEGACY.get(det.get("category"), det.get("category"))
    if c in SHEETS:
        return c
    if str(det.get("pay_type", "")).lower() in ("hourly", "per-task", "fixed-project") or \
            str(det.get("engagement", "")).lower() in ("hourly", "freelance", "project-based"):
        return "hourly_contract"
    tier = j.get("location_tier") or ""
    if tier.endswith("abroad_sponsored"):
        return "visa_relocation"
    if tier.startswith("remote"):
        return "intl_remote"
    return "data_bi" if j["track"] == "data" else "accounting"


def arrangement(j: dict, det: dict) -> str:
    if det.get("work_arrangement"):
        return det["work_arrangement"]
    tier, mode = j.get("location_tier") or "", (j.get("work_mode") or "").lower()
    if tier.endswith("abroad_sponsored"):
        return "relocation"
    if tier.startswith("remote") or "remote" in mode:
        return "remote"
    if "hybrid" in mode:
        return "hybrid"
    if "on-site" in mode or "onsite" in mode or "office" in mode:
        return "on-site"
    return "not stated"


def pay(j: dict, det: dict) -> str | None:
    if det.get("rate"):
        bits = [f"{det['rate']} {det.get('currency', '')}".strip(), det.get("hours"), det.get("payment_arrangement")]
        return "; ".join(b for b in bits if b)
    return j.get("salary")


def experience(det: dict):
    y = det.get("years_required")
    if y is None or y == "":
        return det.get("experience") or "not stated"
    return f"{y} yrs" if isinstance(y, (int, float)) else str(y)


def fetch(db: Path) -> list[dict]:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    shown = ACTIVE + APPLIED
    jobs = [dict(r) for r in con.execute(
        f"SELECT * FROM jobs WHERE status IN ({','.join('?' * len(shown))})", shown)]
    for j in jobs:
        r = con.execute("SELECT at FROM events WHERE job_id=? AND note LIKE 'link ok%' ORDER BY id DESC LIMIT 1",
                        (j["id"],)).fetchone()
        j["_verified"] = as_date(r["at"]) if r else as_date(j["created_at"])
    con.close()
    rank = {s: i for i, s in enumerate(STATUS_ORDER)}
    jobs.sort(key=lambda j: (rank.get(j["status"], 99), -(j["score"] or 0)))
    return jobs


def write_sheet(ws, rows: list[dict], notes: dict[int, str]) -> None:
    for c, (h, w) in enumerate(COLUMNS, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[1].height = 30
    wrap = {"Title", "Employer", "Country / city", "Salary / rate", "Skill gaps", "Notes (from search)", "My notes"}
    for r, j in enumerate(rows, 2):
        det = json.loads(j["details_json"] or "{}")
        sj = json.loads(j["score_json"] or "{}")
        posted = as_date(j["posted"]) if j["posted"] and str(j["posted"])[:4].isdigit() else j["posted"]
        vals = {
            "ID": j["id"], "Title": j["title"], "Employer": j["company"], "Country / city": j["location"],
            "Work arrangement": arrangement(j, det), "Engagement": det.get("engagement") or det.get("pay_type") or "not stated",
            "Posted": posted, "Days since posted": None,
            "Posting date check": {True: "verified", False: "UNVERIFIED"}.get(det.get("posted_verified"), "not recorded"),
            "Last verified": j["_verified"], "Deadline": as_date(j["deadline"]) or "not stated",
            "Salary / rate": pay(j, det) or "not stated", "Experience required": experience(det),
            "Sponsorship": det.get("sponsorship_status") or ("n/a" if category(j, det) != "visa_relocation" else "not stated"),
            "Match score": j["score"], "Band": j["band"], "Status": STATUS_LABEL.get(j["status"], j["status"]),
            "Submitted on": as_date(j["submitted_at"]),  # only set after a real submission
            "CV to use": j["track"].capitalize(), "Apply link": "Open posting" if j["apply_url"] else None,
            "Skill gaps": ", ".join(sj.get("missing_skills", []) + sj.get("filters", [])),
            "Notes (from search)": det.get("notes"), "My notes": notes.get(j["id"]),
        }
        for h, v in vals.items():
            cell = ws.cell(row=r, column=COL[h], value=v)
            cell.font, cell.border = BODY_FONT, THIN
            cell.alignment = Alignment(vertical="top", wrap_text=h in wrap)
            if isinstance(v, date):
                cell.number_format = "dd mmm yyyy"
        p = get_column_letter(COL["Posted"])
        days = ws.cell(row=r, column=COL["Days since posted"], value=f'=IF(ISNUMBER({p}{r}),TODAY()-{p}{r},"")')
        days.number_format, days.font, days.border = "0", BODY_FONT, THIN
        ws.cell(row=r, column=COL["Match score"]).number_format = "0.0"
        if j["apply_url"]:
            link = ws.cell(row=r, column=COL["Apply link"])
            link.hyperlink, link.font = j["apply_url"], LINK_FONT
        ws.cell(row=r, column=COL["My notes"]).fill = PatternFill("solid", fgColor="FFF9E5")
    last = max(len(rows) + 1, 2)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{last}"
    ws.freeze_panes = "C2"
    band = get_column_letter(COL["Band"])
    for word, color in (("strong", "C6EFCE"), ("good", "E2EFDA"), ("stretch", "FFEB9C"), ("low", "F2F2F2")):
        ws.conditional_formatting.add(f"{band}2:{band}{last}",
                                      CellIsRule(operator="equal", formula=[f'"{word}"'], fill=PatternFill("solid", fgColor=color)))
    dl = get_column_letter(COL["Deadline"])
    ws.conditional_formatting.add(f"{dl}2:{dl}{last}", FormulaRule(
        formula=[f"AND(ISNUMBER({dl}2),{dl}2-TODAY()<=7,{dl}2>=TODAY())"],
        fill=PatternFill("solid", fgColor="FFC7CE"), font=Font(name=FONT, size=10, bold=True, color="9C0006")))


def build(jobs: list[dict], notes: dict[int, str]) -> Workbook:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    by_cat = {k: [] for k in SHEETS}
    for j in jobs:
        by_cat[category(j, json.loads(j["details_json"] or "{}"))].append(j)
    for key, name in SHEETS.items():
        write_sheet(wb.create_sheet(name), by_cat[key], notes)

    summary.column_dimensions["A"].width = 34
    for c in "BCD":
        summary.column_dimensions[c].width = 14
    summary["A1"] = "Job search tracker"
    summary["A1"].font = Font(name=FONT, size=14, bold=True)
    summary["A2"] = (f"Last updated {datetime.now().strftime('%d %b %Y, %H:%M')}. Shows open vacancies first published in the "
                     "last 21 days, plus every job you applied to. Older, expired and closed ones are removed automatically.")
    summary["A2"].font = Font(name=FONT, size=9, italic=True, color="595959")
    summary["A3"] = "Only the yellow 'My notes' column is kept between updates; change statuses through /job_hunt."
    summary["A3"].font = Font(name=FONT, size=9, italic=True, color="595959")
    for c, h in enumerate(["Category", "Open vacancies", "Applied", "Total"], 1):
        cell = summary.cell(row=5, column=c, value=h)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
    st = get_column_letter(COL["Status"])
    applied_terms = ["Approved - submitting", "Approved and submitted", "Interview stage", "Offer received", "Rejected"]
    for i, name in enumerate(SHEETS.values(), 6):
        ref = f"'{name}'!${st}:${st}"
        summary.cell(row=i, column=1, value=name).font = BODY_FONT
        applied = "+".join(f'COUNTIF({ref},"{t}")' for t in applied_terms)
        summary.cell(row=i, column=4, value=f"=COUNTA('{name}'!$A:$A)-1").font = BODY_FONT
        summary.cell(row=i, column=3, value=f"={applied}").font = BODY_FONT
        summary.cell(row=i, column=2, value=f"=D{i}-C{i}").font = BODY_FONT
    tot = 6 + len(SHEETS)
    summary.cell(row=tot, column=1, value="Total").font = Font(name=FONT, bold=True)
    for c in "BCD":
        cell = summary[f"{c}{tot}"]
        cell.value, cell.font = f"=SUM({c}6:{c}{tot - 1})", Font(name=FONT, bold=True)

    # Application pipeline by stage (across all category sheets)
    row = tot + 2
    for c, h in enumerate(["Application stage", "Jobs"], 1):
        cell = summary.cell(row=row, column=c, value=h)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
    stages = list(dict.fromkeys(STATUS_LABEL.values()))
    for k, label in enumerate(stages, row + 1):
        summary.cell(row=k, column=1, value=label).font = BODY_FONT
        f = "+".join(f'COUNTIF(\'{n}\'!${st}:${st},"{label}")' for n in SHEETS.values())
        summary.cell(row=k, column=2, value=f"={f}").font = BODY_FONT
    row = row + len(stages) + 2
    summary.cell(row=row, column=1, value="Upcoming deadlines (open jobs)").font = Font(name=FONT, bold=True)
    today = date.today()
    upcoming = sorted((j for j in jobs if j["status"] in ACTIVE and isinstance(as_date(j["deadline"]), date)
                       and as_date(j["deadline"]) >= today), key=lambda j: j["deadline"])
    if not upcoming:
        summary.cell(row=row + 1, column=1, value="None with a stated deadline").font = BODY_FONT
    for k, j in enumerate(upcoming, row + 1):
        d = summary.cell(row=k, column=1, value=as_date(j["deadline"]))
        d.number_format, d.font = "dd mmm yyyy", BODY_FONT
        summary.cell(row=k, column=2, value=f"#{j['id']} {j['title']} @ {j['company']}").font = BODY_FONT
    return wb


def save(wb: Workbook, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".tmp.xlsx")
    wb.calculation.fullCalcOnLoad = True
    wb.save(tmp)
    alt = out.with_name(out.stem + " (new).xlsx")
    for _ in range(8):  # OneDrive sync can hold a brief lock after each write
        try:
            os.replace(tmp, out)
            try:
                alt.unlink(missing_ok=True)
            except PermissionError:
                pass
            return out
        except PermissionError:
            time.sleep(1.5)
    try:
        os.replace(tmp, alt)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"could not write {out} or {alt}: close it in Excel and run again")
    print(f"WARNING: {out.name} is open in Excel; saved this update as {alt.name}")
    return alt


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="output .xlsx path")
    ap.add_argument("--db", help="tracker database (default: ~/.job_hunt/tracker.db)")
    a = ap.parse_args(argv)
    out = Path(a.out).expanduser() if a.out else default_out()
    db = Path(a.db).expanduser() if a.db else private_path("tracker.db")
    if not db.exists():
        raise SystemExit(f"no tracker database at {db}: run tracker.py init")
    jobs = fetch(db)
    notes = old_notes(out)
    notes.update(old_notes(out.with_name(out.stem + " (new).xlsx")))  # newer copy wins
    written = save(build(jobs, notes), out)
    print(f"exported {len(jobs)} active/applied jobs -> {written}")


if __name__ == "__main__":
    main()

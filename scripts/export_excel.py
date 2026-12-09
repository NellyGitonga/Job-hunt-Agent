#!/usr/bin/env python3
"""Export the job tracker (SQLite) to a formatted Excel workbook.

    python3 export_excel.py [--out PATH]

Default output: `excel_export_path` in config/search_config.json (else ~/.job_hunt/job_tracker.xlsx).
The workbook is rebuilt from the tracker each time; the tracker stays the source of truth.
Anything typed in the "My notes" column is carried over between exports (matched by ID).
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
STATUS_ORDER = ["interviewing", "offer", "approved", "ready_for_review", "drafted", "shortlisted",
                "discovered", "submitted", "skipped", "rejected", "withdrawn", "closed"]
TIER_LABEL = {"remote_open_to_kenya": "Remote (open to Kenya)", "remote_timezone_only": "Remote (time zone)",
              "nairobi": "Nairobi", "hybrid_abroad_sponsored": "Hybrid abroad + visa",
              "onsite_abroad_sponsored": "Onsite abroad + visa", "kenya_other": "Kenya (other)",
              "unclear": "Eligibility unclear", "ineligible": "Ineligible"}

COLUMNS = [  # header, width
    ("ID", 6), ("Track", 11), ("Score", 7), ("Band", 10), ("Status", 15), ("Title", 34), ("Company", 28),
    ("Location", 26), ("Where / eligibility", 22), ("Work mode", 16), ("Salary", 22), ("Deadline", 12),
    ("Posted", 14), ("Matched skills", 30), ("Skill gaps", 26), ("Years required", 9),
    ("Apply link", 14), ("Link checked", 9), ("CV / cover letter", 16), ("Source", 16),
    ("Notes (from search)", 45), ("Added", 11), ("Last updated", 11), ("My notes", 40),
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
    if not path.exists():
        return {}
    wb = None
    try:
        wb = load_workbook(path, read_only=True)  # read-only keeps the file open until close()
        rows = wb["Jobs"].iter_rows(values_only=True)
        head = list(next(rows))
        i_id, i_note = head.index("ID"), head.index("My notes")
        return {int(r[i_id]): r[i_note] for r in rows if r and r[i_id] is not None and r[i_note]}
    except Exception:
        return {}
    finally:
        if wb is not None:
            wb.close()


def fetch_jobs(db: Path) -> list[dict]:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    jobs = [dict(r) for r in con.execute("SELECT * FROM jobs")]
    con.close()
    rank = {s: i for i, s in enumerate(STATUS_ORDER)}
    jobs.sort(key=lambda j: (rank.get(j["status"], 99), j["track"], -(j["score"] or 0)))
    return jobs


def build(jobs: list[dict], notes: dict[int, str]) -> Workbook:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    ws = wb.create_sheet("Jobs")

    # ---- Jobs sheet
    for c, (h, w) in enumerate(COLUMNS, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[1].height = 30

    for r, j in enumerate(jobs, 2):
        sj = json.loads(j["score_json"] or "{}")
        det = json.loads(j["details_json"] or "{}")
        docs = "yes" if j["cv_path"] else ""
        if docs and j["claims_verified"]:
            docs = "yes (fact-checked)"
        vals = {
            "ID": j["id"], "Track": j["track"].capitalize(), "Score": j["score"], "Band": j["band"],
            "Status": j["status"].replace("_", " "), "Title": j["title"], "Company": j["company"],
            "Location": j["location"], "Where / eligibility": TIER_LABEL.get(j["location_tier"], j["location_tier"]),
            "Work mode": j["work_mode"], "Salary": j["salary"], "Deadline": as_date(j["deadline"]),
            "Posted": as_date(j["posted"]) if j["posted"] and str(j["posted"])[:4].isdigit() else j["posted"],
            "Matched skills": ", ".join(sj.get("matched_skills", [])),
            "Skill gaps": ", ".join(sj.get("missing_skills", []) + sj.get("filters", [])),
            "Years required": det.get("years_required"),
            "Apply link": "Open posting" if j["apply_url"] else None,
            "Link checked": "yes" if j["link_verified"] else "no", "CV / cover letter": docs,
            "Source": j["source"], "Notes (from search)": det.get("notes"),
            "Added": as_date(j["created_at"]), "Last updated": as_date(j["updated_at"]),
            "My notes": notes.get(j["id"]),
        }
        for h, v in vals.items():
            cell = ws.cell(row=r, column=COL[h], value=v)
            cell.font, cell.border = BODY_FONT, THIN
            cell.alignment = Alignment(vertical="top", wrap_text=h in ("Title", "Notes (from search)", "My notes",
                                                                         "Matched skills", "Skill gaps", "Salary", "Location"))
            if isinstance(v, date):
                cell.number_format = "dd mmm yyyy"
        if j["apply_url"]:
            link = ws.cell(row=r, column=COL["Apply link"])
            link.hyperlink, link.font = j["apply_url"], LINK_FONT
        ws.cell(row=r, column=COL["Score"]).number_format = "0.0"
        ws.cell(row=r, column=COL["My notes"]).fill = PatternFill("solid", fgColor="FFF9E5")

    last = max(len(jobs) + 1, 2)
    ref = f"A1:{get_column_letter(len(COLUMNS))}{last}"
    ws.auto_filter.ref = ref
    ws.freeze_panes = "G2"
    band = get_column_letter(COL["Band"])
    for word, color in (("strong", "C6EFCE"), ("shortlist", "FFEB9C"), ("low", "F2F2F2"), ("filtered", "FFC7CE")):
        ws.conditional_formatting.add(f"{band}2:{band}{last}",
                                      CellIsRule(operator="equal", formula=[f'"{word}"'], fill=PatternFill("solid", fgColor=color)))
    dl = get_column_letter(COL["Deadline"])
    ws.conditional_formatting.add(f"{dl}2:{dl}{last}", FormulaRule(
        formula=[f"AND(ISNUMBER({dl}2),{dl}2-TODAY()<=7,{dl}2>=TODAY())"],
        fill=PatternFill("solid", fgColor="FFC7CE"), font=Font(name=FONT, size=10, bold=True, color="9C0006")))

    # ---- Summary sheet (formulas over the Jobs sheet, so it recalculates if rows change)
    summary.column_dimensions["A"].width = 24
    for c in "BCD":
        summary.column_dimensions[c].width = 13
    summary["A1"] = "Job search tracker"
    summary["A1"].font = Font(name=FONT, size=14, bold=True)
    summary["A2"] = f"Last updated {datetime.now().strftime('%d %b %Y, %H:%M')} — rebuilt from the tracker after every search."
    summary["A2"].font = Font(name=FONT, size=9, italic=True, color="595959")
    summary["A3"] = "Only the yellow 'My notes' column on the Jobs sheet is kept between updates; change statuses through /job_hunt."
    summary["A3"].font = Font(name=FONT, size=9, italic=True, color="595959")

    heads = ["Status", "Accounting", "Data", "Total"]
    for c, h in enumerate(heads, 1):
        cell = summary.cell(row=5, column=c, value=h)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
    st, tr = get_column_letter(COL["Status"]), get_column_letter(COL["Track"])
    statuses = [s.replace("_", " ") for s in STATUS_ORDER]
    for i, s in enumerate(statuses, 6):
        summary.cell(row=i, column=1, value=s.capitalize()).font = BODY_FONT
        for c, t in ((2, "Accounting"), (3, "Data")):
            summary.cell(row=i, column=c,
                         value=f'=COUNTIFS(Jobs!${st}:${st},"{s}",Jobs!${tr}:${tr},"{t}")').font = BODY_FONT
        summary.cell(row=i, column=4, value=f"=B{i}+C{i}").font = BODY_FONT
    tot = 6 + len(statuses)
    summary.cell(row=tot, column=1, value="Total").font = Font(name=FONT, bold=True)
    for c in "BCD":
        cell = summary[f"{c}{tot}"]
        cell.value, cell.font = f"=SUM({c}6:{c}{tot - 1})", Font(name=FONT, bold=True)

    row = tot + 2
    summary.cell(row=row, column=1, value="Upcoming deadlines (open jobs)").font = Font(name=FONT, bold=True)
    today = date.today()
    upcoming = sorted((j for j in jobs if isinstance(as_date(j["deadline"]), date) and as_date(j["deadline"]) >= today
                       and j["status"] not in ("skipped", "rejected", "withdrawn", "closed", "submitted")),
                      key=lambda j: j["deadline"])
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
    for attempt in range(8):  # OneDrive sync can hold a brief lock after each write
        try:
            os.replace(tmp, out)
            try:
                alt.unlink(missing_ok=True)
            except PermissionError:
                pass
            return out
        except PermissionError:
            time.sleep(1.5)
    else:  # still locked: most likely open in Excel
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
    jobs = fetch_jobs(db)
    notes = old_notes(out)
    notes.update(old_notes(out.with_name(out.stem + " (new).xlsx")))  # newer copy wins
    written = save(build(jobs, notes), out)
    print(f"exported {len(jobs)} jobs -> {written}")


if __name__ == "__main__":
    main()

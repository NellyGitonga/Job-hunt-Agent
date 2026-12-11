#!/usr/bin/env python3
"""Tracker housekeeping. Run before every search and before exporting to Excel.

    python3 maintain.py [--recheck-links] [--dry-run]

- Closes open vacancies (discovered / shortlisted) first published more than `recency.retain_days`
  days ago (21 by default). Any active job (incl. an application in progress) whose deadline has
  passed is closed too.
  If the original posting date can't be read, the date the job was added is used instead.
- Never touches jobs she has applied to (approved, submitted, interviewing, offer, rejected).
- --recheck-links: re-opens every active job's apply link. A working link updates
  'last verified'; a link that is gone (404/410) closes the job as withdrawn by the employer.
Closed jobs stay in the tracker database (so they are never re-added as duplicates) but are left
out of the Excel workbook.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_config, private_path  # noqa: E402

ACTIVE = ("discovered", "shortlisted", "drafted", "ready_for_review", "awaiting_approval")
IN_PROGRESS = ("drafted", "ready_for_review", "awaiting_approval")  # not closed for age, only for deadline
APPLIED = ("approved", "submitted", "interviewing", "offer", "rejected")


def parse_day(v) -> date | None:
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def link_alive(url: str) -> bool | None:
    """True = page loads, False = gone (404/410), None = can't tell (blocked, timeout)."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20):
            return True
    except urllib.error.HTTPError as e:
        return False if e.code in (404, 410) else None
    except Exception:
        return None


def close(con, job_id: int, frm: str, note: str, dry: bool) -> None:
    print(f"close #{job_id}: {note}")
    if dry:
        return
    now = datetime.now(timezone.utc).isoformat()
    con.execute("UPDATE jobs SET status='closed', updated_at=? WHERE id=?", (now, job_id))
    con.execute("INSERT INTO events(job_id, from_status, to_status, note, at) VALUES (?,?,?,?,?)",
                (job_id, frm, "closed", note, now))


def maintain(con, today: date, retain_days: int, recheck: bool, dry: bool) -> dict:
    con.row_factory = sqlite3.Row
    counts = {"too_old": 0, "expired": 0, "link_gone": 0, "verified": 0, "kept": 0}
    rows = con.execute(f"SELECT * FROM jobs WHERE status IN ({','.join('?' * len(ACTIVE))})", ACTIVE).fetchall()
    for j in rows:
        posted = parse_day(j["posted"]) or parse_day(j["created_at"])
        deadline = parse_day(j["deadline"])
        if posted and (today - posted).days > retain_days and j["status"] not in IN_PROGRESS:
            close(con, j["id"], j["status"], f"auto: first published {posted} (over {retain_days} days)", dry)
            counts["too_old"] += 1
            continue
        if deadline and deadline < today:
            close(con, j["id"], j["status"], f"auto: deadline {deadline} passed", dry)
            counts["expired"] += 1
            continue
        if recheck and j["apply_url"]:
            alive = link_alive(j["apply_url"])
            if alive is False:
                close(con, j["id"], j["status"], "auto: posting removed (link returns 404/410)", dry)
                counts["link_gone"] += 1
                continue
            if alive and not dry:
                now = datetime.now(timezone.utc).isoformat()
                con.execute("INSERT INTO events(job_id, from_status, to_status, note, at) VALUES (?,?,?,?,?)",
                            (j["id"], None, None, "link ok: re-checked by maintain.py", now))
                counts["verified"] += 1
        counts["kept"] += 1
    if not dry:
        con.commit()
    return counts


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recheck-links", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--db")
    a = ap.parse_args(argv)
    retain = int((load_config().get("recency") or {}).get("retain_days", 21))
    db = Path(a.db).expanduser() if a.db else private_path("tracker.db")
    con = sqlite3.connect(db)
    print(maintain(con, date.today(), retain, a.recheck_links, a.dry_run))


if __name__ == "__main__":
    main()

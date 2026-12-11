#!/usr/bin/env python3
"""SQLite application tracker (~/.job_hunt/tracker.db).

Stores job details, scores, document paths and status history - never CV text, ID numbers or
passwords.

Status flow (enforced):
  discovered -> shortlisted | skipped | closed
  shortlisted -> drafted | skipped | closed
  drafted -> ready_for_review | skipped | closed
  ready_for_review -> awaiting_approval | drafted | skipped | closed
  awaiting_approval -> approved (via 'approve' only) | drafted | ready_for_review | skipped | closed
  approved -> submitted | awaiting_approval | withdrawn | closed
  submitted -> interviewing | rejected | offer | withdrawn | closed
  interviewing -> offer | rejected | withdrawn | closed
  skipped / closed -> shortlisted (reopen)

Safety gates:
  * duplicates detected by cleaned URL and by company+title+location;
  * 'approve' needs awaiting_approval + verified link + fact-checked documents + your own words;
  * 'submitted' only after 'approved', and only once per job.

Commands
  init | add FILE|- | check --url U --company C --title T [--location L]
  list [--status S] [--track T] [--min-score N] [--limit N] | show ID
  set-score ID FILE | verify-link ID --ok|--failed [--note N]
  set-status ID STATUS [--note N] | attach-docs ID --cv P --cover P --claims-verified
  approve ID --user-statement "..." | mark-submitted ID [--note N]
  log-search --queries "..." --found N --new N | stats | export-csv PATH
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TRACKS, norm, private_path  # noqa: E402

TRANSITIONS = {
    "discovered": {"shortlisted", "skipped", "closed"},
    "shortlisted": {"drafted", "skipped", "closed"},
    "drafted": {"ready_for_review", "skipped", "closed"},
    "ready_for_review": {"awaiting_approval", "drafted", "skipped", "closed"},
    # application filled in and stopped before the final Submit button
    "awaiting_approval": {"approved", "drafted", "ready_for_review", "skipped", "closed"},
    "approved": {"submitted", "awaiting_approval", "withdrawn", "closed"},
    "submitted": {"interviewing", "rejected", "offer", "withdrawn", "closed"},
    "interviewing": {"offer", "rejected", "withdrawn", "closed"},
    "offer": {"withdrawn", "closed"},
    "rejected": {"closed"},
    "withdrawn": {"closed"},
    "skipped": {"shortlisted", "closed"},
    "closed": {"shortlisted"},
}
TRACKING_PARAMS = {"ref", "source", "src", "gh_src", "trk", "trackingid", "refid", "lipi",
                   "fbclid", "gclid", "mc_cid", "mc_eid", "from"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dedupe_key TEXT NOT NULL UNIQUE,
  canonical_url TEXT UNIQUE,
  track TEXT NOT NULL,
  title TEXT NOT NULL,
  company TEXT NOT NULL,
  location TEXT,
  location_tier TEXT,
  work_mode TEXT,
  salary TEXT,
  deadline TEXT,
  posted TEXT,
  apply_url TEXT,
  source TEXT,
  details_json TEXT,
  status TEXT NOT NULL DEFAULT 'discovered',
  score REAL,
  band TEXT,
  score_json TEXT,
  link_verified INTEGER NOT NULL DEFAULT 0,
  link_note TEXT,
  cv_path TEXT,
  cover_path TEXT,
  claims_verified INTEGER NOT NULL DEFAULT 0,
  approval_statement TEXT,
  approved_at TEXT,
  submitted_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER NOT NULL REFERENCES jobs(id),
  from_status TEXT, to_status TEXT, note TEXT, at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS searches (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  queries TEXT, found INTEGER, new INTEGER, at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    path = private_path("tracker.db")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return con


def canonical_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query)
             if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower() or "https", parts.netloc.lower().removeprefix("www."),
                       path, urlencode(sorted(query)), ""))


def dedupe_key(company: str, title: str, location: str | None) -> str:
    return "|".join(norm(x) for x in (company, title, location or ""))


def find_duplicates(con, url=None, company=None, title=None, location=None) -> list[sqlite3.Row]:
    rows = []
    cu = canonical_url(url)
    if cu:
        rows += con.execute("SELECT * FROM jobs WHERE canonical_url=?", (cu,)).fetchall()
    if company and title:
        rows += con.execute("SELECT * FROM jobs WHERE dedupe_key=?",
                            (dedupe_key(company, title, location),)).fetchall()
        # Same company + title anywhere (e.g. re-posted with a slightly different location)
        rows += [r for r in con.execute("SELECT * FROM jobs WHERE dedupe_key LIKE ?",
                                        (dedupe_key(company, title, None).rstrip("|") + "|%",)).fetchall()]
    uniq = {r["id"]: r for r in rows}
    return list(uniq.values())


def get_job(con, job_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise SystemExit(f"no job with id {job_id}")
    return row


def log_event(con, job_id, frm, to, note=None):
    con.execute("INSERT INTO events(job_id, from_status, to_status, note, at) VALUES (?,?,?,?,?)",
                (job_id, frm, to, note, now()))


def transition(con, job_id: int, to: str, note: str | None = None) -> None:
    job = get_job(con, job_id)
    frm = job["status"]
    if to not in TRANSITIONS.get(frm, set()):
        raise SystemExit(f"job {job_id}: cannot go from '{frm}' to '{to}'. "
                         f"Allowed: {sorted(TRANSITIONS.get(frm, set()))}")
    if to == "approved":
        raise SystemExit("use the 'approve' command (it records your approval statement)")
    if to == "submitted":
        raise SystemExit("use the 'mark-submitted' command")
    if to == "shortlisted" and not job["link_verified"]:
        raise SystemExit(f"job {job_id}: verify the apply link before shortlisting")
    con.execute("UPDATE jobs SET status=?, updated_at=? WHERE id=?", (to, now(), job_id))
    log_event(con, job_id, frm, to, note)


def add_job(con, job: dict) -> tuple[int | None, list[int]]:
    for k in ("title", "company", "track"):
        if not job.get(k):
            raise SystemExit(f"job is missing '{k}'")
    if job["track"] not in TRACKS:
        raise SystemExit(f"track must be one of {TRACKS}")
    dups = find_duplicates(con, job.get("apply_url"), job["company"], job["title"], job.get("location"))
    if dups:
        return None, [d["id"] for d in dups]
    known = {"title", "company", "track", "location", "location_tier", "work_mode", "salary",
             "deadline", "posted", "apply_url", "source"}
    details = {k: v for k, v in job.items() if k not in known}
    cur = con.execute(
        """INSERT INTO jobs(dedupe_key, canonical_url, track, title, company, location, location_tier,
           work_mode, salary, deadline, posted, apply_url, source, details_json, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (dedupe_key(job["company"], job["title"], job.get("location")), canonical_url(job.get("apply_url")),
         job["track"], job["title"], job["company"], job.get("location"), job.get("location_tier"),
         job.get("work_mode"), job.get("salary"), job.get("deadline"), job.get("posted"),
         job.get("apply_url"), job.get("source"), json.dumps(details, ensure_ascii=False), now(), now()))
    log_event(con, cur.lastrowid, None, "discovered", job.get("source"))
    return cur.lastrowid, []


def row_dict(r) -> dict:
    return {k: r[k] for k in r.keys()}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("add"); p.add_argument("job_json")
    p = sub.add_parser("check"); p.add_argument("--url"); p.add_argument("--company")
    p.add_argument("--title"); p.add_argument("--location")
    p = sub.add_parser("list"); p.add_argument("--status"); p.add_argument("--track", choices=TRACKS)
    p.add_argument("--min-score", type=float); p.add_argument("--limit", type=int, default=50)
    p = sub.add_parser("show"); p.add_argument("id", type=int)
    p = sub.add_parser("set-score"); p.add_argument("id", type=int); p.add_argument("score_json")
    p = sub.add_parser("verify-link"); p.add_argument("id", type=int)
    g = p.add_mutually_exclusive_group(required=True); g.add_argument("--ok", action="store_true")
    g.add_argument("--failed", action="store_true"); p.add_argument("--note")
    p = sub.add_parser("set-status"); p.add_argument("id", type=int); p.add_argument("status")
    p.add_argument("--note")
    p = sub.add_parser("attach-docs"); p.add_argument("id", type=int); p.add_argument("--cv", required=True)
    p.add_argument("--cover", required=True); p.add_argument("--claims-verified", action="store_true")
    p = sub.add_parser("approve"); p.add_argument("id", type=int)
    p.add_argument("--user-statement", required=True)
    p = sub.add_parser("mark-submitted"); p.add_argument("id", type=int); p.add_argument("--note")
    p = sub.add_parser("applied-myself", help="she applied on her own, outside the agent")
    p.add_argument("id", type=int); p.add_argument("--user-statement", required=True)
    p = sub.add_parser("log-search"); p.add_argument("--queries", default="")
    p.add_argument("--found", type=int, default=0); p.add_argument("--new", type=int, default=0)
    sub.add_parser("stats")
    p = sub.add_parser("export-csv"); p.add_argument("path")
    a = ap.parse_args(argv)

    con = connect()
    with con:
        if a.cmd == "init":
            print(f"tracker ready: {private_path('tracker.db')}")
        elif a.cmd == "add":
            raw = sys.stdin.read() if a.job_json == "-" else Path(a.job_json).read_text(encoding="utf-8")
            data = json.loads(raw)
            for job in (data if isinstance(data, list) else [data]):
                jid, dups = add_job(con, job)
                print(json.dumps({"added": jid} if jid else {"duplicate_of": dups,
                                  "title": job["title"], "company": job["company"]}))
        elif a.cmd == "check":
            dups = find_duplicates(con, a.url, a.company, a.title, a.location)
            print(json.dumps({"duplicates": [{"id": d["id"], "title": d["title"], "company": d["company"],
                                              "status": d["status"]} for d in dups]}))
            sys.exit(1 if dups else 0)
        elif a.cmd == "list":
            q, args = "SELECT * FROM jobs WHERE 1=1", []
            if a.status:
                q += " AND status=?"; args.append(a.status)
            if a.track:
                q += " AND track=?"; args.append(a.track)
            if a.min_score is not None:
                q += " AND score>=?"; args.append(a.min_score)
            q += " ORDER BY score IS NULL, score DESC, id DESC LIMIT ?"; args.append(a.limit)
            for r in con.execute(q, args):
                print(f"#{r['id']:<4} {r['score'] if r['score'] is not None else '-':>5} "
                      f"{(r['band'] or ''):<9} {r['status']:<16} {r['track']:<10} "
                      f"{r['title']} @ {r['company']} | {r['location'] or ''} | "
                      f"deadline {r['deadline'] or '?'} | {r['apply_url'] or ''}")
        elif a.cmd == "show":
            job = row_dict(get_job(con, a.id))
            job["history"] = [row_dict(e) for e in con.execute(
                "SELECT from_status, to_status, note, at FROM events WHERE job_id=? ORDER BY id", (a.id,))]
            print(json.dumps(job, indent=2, ensure_ascii=False))
        elif a.cmd == "set-score":
            res = json.loads(Path(a.score_json).read_text(encoding="utf-8"))
            con.execute("UPDATE jobs SET score=?, band=?, score_json=?, updated_at=? WHERE id=?",
                        (res["score"], res["band"], json.dumps(res), now(), get_job(con, a.id)["id"]))
            print(f"job {a.id}: score {res['score']} ({res['band']})")
        elif a.cmd == "verify-link":
            get_job(con, a.id)
            con.execute("UPDATE jobs SET link_verified=?, link_note=?, updated_at=? WHERE id=?",
                        (1 if a.ok else 0, a.note, now(), a.id))
            log_event(con, a.id, None, None, f"link {'ok' if a.ok else 'FAILED'}: {a.note or ''}")
            print(f"job {a.id}: link {'verified' if a.ok else 'failed'}")
        elif a.cmd == "set-status":
            transition(con, a.id, a.status, a.note)
            print(f"job {a.id}: {a.status}")
        elif a.cmd == "attach-docs":
            for pth in (a.cv, a.cover):
                if not Path(pth).expanduser().exists():
                    raise SystemExit(f"file not found: {pth}")
            con.execute("UPDATE jobs SET cv_path=?, cover_path=?, claims_verified=?, updated_at=? WHERE id=?",
                        (a.cv, a.cover, 1 if a.claims_verified else 0, now(), get_job(con, a.id)["id"]))
            print(f"job {a.id}: documents attached (fact-checked={a.claims_verified})")
        elif a.cmd == "approve":
            job = get_job(con, a.id)
            problems = []
            if job["status"] != "awaiting_approval":
                problems.append(f"status is '{job['status']}', must be 'awaiting_approval' "
                                "(application completed and stopped before Submit)")
            if not job["link_verified"]:
                problems.append("apply link not verified")
            if not job["claims_verified"]:
                problems.append("documents not fact-checked")
            if len(a.user_statement.strip()) < 3:
                problems.append("approval statement is empty")
            if problems:
                raise SystemExit(f"job {a.id} cannot be approved: " + "; ".join(problems))
            con.execute("UPDATE jobs SET status='approved', approval_statement=?, approved_at=?, updated_at=? WHERE id=?",
                        (a.user_statement, now(), now(), a.id))
            log_event(con, a.id, "awaiting_approval", "approved", f"user: {a.user_statement}")
            print(f"job {a.id}: approved")
        elif a.cmd == "applied-myself":
            # She applied herself (her own documents and submission). This records the fact so the
            # job is kept and tracked; it does not touch the agent's approval gate.
            job = get_job(con, a.id)
            if job["submitted_at"]:
                raise SystemExit(f"job {a.id} was already submitted on {job['submitted_at']}")
            if job["status"] not in ("discovered", "shortlisted", "drafted", "ready_for_review", "awaiting_approval",
                                     "skipped", "closed"):
                raise SystemExit(f"job {a.id}: status '{job['status']}' can't be marked applied")
            con.execute("UPDATE jobs SET status='submitted', submitted_at=?, updated_at=? WHERE id=?",
                        (now(), now(), a.id))
            log_event(con, a.id, job["status"], "submitted", f"applied by her, outside the agent: {a.user_statement}")
            print(f"job {a.id}: recorded as applied (by you)")
        elif a.cmd == "mark-submitted":
            job = get_job(con, a.id)
            if job["submitted_at"]:
                raise SystemExit(f"job {a.id} was already submitted on {job['submitted_at']}")
            if job["status"] != "approved" or not job["approval_statement"]:
                raise SystemExit(f"job {a.id}: only an approved job can be marked submitted")
            con.execute("UPDATE jobs SET status='submitted', submitted_at=?, updated_at=? WHERE id=?",
                        (now(), now(), a.id))
            log_event(con, a.id, "approved", "submitted", a.note)
            print(f"job {a.id}: submitted")
        elif a.cmd == "log-search":
            con.execute("INSERT INTO searches(queries, found, new, at) VALUES (?,?,?,?)",
                        (a.queries, a.found, a.new, now()))
            print("search logged")
        elif a.cmd == "stats":
            by_status = {r[0]: r[1] for r in con.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")}
            by_track = {r[0]: r[1] for r in con.execute("SELECT track, COUNT(*) FROM jobs GROUP BY track")}
            upcoming = [row_dict(r) for r in con.execute(
                """SELECT id, title, company, deadline, status FROM jobs
                   WHERE deadline IS NOT NULL AND deadline >= date('now')
                   AND status IN ('shortlisted','drafted','ready_for_review','awaiting_approval','approved')
                   ORDER BY deadline LIMIT 10""")]
            last = con.execute("SELECT at, found, new FROM searches ORDER BY id DESC LIMIT 1").fetchone()
            print(json.dumps({"by_status": by_status, "by_track": by_track, "upcoming_deadlines": upcoming,
                              "last_search": row_dict(last) if last else None}, indent=2))
        elif a.cmd == "export-csv":
            rows = con.execute("""SELECT id, track, title, company, location, location_tier, score, band,
                                  status, deadline, apply_url, submitted_at FROM jobs ORDER BY id""").fetchall()
            with open(Path(a.path).expanduser(), "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(rows[0].keys() if rows else [])
                w.writerows([tuple(r) for r in rows])
            print(f"exported {len(rows)} jobs to {a.path}")


if __name__ == "__main__":
    main()

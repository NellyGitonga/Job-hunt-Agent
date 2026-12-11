"""Health checks for the job_hunt skill. Run: python3 -m unittest discover -s tests -v

Uses a throwaway JOB_HUNT_HOME and a fictional profile, so no real data is touched.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = tempfile.mkdtemp()
os.environ["JOB_HUNT_HOME"] = TMP
sys.path.insert(0, str(ROOT / "scripts"))

import cv_profile  # noqa: E402
import render_docs  # noqa: E402
import score  # noqa: E402
import tracker  # noqa: E402
import verify_claims  # noqa: E402

PROFILE = {
    "track": "accounting", "source_cv": "Test_CV.pdf", "verified_at": "2026-01-01",
    "name": "Test Person", "headline": "Accountant", "location": {"city": "Nairobi", "country": "Kenya"},
    "skills": {"accounting": ["Bank reconciliations", "IFRS", "VAT returns"],
               "software": ["QuickBooks Online", "MS Excel"], "data": ["Power BI", "SQL"]},
    "experience": [{"title": "Accountant", "employer": "Acme Ltd", "start": "Jan 2022", "end": "Dec 2024",
                    "highlights": ["Cut month-end close time by 30%", "Managed KES 2,000,000 petty cash"],
                    "tools": ["Sage"]}],
    "education": [{"qualification": "BCom Accounting", "institution": "Test University"}],
    "qualifications": [{"name": "CPA(K)", "status": "in progress (Section 5)"}],
    "projects": [], "max_years_claim": 3, "flags": [],
}


class TestScore(unittest.TestCase):
    def test_skill_aliases_and_weights(self):
        job = {"track": "accounting", "location_tier": "remote_open_to_kenya",
               "required_skills": ["QuickBooks", "Excel", "bank reconciliation", "Xero"],
               "components": {"experience": 100, "projects": 0, "education": 100}}
        r = score.score_job(job, PROFILE)
        self.assertEqual(r["components"]["technical_skills"], 75.0)
        self.assertEqual(r["missing_skills"], ["xero"])
        self.assertEqual(r["components"]["qualifications"], 100)

    def test_in_progress_cpa_is_half(self):
        job = {"track": "accounting", "location_tier": "nairobi", "required_qualifications": ["CPA"],
               "components": {"technical_skills": 50, "experience": 50, "projects": 50, "education": 50}}
        r = score.score_job(job, PROFILE)
        self.assertEqual(r["components"]["qualifications"], 50.0)
        self.assertEqual(r["in_progress_qualifications"], ["cpa"])

    def test_kcse_filter(self):
        job = {"track": "accounting", "location_tier": "nairobi", "kcse_requirement": "B+",
               "components": {"technical_skills": 100, "experience": 100, "projects": 100, "education": 100}}
        self.assertEqual(score.score_job(job, PROFILE)["band"], "filtered")
        job["kcse_requirement"] = "C+"
        self.assertEqual(score.score_job(job, PROFILE)["band"], "strong")

    def test_bands_85_70_50(self):
        def band(x):
            job = {"track": "data", "location_tier": "nairobi",
                   "components": {"technical_skills": x, "experience": x, "projects": x, "education": x,
                                  "qualifications": x, "location_eligibility": x}}
            return score.score_job(job, PROFILE)["band"]
        self.assertEqual([band(90), band(75), band(55), band(40)], ["strong", "good", "stretch", "low"])

    def test_ineligible_cap(self):
        job = {"track": "data", "location_tier": "ineligible",
               "components": {"technical_skills": 100, "experience": 100, "projects": 100, "education": 100}}
        self.assertLessEqual(score.score_job(job, PROFILE)["score"], 40)

    def test_weights_sum_to_one(self):
        cfg = json.loads((ROOT / "config" / "search_config.json").read_text())
        self.assertAlmostEqual(sum(cfg["ranking_weights"].values()), 1.0)


class TestVerifyClaims(unittest.TestCase):
    def test_clean_document(self):
        doc = ("### Accountant | Acme Ltd | Nairobi | Jan 2022 – Dec 2024\n"
               "- Cut month-end close time by 30% using QuickBooks and Excel\n- 3 years of IFRS reporting")
        self.assertTrue(verify_claims.check(doc, PROFILE)["clean"])

    def test_catches_fabrication(self):
        doc = ("### Senior Accountant | Big Bank PLC | Nairobi | 2019 – 2024\n"
               "- 7 years of experience; ACCA qualified; used Xero and NetSuite\n- Saved 45% of costs and KES 9,000,000")
        issues = verify_claims.check(doc, PROFILE)["issues"]
        self.assertIn("acca", issues["unverified_terms"])
        self.assertIn("xero", issues["unverified_terms"])
        self.assertIn("45%", issues["unverified_numbers"])
        self.assertTrue(issues["years_claims"])
        self.assertTrue(issues["unknown_employers"])


class TestTracker(unittest.TestCase):
    def test_lifecycle_and_gates(self):
        con = tracker.connect()
        job = {"track": "accounting", "title": "Remote Accountant", "company": "Gate Co",
               "location": "Remote", "apply_url": "https://jobs.lever.co/gate/123?utm_source=x"}
        jid, dups = tracker.add_job(con, job)
        self.assertTrue(jid)
        _, dups = tracker.add_job(con, {**job, "apply_url": "https://jobs.lever.co/gate/123/"})
        self.assertEqual(dups, [jid])
        with self.assertRaises(SystemExit):  # can't shortlist before link is verified
            tracker.transition(con, jid, "shortlisted")
        con.execute("UPDATE jobs SET link_verified=1 WHERE id=?", (jid,))
        for s in ("shortlisted", "drafted", "ready_for_review", "awaiting_approval"):
            tracker.transition(con, jid, s)
        with self.assertRaises(SystemExit):  # approval must use 'approve' with a statement
            tracker.transition(con, jid, "approved")
        con.commit()
        with self.assertRaises(SystemExit):  # documents not fact-checked yet
            tracker.main(["approve", str(jid), "--user-statement", "yes submit"])
        con.execute("UPDATE jobs SET claims_verified=1 WHERE id=?", (jid,)); con.commit()
        tracker.main(["approve", str(jid), "--user-statement", "Yes, submit #1"])
        tracker.main(["mark-submitted", str(jid)])
        with self.assertRaises(SystemExit):  # never twice
            tracker.main(["mark-submitted", str(jid)])


class TestExcelExport(unittest.TestCase):
    def test_export_keeps_my_notes(self):
        try:
            import export_excel
            from openpyxl import load_workbook
        except (ImportError, SystemExit):
            self.skipTest("openpyxl not installed")
        con = tracker.connect()
        tracker.add_job(con, {"track": "data", "title": "Excel Test Analyst", "company": "Sheet Co",
                              "location": "Remote", "apply_url": "https://jobs.lever.co/sheet/1"})
        con.commit()
        out = Path(TMP) / "export" / "tracker.xlsx"
        export_excel.main(["--out", str(out)])
        wb = load_workbook(out)
        self.assertEqual(wb.sheetnames, ["Summary"] + list(export_excel.SHEETS.values()))
        ws = wb["Data Analytics and BI"]
        head = [c.value for c in ws[1]]
        for col in ("Posted", "Last verified", "Sponsorship", "Salary / rate", "Match score", "My notes"):
            self.assertIn(col, head)
        row = next(r for r in range(2, ws.max_row + 1) if ws.cell(row=r, column=2).value == "Excel Test Analyst")
        ws.cell(row=row, column=head.index("My notes") + 1, value="call recruiter")
        wb.save(out)
        export_excel.main(["--out", str(out)])
        wb = load_workbook(out, read_only=True)
        notes = [r[head.index("My notes")] for r in wb["Data Analytics and BI"].iter_rows(min_row=2, values_only=True)]
        wb.close()
        self.assertIn("call recruiter", notes)
        self.assertFalse((out.parent / "tracker (new).xlsx").exists())


class TestMaintenance(unittest.TestCase):
    def test_closes_old_and_expired_keeps_applied(self):
        import maintain
        from datetime import date
        con = tracker.connect()
        old, _ = tracker.add_job(con, {"track": "accounting", "title": "Old Clerk", "company": "Aged Co",
                                       "posted": "2026-11-01"})
        exp, _ = tracker.add_job(con, {"track": "accounting", "title": "Late Clerk", "company": "Past Co",
                                       "posted": "2026-12-05", "deadline": "2026-12-08"})
        fresh, _ = tracker.add_job(con, {"track": "data", "title": "New Analyst", "company": "Fresh Co",
                                         "posted": "2026-12-08", "deadline": "2026-12-30"})
        applied, _ = tracker.add_job(con, {"track": "data", "title": "Applied Analyst", "company": "Kept Co",
                                           "posted": "2026-10-01"})
        con.commit()
        tracker.main(["applied-myself", str(applied), "--user-statement", "I applied on their site"])
        con = tracker.connect()
        maintain.maintain(con, date(2026, 12, 11), 21, recheck=False, dry=False)
        status = {r["id"]: r["status"] for r in con.execute("SELECT id, status FROM jobs")}
        self.assertEqual(status[old], "closed")
        self.assertEqual(status[exp], "closed")
        self.assertEqual(status[fresh], "discovered")
        self.assertEqual(status[applied], "submitted")


class TestProfileAndRender(unittest.TestCase):
    def test_profile_validation(self):
        self.assertEqual(cv_profile.validate_profile(PROFILE), [])
        bad = {**PROFILE, "contact": {"kra_pin": "A000"}}
        self.assertTrue(any("forbidden" in e for e in cv_profile.validate_profile(bad)))

    def test_render_docx_and_txt(self):
        md = Path(TMP) / "cv.md"
        md.write_text("# Test Person\nme@x.com · Nairobi, Kenya\n\n## Summary\nAccountant.\n\n"
                      "## Experience\n### Accountant | Acme Ltd | Jan 2022 – Dec 2024\n- Did **things**\n", encoding="utf-8")
        out = Path(TMP) / "out"
        subprocess.run([sys.executable, str(ROOT / "scripts" / "render_docs.py"), str(md),
                        "--out-dir", str(out), "--basename", "Test_CV", "--formats", "docx,txt"], check=True)
        with zipfile.ZipFile(out / "Test_CV.docx") as z:
            self.assertIn("Acme Ltd", z.read("word/document.xml").decode())
        text = verify_claims.read_doc(out / "Test_CV.docx")
        self.assertIn("Did things", text)
        self.assertIn("EXPERIENCE", (out / "Test_CV.txt").read_text(encoding="utf-8"))


class TestPrivacy(unittest.TestCase):
    def test_no_personal_data_in_skill_folder(self):
        for p in ROOT.rglob("*"):
            if p.is_file() and p.suffix in (".pdf", ".db") and ".git" not in p.parts:
                self.fail(f"personal-looking file inside skill folder: {p}")


if __name__ == "__main__":
    unittest.main()

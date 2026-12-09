#!/usr/bin/env python3
"""Fact-check a tailored CV or cover letter against your verified profile.

Usage: verify_claims.py --track accounting|data DOC [DOC ...]   (.md .txt .html .docx)

Flags anything the profile doesn't support:
  unverified_terms     tools / software / qualifications from config/terms.txt not in the profile
  unverified_numbers   percentages and KES/USD amounts not in the profile
  years_claims         "N years" above profile.max_years_claim
  unknown_employers    "Title | Employer | ..." lines with an employer not in the profile

Exit 0 = clean, 1 = issues (fix and re-run before showing the document for approval).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SKILL_DIR, TRACKS, load_profile, norm  # noqa: E402
from score import canon, profile_quals, profile_skills  # noqa: E402

TERMS_PATH = SKILL_DIR / "config" / "terms.txt"
NUM_RE = re.compile(r"(?:\d[\d,]*(?:\.\d+)?\s?%)|(?:(?:kes|ksh|kshs|usd|\$)\s?\d[\d,]*(?:\.\d+)?\s?[kmb]?)")


def load_terms() -> list[str]:
    terms = []
    for line in TERMS_PATH.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip().lower()
        if line:
            terms.append(line)
    return terms


def read_doc(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        xml = xml.replace("</w:p>", "\n").replace("<w:tab/>", "\t")
        return html.unescape(re.sub(r"<[^>]+>", "", xml))
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".html", ".htm"):
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return text


def present(term: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None


def clean_num(s: str) -> str:
    return re.sub(r"[\s,]", "", s.lower()).replace("kshs", "kes").replace("ksh", "kes")


def check(doc_text: str, profile: dict, terms: list[str] | None = None) -> dict:
    terms = terms if terms is not None else load_terms()
    doc = doc_text.lower()
    evidence = {k: v for k, v in profile.items() if k not in ("flags", "notes")}
    corpus = json.dumps(evidence, ensure_ascii=False).lower()
    known = profile_skills(profile) | profile_quals(profile)

    unverified_terms = [t for t in terms if present(t, doc)
                        and not present(t, corpus) and canon(t) not in known]

    profile_nums = {clean_num(m) for m in NUM_RE.findall(corpus)}
    unverified_numbers = sorted({clean_num(m) for m in NUM_RE.findall(doc)} - profile_nums)

    years_claims = []
    max_years = profile.get("max_years_claim")
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|yrs)", doc):
        if max_years is not None and float(m.group(1)) > float(max_years):
            years_claims.append(f"{m.group(0).strip()} (verified max: {max_years})")

    known_orgs = [norm(e.get("employer", "")) for e in profile.get("experience", [])]
    known_orgs += [norm(e.get("institution", "")) for e in profile.get("education", [])]
    known_orgs += [norm(p.get("name", "")) for p in profile.get("projects", []) if isinstance(p, dict)]
    unknown_employers = []
    for line in doc_text.splitlines():
        s = line.strip().lstrip("#").strip()
        if "|" not in s or s.startswith(("-", "*")) or "@" in s:
            continue
        parts = [norm(p) for p in s.split("|")]
        if len(parts) >= 2 and parts[1] and len(parts[1].split()) <= 6 \
                and not re.search(r"\d{6,}", s.replace(" ", "")):
            emp = parts[1]
            if not any(emp in k or k in emp for k in known_orgs if k):
                unknown_employers.append(s.split("|")[1].strip())

    issues = {k: v for k, v in {"unverified_terms": unverified_terms,
                                "unverified_numbers": unverified_numbers,
                                "years_claims": years_claims,
                                "unknown_employers": unknown_employers}.items() if v}
    return {"clean": not issues, "issues": issues}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--track", choices=TRACKS, required=True)
    ap.add_argument("documents", nargs="+")
    a = ap.parse_args()
    profile, terms, ok = load_profile(a.track), load_terms(), True
    for d in a.documents:
        res = check(read_doc(Path(d).expanduser()), profile, terms)
        ok &= res["clean"]
        print(json.dumps({"document": Path(d).name, **res}, indent=2))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

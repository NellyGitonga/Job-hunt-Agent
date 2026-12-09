#!/usr/bin/env python3
"""Find CVs, extract their text privately, and validate the verified profiles.

You keep two CVs (accounting and data), so each has its own profile:
  ~/.job_hunt/profiles/accounting.json and ~/.job_hunt/profiles/data.json

Subcommands
  discover [DIR]                 List PDF CVs in DIR (default: cv_directory in config), de-duplicated.
  extract PDF --track T [--print] Extract text to ~/.job_hunt/cv_text_<T>.txt (printed only with --print).
  validate [--track T]           Check profile JSON(s) against the required shape.
  summary [--track T]            Non-sensitive summary (counts, no contact details).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TRACKS, load_config, private_path, profile_path, write_private  # noqa: E402

REQUIRED = {
    "track": str, "source_cv": str, "verified_at": str, "name": str, "headline": str,
    "location": dict, "skills": dict, "experience": list, "education": list,
    "qualifications": list, "projects": list, "max_years_claim": (int, float), "flags": list,
}
EXPERIENCE_KEYS = ("title", "employer", "start", "end", "highlights")
FORBIDDEN_KEYS = {"national_id", "id_number", "passport", "kra_pin", "password", "nhif", "sha",
                  "nssf", "bank_account", "mpesa", "date_of_birth", "dob"}


def discover(folder: Path) -> list[dict]:
    if not folder.is_dir():
        return []
    seen, out = set(), []
    for pdf in sorted(folder.rglob("*.pdf")):
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        out.append({"path": str(pdf), "name": pdf.name, "sha256": digest[:12],
                    "modified": datetime.fromtimestamp(pdf.stat().st_mtime).strftime("%Y-%m-%d")})
    return out


def extract_text(pdf: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(str(pdf))
        parts = [page.extract_text() or "" for page in reader.pages]
        links = []
        for page in reader.pages:
            for annot in page.get("/Annots") or []:
                obj = annot.get_object()
                uri = (obj.get("/A") or {}).get("/URI")
                if uri:
                    links.append(str(uri))
        text = "\n".join(parts)
        if links:
            text += "\n\n[LINKS]\n" + "\n".join(dict.fromkeys(links))
        return text
    except ImportError:
        pass
    if shutil.which("pdftotext"):
        res = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True)
        if res.returncode == 0:
            return res.stdout
    raise SystemExit("Cannot read PDFs: install pypdf with  python3 -m pip install --user pypdf")


def _walk_keys(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, f"{path}.{k}" if path else k
            yield from _walk_keys(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_keys(v, f"{path}[{i}]")


def validate_profile(profile: dict) -> list[str]:
    errors = []
    for key, typ in REQUIRED.items():
        if key not in profile:
            errors.append(f"missing key: {key}")
        elif not isinstance(profile[key], typ):
            errors.append(f"{key} has wrong type")
    if profile.get("track") not in TRACKS:
        errors.append(f"track must be one of {TRACKS}")
    for i, exp in enumerate(profile.get("experience", []) or []):
        for k in EXPERIENCE_KEYS:
            if k not in exp:
                errors.append(f"experience[{i}] missing {k}")
    for i, ed in enumerate(profile.get("education", []) or []):
        if "institution" not in ed:
            errors.append(f"education[{i}] missing institution")
    for k, where in _walk_keys(profile):
        if k.lower() in FORBIDDEN_KEYS:
            errors.append(f"forbidden personal identifier stored at {where} - remove it")
    return errors


def tracks_arg(t: str | None) -> list[str]:
    return [t] if t else list(TRACKS)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("discover"); p.add_argument("folder", nargs="?")
    p = sub.add_parser("extract"); p.add_argument("pdf"); p.add_argument("--track", choices=TRACKS, required=True)
    p.add_argument("--print", action="store_true")
    p = sub.add_parser("validate"); p.add_argument("--track", choices=TRACKS)
    p = sub.add_parser("summary"); p.add_argument("--track", choices=TRACKS)
    a = ap.parse_args(argv)

    if a.cmd == "discover":
        folder = Path(a.folder or load_config()["cv_directory"]).expanduser()
        found = discover(folder)
        print(json.dumps({"folder": str(folder), "cvs": found}, indent=2))
        if not found:
            sys.exit(2)
    elif a.cmd == "extract":
        pdf = Path(a.pdf).expanduser()
        if not pdf.is_file():
            raise SystemExit(f"not a file: {pdf}")
        text = extract_text(pdf)
        if len(text.strip()) < 200:
            raise SystemExit("Very little text found - the PDF may be a scanned image. Export it again from Word/Google Docs.")
        out = private_path(f"cv_text_{a.track}.txt")
        write_private(out, text)
        write_private(private_path(f"selected_cv_{a.track}.json"), json.dumps(
            {"path": str(pdf), "extracted_at": datetime.now(timezone.utc).isoformat()}, indent=2))
        print(text if a.print else f"Extracted {len(text)} characters to {out}")
    elif a.cmd == "validate":
        bad = False
        for t in tracks_arg(a.track):
            p = profile_path(t)
            if not p.exists():
                print(f"{t}: MISSING ({p})"); bad = True; continue
            errs = validate_profile(json.loads(p.read_text(encoding="utf-8")))
            print(f"{t}: {'OK' if not errs else 'INVALID'}")
            for e in errs:
                print(f"  - {e}")
            bad |= bool(errs)
        sys.exit(1 if bad else 0)
    elif a.cmd == "summary":
        for t in tracks_arg(a.track):
            p = profile_path(t)
            if not p.exists():
                print(f"{t}: no profile yet"); continue
            pr = json.loads(p.read_text(encoding="utf-8"))
            print(json.dumps({
                "track": t, "headline": pr.get("headline"),
                "skills": {g: len(v) for g, v in pr.get("skills", {}).items()},
                "roles": [f"{e.get('title')} @ {e.get('employer')} ({e.get('start')}–{e.get('end')})"
                          for e in pr.get("experience", [])],
                "education": [ed.get("qualification", "") + " – " + ed.get("institution", "")
                              for ed in pr.get("education", [])],
                "qualifications": pr.get("qualifications", []),
                "max_years_claim": pr.get("max_years_claim"),
                "flags": pr.get("flags", []),
            }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

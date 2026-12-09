"""Shared paths and helpers for the job_hunt skill.

Personal data (CV text, profiles, tracker DB, generated documents) lives OUTSIDE the skill
folder, in JOB_HUNT_HOME (default ~/.job_hunt), with owner-only permissions.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = SKILL_DIR / "config" / "search_config.json"
TRACKS = ("accounting", "data")


def data_home() -> Path:
    home = Path(os.environ.get("JOB_HUNT_HOME", Path.home() / ".job_hunt")).expanduser()
    home.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(home, 0o700)
    except OSError:
        pass
    return home


def private_path(*parts: str) -> Path:
    p = data_home().joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def profile_path(track: str) -> Path:
    if track not in TRACKS:
        raise SystemExit(f"unknown track {track!r}; expected one of {TRACKS}")
    return private_path("profiles", f"{track}.json")


def load_profile(track: str) -> dict:
    p = profile_path(track)
    if not p.exists():
        raise SystemExit(f"No verified {track} profile at {p}. Run '/job_hunt setup' first.")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def norm(s: str | None) -> str:
    """Lower-case, strip punctuation (keeping + # . & for C#, A&R etc.), collapse whitespace."""
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9+#.&()]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

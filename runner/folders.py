"""Folders of the QA suite: sprint and results folders, and repos the plans need. Standard library only."""
from __future__ import annotations

import re
from pathlib import Path

from runner import plans
from runner.env import ROOT

SPRINTS = ROOT / "sprints"
RESULTS = ROOT / "results"
REPOS = ROOT / "repos"

REPO_ENTRY_RE = re.compile(r"^[A-Za-z0-9][\w.-]*(@[\w./-]+)?$")  # what may be written to repos.txt


# ── Sprint and results folders ───────────────────────────────────────────────

def recency_key(d: Path) -> float:
    """When a folder was last used: its newest .md file (any depth), else the folder itself."""
    times = [p.stat().st_mtime for p in d.rglob("*.md")]
    return max(times, default=d.stat().st_mtime)


def subfolders(parent: Path) -> list[Path]:
    """Folders of parent, most recently modified first. Skips names starting with . or _."""
    if not parent.is_dir():
        return []
    return sorted((d for d in parent.iterdir() if d.is_dir() and not d.name.startswith((".", "_"))),
                  key=recency_key, reverse=True)


def results_folder_for(src: Path, results: Path = RESULTS, root: Path = ROOT) -> Path | None:
    """results/ folder for a sprint folder: the same name (the Jira sprint name)."""
    if src == root / "tests":
        return None
    return results / src.name


# ── Repos ────────────────────────────────────────────────────────────────────

def repo_name(entry: str) -> str:
    return entry.split("@", 1)[0].strip().lower()


def missing_repos(text: str, repos: Path = REPOS) -> list[str]:
    """Repos the plan's code checks name that are neither in repos/repos.txt nor in repos/."""
    entries = plans.repos(text)
    try:
        listed = {repo_name(ln) for ln in (repos / "repos.txt").read_text(
            encoding="utf-8-sig", errors="replace").splitlines() if ln.strip()}
    except OSError:
        listed = set()
    out, seen = [], set()
    for e in entries:
        name = repo_name(e)
        if (REPO_ENTRY_RE.match(e) and name not in seen and name not in listed
                and not (repos / name).is_dir()):
            seen.add(name)
            out.append(e)
    return out

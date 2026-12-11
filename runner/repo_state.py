"""Record which commit each repo in repos/ is on, before and after an update.
Standard library only.

    python runner/repo_state.py save <file>       before the update
    python runner/repo_state.py compare <file>    after the update

save writes, for every folder in repos/ that has .git:
    {name: {"branch", "before", "before_date", "saved"}}
compare adds "after", "after_date", "changed" (before != after),
"diff_available" (the before commit is still in the clone, so a diff works)
and "updated" (the clone was fetched or cloned after save).

Code checks (.claude/skills/test-plan/code-check.md) read this file. It never holds remote URLs
or anything from .env. Always exits 0 unless repos/ is missing, so one broken
repo never stops a run.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOS = ROOT / "repos"
TIMEOUT = 30  # seconds per git command


def git(repo: Path, *args: str) -> str | None:
    """Run one git command in repo; its output, or None if it failed."""
    kwargs: dict = {"capture_output": True, "text": True, "encoding": "utf-8",
                    "errors": "replace", "timeout": TIMEOUT, "stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], **kwargs)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def head(repo: Path) -> tuple[str | None, str | None, str | None]:
    """(branch, short hash, commit date ISO)."""
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    log = git(repo, "log", "-1", "--format=%h|%cI")
    sha, _, date = (log or "").partition("|")
    return branch, sha or None, date or None


def repo_dirs() -> list[Path]:
    return sorted(d for d in REPOS.iterdir()
                  if d.is_dir() and not d.name.startswith(".") and (d / ".git").exists())


def touched_since(repo: Path, since: float) -> bool:
    """True if git fetched or cloned into repo after `since` (file times only)."""
    marks = [repo / ".git" / "FETCH_HEAD", repo / ".git" / "HEAD"]
    return any(p.is_file() and p.stat().st_mtime >= since for p in marks)


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(path: Path) -> None:
    now = time.time()
    state = {}
    for d in repo_dirs():
        branch, sha, date = head(d)
        state[d.name] = {"branch": branch, "before": sha, "before_date": date, "saved": now}
    write(path, state)
    print(f"Saved the state of {len(state)} repos to {rel(path)}")


def compare(path: Path) -> None:
    state = load(path)
    changed = 0
    for d in repo_dirs():
        entry = state.setdefault(d.name, {"branch": None, "before": None, "before_date": None})
        branch, sha, date = head(d)
        before = entry.get("before")
        entry.update(branch=branch or entry.get("branch"), after=sha, after_date=date,
                     changed=bool(sha) and sha != before)
        entry["updated"] = touched_since(d, entry["saved"]) if entry.get("saved") else True
        entry["diff_available"] = bool(before) and git(d, "cat-file", "-e", f"{before}^{{commit}}") is not None
        if entry["changed"]:
            changed += 1
            print(f"changed  {d.name} ({entry['branch']}): {before or 'new'} -> {sha} ({date})")
    for name, entry in state.items():
        if not (REPOS / name / ".git").exists():
            entry.update(after=None, after_date=None, changed=False, updated=False, diff_available=False)
            print(f"missing  {name}: no longer in repos/")
    not_updated = [n for n, e in state.items() if not e.get("updated")]
    write(path, state)
    print(f"{changed} of {len(state)} repos changed"
          + (f"; not updated in this run: {', '.join(not_updated)}" if not_updated else ""))


def write(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("save", "compare"):
        print("usage: python runner/repo_state.py save|compare <file>")
        return 2
    if not REPOS.is_dir():
        print(f"No repos/ folder at {REPOS}")
        return 1
    path = Path(sys.argv[2])
    path = path if path.is_absolute() else ROOT / path
    (save if sys.argv[1] == "save" else compare)(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

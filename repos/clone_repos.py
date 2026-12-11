"""Clone or update the app repos that code checks read. Standard library only.

    python clone_repos.py --file repos.txt        (run from the repos/ folder)

Copy env.example to .env in this folder and fill it in (git ignores .env and the cloned repos):

    GIT_BASE=https://github.com/your-org      or  git@github.com:your-org   (SSH)
    GIT_USER=your-user                        (HTTPS only)
    GIT_TOKEN=a read-only token               (HTTPS only)
    GIT_BRANCH=main                           (default branch when a line has no @branch)

repos.txt: one repo per line, "name" or "name@branch". Lines starting with # are ignored.

For each repo: clone it if missing, otherwise fetch and move to the latest commit of
its branch (fast-forward only; local changes are never overwritten). The token is
passed per command and never stored in the clone or printed. Exit code 0 even if
some repos fail, so one broken repo never stops a run; failures are listed.
"""
from __future__ import annotations

import argparse
import base64
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENTRY_RE = re.compile(r"^([A-Za-z0-9][\w.-]*)(?:@([\w./-]+))?$")


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return env
    for raw in lines:
        line = raw.strip().removeprefix("export ").strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip("\"'")
    return env


def git(args: list[str], auth: list[str], cwd: Path) -> tuple[int, str]:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # never wait for a password prompt
    r = subprocess.run(["git", *auth, *args], cwd=cwd, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def main() -> int:
    p = argparse.ArgumentParser(description="Clone or update the repos listed in repos.txt.")
    p.add_argument("--file", default="repos.txt")
    a = p.parse_args()

    cfg = {**load_env(HERE / ".env"), **{k: v for k, v in os.environ.items() if k.startswith("GIT_")}}
    base = cfg.get("GIT_BASE", "").rstrip("/")
    if not base:
        print("error: set GIT_BASE in repos/.env (e.g. https://github.com/your-org)")
        return 1
    ssh = base.startswith(("git@", "ssh://"))
    auth: list[str] = []
    if not ssh and cfg.get("GIT_USER") and cfg.get("GIT_TOKEN"):
        basic = base64.b64encode(f"{cfg['GIT_USER']}:{cfg['GIT_TOKEN']}".encode()).decode()
        auth = ["-c", f"http.extraHeader=Authorization: Basic {basic}"]
    default_branch = cfg.get("GIT_BRANCH", "main")
    sep = ":" if base.startswith("git@") and base.count("/") == 0 else "/"

    try:
        lines = (HERE / a.file).read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        print(f"error: {a.file} not found in {HERE}")
        return 1

    failed = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = ENTRY_RE.match(line)
        if not m:
            print(f"skip   {line} (not a repo name)")
            continue
        name, branch = m.group(1), m.group(2) or default_branch
        target = HERE / name
        if (target / ".git").is_dir():
            code, out = git(["fetch", "--prune", "origin"], auth, target)
            if code == 0:
                code, out = git(["checkout", branch], [], target)
            if code == 0:
                code, out = git(["merge", "--ff-only", f"origin/{branch}"], [], target)
            action = "update"
        else:
            url = f"{base}{sep}{name}.git"
            code, out = git(["clone", "--branch", branch, url, name], auth, HERE)
            action = "clone "
        if code == 0:
            print(f"{action} {name}@{branch}: ok")
        else:
            first = out.splitlines()[-1] if out else "failed"
            token = cfg.get("GIT_TOKEN", "")
            if token:
                first = first.replace(token, "***")
            print(f"{action} {name}@{branch}: FAILED ({first})")
            failed.append(name)

    if failed:
        print(f"{len(failed)} repo(s) failed: {', '.join(failed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

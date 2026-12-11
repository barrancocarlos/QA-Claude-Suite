"""Open, check or close the Chrome profile of each test user.

    python runner/browsers.py admin checker      open these profiles
    python runner/browsers.py all                open every profile
    python runner/browsers.py --status           which profiles are running
    python runner/browsers.py --close checker    close one (or: --close all)
    python runner/browsers.py --list             users, ports and folders
    python runner/browsers.py admin --blank      open without the app URL
    python runner/browsers.py --status --json    status as JSON (for the control page)

Exit code 0 when everything worked, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow "python runner/browsers.py" from qa-suite
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "runner"

from runner import chrome  # noqa: E402
from runner.env import load_env  # noqa: E402
from runner.users import USERS, ConfigError, chrome_path, resolve_all  # noqa: E402


def expand(names: list[str]) -> list[str]:
    out: list[str] = []
    for n in names:
        n = n.lower()
        out.extend(USERS if n == "all" else [n])
    return out


def line(name: str, port: int, state: str, extra: str = "") -> str:
    return f"{name:<10} {port:<6} {state:<16} {extra}".rstrip()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Open Chrome profiles for test users.")
    p.add_argument("users", nargs="*", help=f"user names or 'all' ({', '.join(USERS)})")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true", help="show which profiles are running")
    g.add_argument("--close", action="store_true", help="close the given profiles")
    g.add_argument("--list", action="store_true", help="show users, ports and folders")
    p.add_argument("--blank", action="store_true", help="open about:blank instead of the app URL")
    p.add_argument("--json", action="store_true", help="with --status or --list: print as JSON")
    p.add_argument("--env", help="path to .env (default: qa-suite/.env)")
    a = p.parse_args(argv)

    try:
        env = load_env(a.env)
        names = expand(a.users) if a.users else (list(USERS) if (a.status or a.list) else [])
        if not names:
            p.print_help()
            return 1
        profiles = resolve_all(names, env)
    except (ConfigError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if a.json and not (a.status or a.list):
        p.error("--json only works with --status or --list")

    if a.list and a.json:
        print(json.dumps([{"user": pr.user.name, "app": pr.user.app, "port": pr.port,
                           "folder": str(pr.profile_dir), "role": pr.user.role} for pr in profiles]))
        return 0

    if a.status and a.json:
        out = []
        for pr in profiles:
            info = chrome.debugger_info(pr.port)
            out.append({"user": pr.user.name, "app": pr.user.app, "port": pr.port,
                        "running": info is not None, "browser": (info or {}).get("Browser", "")})
        print(json.dumps(out))
        return 0

    if a.list:
        for pr in profiles:
            print(line(pr.user.name, pr.port, pr.user.app, f"{pr.profile_dir}  ({pr.user.role})"))
        return 0

    if a.status:
        for pr in profiles:
            info = chrome.debugger_info(pr.port)
            state = "running" if info else "not running"
            print(line(pr.user.name, pr.port, state, info.get("Browser", "") if info else ""))
        return 0

    ok = True
    if a.close:
        for pr in profiles:
            try:
                print(line(pr.user.name, pr.port, chrome.close(pr)))
            except chrome.ChromeError as e:
                ok = False
                print(line(pr.user.name, pr.port, "FAILED", str(e)))
        return 0 if ok else 1

    try:
        exe = chrome_path(env)
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for pr in profiles:
        url = "about:blank" if a.blank or not pr.start_url else pr.start_url
        try:
            state = chrome.start(pr, exe, open_url=not a.blank)
            note = "" if pr.start_url or a.blank else f"(no {pr.user.app} URL in .env)"
            print(line(pr.user.name, pr.port, state, note or (url if state == "started" else "")))
        except chrome.ChromeError as e:
            ok = False
            print(line(pr.user.name, pr.port, "FAILED", str(e)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

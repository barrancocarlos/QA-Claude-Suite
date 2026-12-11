"""Who the test users are, and which Chrome profile each one gets.

Defaults live here (shared through git). Each machine can override them in .env:

    QA_CHROME_ROOT=D:\\qa-chrome          # parent folder for every profile
                                         # (default: qa-suite\\.chrome-profiles;
                                         #  relative paths start at qa-suite)
    CHROME_PATH=...\\chrome.exe           # Chrome executable
    <PREFIX>_CDP_PORT=9230               # e.g. CHECKER_CDP_PORT
    <PREFIX>_PROFILE_DIR=D:\\somewhere    # e.g. CHECKER_PROFILE_DIR

Credentials (<PREFIX>_USER / _PASSWORD / _TOTP_SECRET) are NOT read here.
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from .env import ROOT

DEFAULT_CHROME_ROOT = ROOT / ".chrome-profiles"  # qa-suite\.chrome-profiles (git-ignored)
DEFAULT_CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]

# App name -> .env key holding its URL
APPS = {
    "finance": "DEV_FINANCE_URL",       # customer app (realm customer)
    "backoffice": "DEV_BACKOFFICE_URL",  # company operators
}


@dataclass(frozen=True)
class User:
    name: str    # name used on the command line
    prefix: str  # .env prefix: <PREFIX>_USER, <PREFIX>_PASSWORD, ...
    app: str     # key in APPS
    port: int    # default remote-debugging port
    role: str    # one-line description


USERS: dict[str, User] = {u.name: u for u in [
    User("finance",   "FINANCE",    "finance",    9221, "Finance customer (frontend)"),
    User("admin",     "ADMIN",      "backoffice", 9222, "Backoffice admin (requests, four-eyes)"),
    User("checker",   "CHECKER",    "backoffice", 9223, "Backoffice checker (approves, four-eyes)"),
    User("adminroot", "ADMIN_ROOT", "backoffice", 9224, "Backoffice admin with root permissions"),
]}


@dataclass(frozen=True)
class Profile:
    user: User
    port: int
    profile_dir: Path
    start_url: str | None  # None -> opens about:blank


class ConfigError(Exception):
    pass


def resolve(name: str, env: dict[str, str]) -> Profile:
    """Apply .env overrides to a user's defaults."""
    if name not in USERS:
        raise ConfigError(f"Unknown user '{name}'. Known: {', '.join(USERS)}")
    user = USERS[name]

    port_raw = env.get(f"{user.prefix}_CDP_PORT", "").strip()
    if port_raw:
        if not port_raw.isdigit() or not 1024 <= int(port_raw) <= 65535:
            raise ConfigError(f"{user.prefix}_CDP_PORT must be a number between 1024 and 65535")
        port = int(port_raw)
    else:
        port = user.port

    dir_raw = env.get(f"{user.prefix}_PROFILE_DIR", "").strip()
    root = Path(env.get("QA_CHROME_ROOT", "").strip() or DEFAULT_CHROME_ROOT)
    if not root.is_absolute():
        root = ROOT / root  # relative paths are relative to qa-suite
    profile_dir = Path(dir_raw) if dir_raw else root / user.name

    start_url = env.get(APPS[user.app], "").strip() or None
    return Profile(user, port, profile_dir, start_url)


def resolve_all(names: list[str], env: dict[str, str]) -> list[Profile]:
    """Resolve several users and reject two users sharing a port or folder."""
    profiles = [resolve(n, env) for n in dict.fromkeys(names)]  # keeps order, drops repeats
    everyone = [resolve(n, env) for n in USERS]  # check clashes across all users, not just these
    seen_ports: dict[int, str] = {}
    seen_dirs: dict[str, str] = {}
    for p in everyone:
        d = str(p.profile_dir).lower()
        if p.port in seen_ports:
            raise ConfigError(f"{p.user.name} and {seen_ports[p.port]} both use port {p.port}")
        if d in seen_dirs:
            raise ConfigError(f"{p.user.name} and {seen_dirs[d]} both use folder {p.profile_dir}")
        seen_ports[p.port] = p.user.name
        seen_dirs[d] = p.user.name
    return profiles


def chrome_path(env: dict[str, str]) -> str:
    override = env.get("CHROME_PATH", "").strip()
    if override:
        if not Path(override).is_file():
            raise ConfigError(f"CHROME_PATH points to a missing file: {override}")
        return override
    candidates = list(DEFAULT_CHROME_PATHS)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(str(Path(local) / "Google/Chrome/Application/chrome.exe"))
    for c in candidates:
        if Path(c).is_file():
            return c
    for name in ("chrome", "google-chrome", "chromium"):  # non-Windows fallback
        found = shutil.which(name)
        if found:
            return found
    raise ConfigError("Chrome not found. Set CHROME_PATH in .env")

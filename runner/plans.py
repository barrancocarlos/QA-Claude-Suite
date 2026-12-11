"""Reading plans, reports and planning logs. Standard library only.

This is the only code that reads text out of plans and reports. The formats are
written down in .claude/skills/test-plan/template.md ("FORMATS THE CONTROL PAGE READS"):

  - the qa-plan field block on line 1 of a plan (tasks, sprint, users, estimate_min,
    code_checks, repos)
  - the report header (RESULT, REASON, USER, STEP)
  - the planning answer's last line, PLAN_FILE: <path>

Plans written before the field block existed are read with the old text patterns.
Those fallbacks are marked TEMPORARY and can go once no such plan is run any more.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")

# ── Field block ──────────────────────────────────────────────────────────────

FIELD_BLOCK_RE = re.compile(r"^[ \t]*<!--[ \t]*qa-plan[ \t]*\r?\n(.*?)^[ \t]*-->", re.MULTILINE | re.DOTALL)
EMPTY_VALUES = {"", "none", "-", "—"}


def read_fields(text: str) -> dict[str, str] | None:
    """The plan's qa-plan field block as {key: value}, or None if the plan has none."""
    m = FIELD_BLOCK_RE.search(text.lstrip("﻿"))
    if not m:
        return None
    fields = {}
    for line in m[1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip().lower()] = value.strip()
    return fields


def _list(value: str) -> list[str]:
    items = [v.strip(" `") for v in value.split(",")]
    return [v for v in items if v.lower() not in EMPTY_VALUES]


def _field(text: str, key: str) -> str | None:
    """A field's value, or None if the plan has no field block or no such key."""
    fields = read_fields(text)
    return None if fields is None else fields.get(key)


# ── TEMPORARY: patterns for plans written before the field block ─────────────

_OLD_USER_RE = re.compile(r"chrome-(finance|adminroot|admin|checker)\b")
_OLD_R_CASE_RE = re.compile(r"^#{1,6}\s*(R-\d+)", re.MULTILINE)  # code-check headings: ### R-01 …
_OLD_ESTIMATE_RE = re.compile(r"^\|\s*Estimated run\s*\|\s*~?\s*(\d+)\s*min", re.MULTILINE | re.IGNORECASE)
_OLD_REPOS_LINE_RE = re.compile(r"^Repos:\s*(.+)$", re.MULTILINE | re.IGNORECASE)  # R-case: Repos: a, b@dev
# even older plans: "ledger-service (not cloned; …)" or "infra-manifests (PR #1298) is not cloned"
_OLD_NOT_CLONED_RE = re.compile(
    r"`?([A-Za-z0-9][\w.]*[-_][\w.-]*)`?\s*(?:\([^)]*\)\s*)?(?:\(not cloned|is not cloned)", re.IGNORECASE)


# ── What a plan needs ────────────────────────────────────────────────────────

def users(text: str) -> list[str]:
    """Users (windows) the plan needs: finance, admin, checker, adminroot."""
    value = _field(text, "users")
    if value is not None:
        return _list(value)
    return list(dict.fromkeys(_OLD_USER_RE.findall(text)))  # TEMPORARY fallback


def code_checks(text: str) -> list[str]:
    """R-case ids: R-01, R-02…"""
    value = _field(text, "code_checks")
    if value is not None:
        return _list(value)
    return list(dict.fromkeys(_OLD_R_CASE_RE.findall(text)))  # TEMPORARY fallback


def estimate_min(text: str) -> int | None:
    """The plan's run estimate in minutes, or None."""
    value = _field(text, "estimate_min")
    if value is not None:
        m = re.search(r"\d+", value)
        return int(m[0]) if m else None
    m = _OLD_ESTIMATE_RE.search(text)  # TEMPORARY fallback
    return int(m[1]) if m else None


def time_limit_min(estimate: int | None) -> int:
    """Default run time limit: the estimate plus 30%, rounded up to 5 minutes, between 30 and 180.
    30 when there is no estimate."""
    if not estimate:
        return 30
    return min(180, max(30, -(-estimate * 13 // 50) * 5))


def repos(text: str) -> list[str]:
    """Repos the code checks need, as written (name or name@branch), once each."""
    value = _field(text, "repos")
    if value is not None:
        return list(dict.fromkeys(_list(value)))
    entries = []  # TEMPORARY fallback
    for line in _OLD_REPOS_LINE_RE.findall(text):
        entries += [e.strip(" `") for e in re.split(r"[,·;]", line)]
    entries += _OLD_NOT_CLONED_RE.findall(text)
    return list(dict.fromkeys(e for e in entries if e))


# ── Reports ──────────────────────────────────────────────────────────────────

HEADER_LINES = 6
_HEADER_LINE_RE = re.compile(r"^[A-Z ]+:")


def parse_report_header(text: str) -> dict[str, str]:
    """{RESULT, REASON, USER, STEP…} from the report's first lines (uppercase "KEY: value")."""
    head = {}
    for line in text.lstrip("﻿").splitlines()[:HEADER_LINES]:
        if ":" in line and line.split(":", 1)[0].isupper():
            k, v = line.split(":", 1)
            head[k.strip()] = v.strip()
    return head


def read_report_header(report: Path) -> dict[str, str]:
    try:
        return parse_report_header(report.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return {}


def report_body(text: str) -> list[str]:
    """The report's lines without the header (and blank lines before the body)."""
    body = text.lstrip("﻿").splitlines()
    while body and (not body[0].strip() or _HEADER_LINE_RE.match(body[0])):
        body.pop(0)
    return body


def linked_images(md: Path, text: str) -> list[Path]:
    """Images the report links to (relative paths), else images next to the report."""
    found = []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        p = (md.parent / target.replace("%20", " ")).resolve()
        if p.suffix.lower() in IMAGE_EXT and p.is_file() and p not in found:
            found.append(p)
    if not found:
        found = sorted(p for p in md.parent.iterdir() if p.suffix.lower() in IMAGE_EXT)
    return found


# ── Planning log ─────────────────────────────────────────────────────────────

PLAN_FILE_RE = re.compile(r"PLAN_FILE:\s*(.+?\.md)")


def plan_file_from_log(lines: list[str]) -> str | None:
    """The path after the last PLAN_FILE: in a planning run's log, as written (may be relative).

    Lines that are JSON (Claude's stream-json) count only if they are the final "result" event."""
    for raw in reversed(lines):
        text = raw
        if raw.strip().startswith("{"):
            try:
                ev = json.loads(raw)
                text = (ev.get("result") or "") if ev.get("type") == "result" else ""
            except ValueError:
                continue
        m = PLAN_FILE_RE.search(text or "")
        if m:
            return m[1].strip().strip("`").replace("\\", "/")
    return None

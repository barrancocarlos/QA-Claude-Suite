"""Tests for runner/plans.py: field block, old-plan fallback, report header, PLAN_FILE. No network."""
import json

import pytest

from runner import plans

NEW_PLAN = """<!-- qa-plan
format: 1
tasks: DEMO-3273, DEMO-3274
sprint: Sprint 12
users: admin, adminroot
estimate_min: 40
code_checks: R-01, R-02
repos: wallet-service, web-frontend@dev, wallet-service
-->
# DEMO-3273 · Retire legacy wallets · Test plan

| Estimated run | ~95 min |

Prose mentions chrome-finance and chrome-checker, which the field block overrides.

### R-09 — something else
Repos: other-service
"""

OLD_PLAN = """# DEMO-2537 · Customer accounts · Test plan

| Item | Value |
|---|---|
| Users | `admin` (chrome-admin) · `checker` (chrome-checker) |
| Estimated run | ~95 min (3 code steps, 1 four-eyes approval, 2 code checks) |

| 1 | `chrome-checker` | Check the header shows `admin-2` | `admin-2` |
| 2 | `chrome-admin` | Check the header shows `admin` | `admin` |

### R-01 — DEMO-2537 · paging
Repos: ledger-service, `profiles-service@dev` · profile-service; ledger-service

### R-02 — DEMO-2538 · manifests
Notes: infra-manifests (PR #1298) is not cloned yet.
"""


# ── Field block ──────────────────────────────────────────────────────────────

def test_read_fields():
    f = plans.read_fields(NEW_PLAN)
    assert f["format"] == "1"
    assert f["tasks"] == "DEMO-3273, DEMO-3274"
    assert f["sprint"] == "Sprint 12"


def test_no_field_block():
    assert plans.read_fields(OLD_PLAN) is None


def test_field_block_wins_over_prose():
    assert plans.users(NEW_PLAN) == ["admin", "adminroot"]
    assert plans.estimate_min(NEW_PLAN) == 40
    assert plans.code_checks(NEW_PLAN) == ["R-01", "R-02"]
    assert plans.repos(NEW_PLAN) == ["wallet-service", "web-frontend@dev"]  # once each


def test_empty_values_mean_none():
    text = "<!-- qa-plan\nusers: finance\ncode_checks:\nrepos: none\n-->\n### R-01 x\nRepos: a-b\n"
    assert plans.code_checks(text) == []
    assert plans.repos(text) == []


def test_missing_field_falls_back_to_prose():
    text = "<!-- qa-plan\nusers: finance\n-->\n| Estimated run | ~20 min |\n### R-03 x\n"
    assert plans.estimate_min(text) == 20
    assert plans.code_checks(text) == ["R-03"]


def test_field_block_with_bom_and_crlf():
    text = "﻿<!-- qa-plan\r\nusers: checker\r\nestimate_min: 15\r\n-->\r\n# Title\r\n"
    assert plans.users(text) == ["checker"]
    assert plans.estimate_min(text) == 15


# ── TEMPORARY fallback: plans without a field block ──────────────────────────

def test_old_plan_users():
    assert plans.users(OLD_PLAN) == ["admin", "checker"]


def test_old_plan_adminroot_is_not_admin():
    assert plans.users("| 1 | `chrome-adminroot` | x |") == ["adminroot"]


def test_old_plan_code_checks():
    assert plans.code_checks(OLD_PLAN) == ["R-01", "R-02"]


def test_old_plan_estimate():
    assert plans.estimate_min(OLD_PLAN) == 95
    assert plans.estimate_min("| Estimated run | 45 min |") == 45
    assert plans.estimate_min("no estimate here") is None


def test_old_plan_repos():
    assert plans.repos(OLD_PLAN) == ["ledger-service", "profiles-service@dev", "profile-service",
                                     "infra-manifests"]


def test_old_plan_not_cloned_note():
    assert plans.repos("needs `ledger-service` (not cloned; expect REPO_NOT_FOUND)") == ["ledger-service"]


# ── Time limit ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("estimate, limit", [
    (None, 30),   # no estimate
    (10, 30),     # never below 30
    (40, 55),     # 40 * 1.3 = 52 -> 55
    (95, 125),    # 95 * 1.3 = 123.5 -> 125
    (200, 180),   # never above 180
])
def test_time_limit(estimate, limit):
    assert plans.time_limit_min(estimate) == limit


# ── Report header ────────────────────────────────────────────────────────────

REPORT = """RESULT: BLOCKED
REASON: SESSION_EXPIRED
USER: checker
STEP: 3

# DEMO-2537 · results

| Run | 2026-12-10 |
NOTE: this line is in the body, not the header
"""


def test_report_header():
    assert plans.parse_report_header(REPORT) == {
        "RESULT": "BLOCKED", "REASON": "SESSION_EXPIRED", "USER": "checker", "STEP": "3"}


def test_report_header_reads_only_the_first_lines():
    assert "NOTE" not in plans.parse_report_header(REPORT)


def test_report_without_header():
    assert plans.parse_report_header("# Just a title\n\nResult: pass\n") == {}


def test_report_header_from_file(tmp_path):
    p = tmp_path / "r.md"
    p.write_text("RESULT: PASS\n\n# x\n", encoding="utf-8")
    assert plans.read_report_header(p) == {"RESULT": "PASS"}
    assert plans.read_report_header(tmp_path / "missing.md") == {}


def test_report_body_drops_header():
    body = plans.report_body(REPORT)
    assert body[0] == "# DEMO-2537 · results"
    assert body[-1].startswith("NOTE:")


# ── PLAN_FILE in a planning log ──────────────────────────────────────────────

def _event(**kw):
    return json.dumps(kw)


def test_plan_file_from_result_event():
    lines = [
        "=== 1. Claude writes the plan for DEMO-1",
        _event(type="assistant", message={"content": [{"type": "text", "text": "PLAN_FILE: wrong.md"}]}),
        _event(type="result", result="Done.\nPLAN_FILE: sprints/Sprint 12/DEMO-1_2026-12-10_1200.md"),
        "=== 1. Claude writes the plan for DEMO-1: ok (exit 0, 60s)",
    ]
    assert plans.plan_file_from_log(lines) == "sprints/Sprint 12/DEMO-1_2026-12-10_1200.md"


def test_plan_file_backslashes_and_backticks():
    lines = [_event(type="result", result="PLAN_FILE: `sprints\\Sprint 14\\DEMO-2.md`")]
    assert plans.plan_file_from_log(lines) == "sprints/Sprint 14/DEMO-2.md"


def test_plan_file_ignores_other_json_events():
    lines = [_event(type="assistant", message={"content": [{"type": "text", "text": "PLAN_FILE: x.md"}]})]
    assert plans.plan_file_from_log(lines) is None


def test_plan_file_plain_text_line_and_last_one_wins():
    lines = ["PLAN_FILE: first.md", "not json {", "PLAN_FILE: second.md"]
    assert plans.plan_file_from_log(lines) == "second.md"


def test_plan_file_missing():
    assert plans.plan_file_from_log(["=== 1. step", _event(type="result", result="no file")]) is None

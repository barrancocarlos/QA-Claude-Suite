<!-- qa-plan
format: 1
tasks: <every key in Coverage, e.g. DEMO-1234, DEMO-1235>
sprint: <Jira sprint name, exactly as the folder>
users: <users the run needs, e.g. admin, checker>
estimate_min: <N>
code_checks: <R-case ids, e.g. R-01, R-02, or empty>
repos: <every repo on the R-cases' Repos: lines, no duplicates, or empty>
-->
# <KEY or "Bulk"> · <short title> · Test plan

<!-- Replace every <…>. Delete sections marked (if needed) when they don't apply.
     Write in English. Keep steps short: one action per row. -->

<!-- FORMATS THE CONTROL PAGE READS. This is the only place they are written down;
     runner/plans.py is the only code that reads them. Don't copy this comment into plans.

     1. Field block (the qa-plan comment above), on line 1 of every plan:
        - its first line is the comment opener followed by "qa-plan"; its last line holds only the comment closer
        - one "key: value" per line; lists are comma-separated; empty value = none
        - format: 1 (the version of this block)
        - tasks: Jira keys of every task in Coverage
        - sprint: the Jira sprint name, the same as the plan's folder
        - users: finance, admin, checker, adminroot: only the windows the run uses, including fallbacks
        - estimate_min: whole minutes, the same number as the "Estimated run" row
        - code_checks: R-case ids (R-01, R-02…), the same as the R-case headings
        - repos: name or name@branch, every repo on the R-cases' "Repos:" lines, once each
        The prose below stays: the block is for the app, the prose for the person and Claude.

     2. Report header: written as in CLAUDE.md ("Reporting results"). The app reads the first
        6 lines of the report, each "KEY: value" with an uppercase key (RESULT, REASON, USER, STEP).

     3. Planning answer: the skill's last line is "PLAN_FILE: <path of the plan>.md". -->


| Item | Value |
|---|---|
| Tasks | [DEMO-1234](https://your-company.atlassian.net/browse/DEMO-1234) <summary> · status <status> · <assignee> |
| Sprint | <Jira sprint name> |
| Environment | dev · Finance `<DEV_FINANCE_URL host>` · Backoffice `<DEV_BACKOFFICE_URL host>` |
| Apps | Finance / Backoffice / both |
| Users | `finance` (chrome-finance) · `admin` (chrome-admin) · `checker` (chrome-checker) · `adminroot` (chrome-adminroot) <!-- only the ones used --> |
| Planned | <YYYY-MM-DD HH:MM> by the test-plan skill |
| Estimated run | ~<N> min (<n> code steps, <n> four-eyes approvals, <n> code checks) |
| Report | `results/<sprint name>/<this file's name without .md>-results-<YYYY-MM-DD>.md` |
| Run ID | `QA-AUTO-<YYYYMMDD-HHMM>`, the date and time the run starts. Use it in every free-text field |

## What changes

<2–5 bullets in plain words: what the task(s) change, from the description and acceptance criteria.
Bulk: one short line per task.>

## Coverage

<!-- Every task in "Tasks" appears here, testable or not. -->

| Task | Cases | Code check | Testable |
|---|---|---|---|
| DEMO-1234 | A-01, A-02 | — | Yes |
| DEMO-1235 | A-02 | R-01 | Partly: UI shows page 1 only, R-01 checks paging |
| DEMO-1236 | — | R-01 | No in the UI: backend-only change. Checked in code by R-01 |

## Test conditions

| Item | Value |
|---|---|
| Prerequisites | <accounts, permissions, data that must exist first: e.g. `admin` and `checker` both have four-eyes approval permission> |
| Test data | <exact values: amounts, account endings, IBANs, names (with the Run ID). Records the test creates; existing records only if named, with why> |
| Not covered | <what this plan deliberately leaves out, and why> |

## Open questions (if needed)

<!-- Things the ticket doesn't say and you couldn't infer. Never guess menu paths or data:
     ask here, and write the step as "find … and record where it is". -->

1. <question>

## Cases

### A · <area name, e.g. Withdrawal approval>

#### A-01 · <what this case proves>

**Covers:** DEMO-1234 · **Users:** `finance`, `admin`, `checker` · **Type:** happy path / negative / permission / regression

| # | Window | Do | Expected |
|---|---|---|---|
| 1 | `chrome-admin` | Check the header shows `admin` | `admin` |
| 2 | `chrome-admin` | <one action> | <what must be true> |
| 3 | `chrome-checker` | <action that opens a form asking for a code>. Fill <other fields, reason `<Run ID> …`>. Run `python runner/otp_fill.py checker`, then submit | <result> |

**Result rules:** PASS when <…>. FAIL when <…>. BLOCKED when <…>.

#### A-02 · <…>

<same structure>

### R · Code checks (if needed)

<!-- Each R-case follows .claude/skills/test-plan/code-check.md. No window, no users, no login. -->

### R-01 — DEMO-2537 · accounts paged beyond 20 per customer
Type: code check (.claude/skills/test-plan/code-check.md) · Window: none
Repos: ledger-service, profiles-service
Repo hints: statements, account list, page size
Criteria: 1) … 2) …
Record: repo · branch · commit (hash, date) · path:line per criterion · test path:line · "read, not run"

## Clean-up

- <how to undo or cancel what the cases created, per case. Anything that can't be undone (money moved, emails sent) is listed here as such.>
- If a run stops early, list the IDs of anything left pending in the report, under "Left pending".

## Report

- Write it as in `CLAUDE.md` ("Reporting results"), with one Verdict row per task in Coverage. Code checks as in `.claude/skills/test-plan/code-check.md`.
- Report: `results/<sprint name>/<this file's name without .md>-results-<YYYY-MM-DD>.md`.
- Screenshots: `results/<sprint name>/<this file's name without .md>-screenshots/`.
- <Anything specific to this plan's report, e.g. a criterion that stays uncovered until someone answers an open question. Delete this line if there is nothing.>

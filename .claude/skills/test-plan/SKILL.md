---
name: test-plan
description: Write a manual test plan in the sprint's folder under sprints/ from Jira tasks (one task, an epic, or a bulk group), following the QA suite's rules and template. Also lists Jira tasks and Jira options for the control page. Use when asked to plan tests for a DEMO task, epic or sprint.
---

# Test plan from Jira

Arguments: $ARGUMENTS

Pick the mode from the arguments:

| Arguments | Mode |
|---|---|
| `DEMO-1234` | **plan**: one task, or an epic (then all its child tasks, in one plan) |
| `bulk keys=DEMO-1,DEMO-2,… [sprint='…']` | **bulk**: one plan covering all the listed tasks |
| `find [sprint='…'] [status='A,B'] [assignee='X,Y'] out=<file>` | **find**: list matching tasks as JSON, write nothing else |
| `options out=<file>` | **options**: list sprints, statuses and assignees as JSON |

Values may be in single or double quotes. Any mode may also get `now=YYYY-MM-DD_HHMM`: use it as the current local time (file names, "Planned", "updated"), instead of working out the time yourself.

Jira: project `DEMO` on your-company.atlassian.net (set yours here), through the Atlassian connector's read tools. Read only: never create, edit, comment on or transition Jira issues.

## Modes find and options (used by the control page)

- **find:** build JQL from the filters: `project = DEMO`, plus `sprint = "<sprint>"` if given, `status in (…)` if given, `assignee in (…)` if given (resolve names to account IDs with the connector's people lookup, `getPeopleInfo` by name). Leave out epics' parent issues only if their children also match. Write to `out` a JSON array, one object per task: `{"key","summary","status","assignee","type","sprint"}`. At most 200 tasks.
- **options:** from the DEMO project, collect only the sprints that are not finished, in this order: active (in progress), then future (not started yet, e.g. `Sprint 12`). Leave out closed sprints. Also the status names in use, and the assignees of tasks updated in the last 180 days. Write to `out`: `{"sprints":[…],"statuses":[…],"assignees":[…],"updated":"<ISO time>"}`.
- **Keep Jira results small.** In every search, ask only for the fields you need: `summary, status, assignee, issuetype, customfield_10020` (the sprint field). Page with a moderate page size (50). Never request all fields.
- **Never parse results with scripts.** Don't run Python, PowerShell or other inline code to read Jira results: headless runs can't approve it. If a result was saved to a file because it was too large, read that file with the Read tool, in parts if needed.
- In both, write only the `out` file. Last line of your answer: `OUT_FILE: <path>`.

## Modes plan and bulk

### 1. Read the tasks

Same rules as above: request only the fields you need, and never parse results with scripts.

For each task: summary, description, acceptance criteria, status, assignee, sprint, comments, sub-tasks, linked issues, and Confluence pages linked from it if they describe the feature. For an epic, read the epic and every child task.

### 2. Decide, per task

- **Testable in the UI?** Yes, or no with a one-line reason (backend only, config, docs, no visible effect, blocked by another task). Non-testable tasks still go in the Coverage table.
- **App:** Finance (customer app), Backoffice (operators), or both.
- **Users**, from the windows in `CLAUDE.md` ("Credentials and login"):
  - `finance`: the customer. Business accounts are reached by switching inside this window, never by logging in.
  - `admin`: Backoffice operator who requests or acts.
  - `checker`: second Backoffice operator, the four-eyes approver. Never the same person as the requester.
  - `adminroot`: Backoffice root, for roles, admins and settings that need root.
- **Where a one-time code is asked.** Every such step must say: fill the other fields, run `python runner/otp_fill.py <user of that window>`, then submit. Known places:
  - Finance "Verify operation" dialog (withdrawals, transfers, and other money movements)
  - Backoffice four-eyes approval form (reason + code)
  - any other form you know or suspect shows a code field: write the step the same way
- **Four-eyes.** If an action goes to Pending Approvals, the plan covers: request (one user) → approve (`checker`) → effect applied. Add a negative case (requester can't approve own request) when the task touches approvals or permissions.

### 3. Group into cases

- **Check the environment first.** When the plan depends on environment state (data that must exist, a script that must have run, permissions someone must hold), start with a read-only check case (`A-01`). Its result rules say which later cases become NOT TESTABLE if the check fails.

- Group by area (A, B, C…), one letter per area, cases numbered `A-01`, `A-02`…
- **Bulk and epics: merge.** When several tasks change the same function, write shared cases and show it in the Coverage table. Twenty similar tasks should become a few cases, not twenty copies.
- Each case: what it proves, tasks it covers, users, type (happy path / negative / permission / regression), steps, result rules.
- Each step: one action, in one named window, with an expected result. The first step in each window checks its header user.
- Never include logging in or out: sessions are prepared by `runner/login.py`. Never put passwords, secrets or codes in a plan.
- If a change may only show up after a new session (new role, new permission), the step says: reload; if it's still not there, stop with `REASON: NEEDS_NEW_SESSION` (see `CLAUDE.md`). Never ask a person to log out or in during the run.
- Header checks: in Backoffice the header shows the part of the login email before the `@`. Write it as "Check the header shows `admin`" for `admin`, `admin-2` for `checker`, and "the `adminroot` user name" for `adminroot`.
- Test data: exact values. Anything the test creates carries the Run ID (`QA-AUTO-…`).
- **Act on your own data.** A case that changes something (close, cancel, block, delete, approve) acts on a record the test created in an earlier step.
  - It touches an existing record only when the task needs it. The plan then names the exact record and says why, and lists it under "Test conditions › Prerequisites" as agreed with someone.
  - When an action can't be undone (closing an account, an executed approval), Clean-up says so, and the report lists it under "Environment state after testing".
- Money: use the smallest amount that exercises the rule (3 EUR unless the task needs more), and say it can't be undone.
- Don't guess menu paths, labels or data you can't find in Jira. Write the step as "find … and record where it is", and add the question under "Open questions".

### Code checks (R-xx)

Some tasks can't be tested in the browser (backend logic, pagination, scripts, Keycloak mirrors, permission rules), or only partly. For these, add **code checks**: Claude reads the latest code in `repos/` and checks it against the acceptance criteria. The steps are in `.claude/skills/test-plan/code-check.md`: point to it, don't repeat them.

- **When to add one:**
  - Required when the browser can't test the task.
  - As a backup when the browser can test only part of it, or a UI case may be blocked by missing test data (e.g. pagination over 20 items, with no test owner that has more than 20).
  - When the task has the label `code-check`.
  - Only for tasks of Finance, Backoffice or their backend. Not for every task.
- Numbered after the UI cases: `R-01`, `R-02`… One R-case can cover several tasks that touch the same code.
- Each R-case gives repo hints (service, endpoint, entity, class or field names from the task) and the criteria, numbered. Use the R-case block in `template.md`.
- Each R-case has a `Repos:` line: the exact GitHub repo names it needs, comma-separated (`name` or `name@branch`). Use the names in `repos/repos.txt` when the repo is there. If it isn't, write its exact name from Jira, the PR links or the code: the Run page adds missing names to `repos.txt` and downloads them. Never write that a repo is "not cloned, expect REPO_NOT_FOUND".
- R-cases name no window and need no users or login.
- Coverage: the `Code check` column gets the R-case id, or `—`. A task that is not testable in the UI maps to its R-case.
- Time: about 5–10 minutes per R-case, included in the header estimate.

### 4. Write the file

- Follow `template.md` (in this skill's folder) section by section.
- **Field block first.** Line 1 of every plan is the `<!-- qa-plan … -->` block from `template.md`, filled in: the control page reads it (users to check, time limit, code checks, repos). Its values must match the prose: `users` = the windows the steps use, `estimate_min` = the "Estimated run" minutes, `code_checks` = the R-case headings, `repos` = every repo on the R-cases' `Repos:` lines.
- **Folder:** `sprints/<Jira sprint name>/`. Use the name exactly as Jira shows it, replacing only characters Windows doesn't allow in names (`\ / : * ? " < > |`) with `-`. Create the folder if it doesn't exist. A task without a sprint goes to `sprints/No sprint/`. In bulk, use the sprint given in the arguments, else the sprint most tasks share.
- **File name:** plan mode `<KEY>_<YYYY-MM-DD>_<HHMM>.md`. Bulk mode `bulk_<YYYY-MM-DD>_<HHMM>.md`. Use the current local time. Never overwrite: every run is a new file.
- Write only inside `sprints/`. Don't change any other file.
- Last line of your answer: `PLAN_FILE: <path of the plan>`.

### 5. Estimate the run time

Add an estimate to the plan header, so the person can set the run's time limit: about 1 minute per simple step, plus 2 minutes per four-eyes approval or code step, plus 5–10 minutes per R-case, plus any waits the steps mention. Round up to 5 minutes.

### 6. Check before finishing

- The plan starts with the `qa-plan` field block, and its values match the prose (tasks, users, estimate, R-cases, repos).
- Every task appears in Coverage.
- Every step names a window, and every code step uses `otp_fill.py` with that window's user. R-cases name no window.
- Every task the browser can't test has an R-case, or a reason why not.
- Every task marked "Partly" testable in Coverage has an R-case for the part the browser can't see, or a reason why not.
- The header estimate includes the R-cases (5–10 min each).
- No step logs in or out, and no credentials appear anywhere.
- Every case has result rules, and Clean-up covers what the cases create.
- No case changes a record that existed before the run, unless the plan names it and says why.

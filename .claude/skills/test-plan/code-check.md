# Code check (R-cases)

The procedure every R-case in a plan follows (`R-01`, `R-02`…). Claude reads the latest code in `repos/` and checks that it does what the task's acceptance criteria say. No browser, no window, no users, no login.

Read-only: tests are read, never run.

When R-cases run, and the rules for `repos/` (read-only, allowed git commands, no secrets or code in reports): `CLAUDE.md`, "Code in repos/".

## Inputs

- The R-case block in the plan: tasks, `Repos:` (the repos to look in first), repo hints, criteria.
- The repo-state file, when the run gives one (`results/_repos/<time>.json`). Per repo: `branch`, `before`, `after` (with dates), `changed`, `diff_available`, `updated`.

## Steps

1. **Find the repo.** Start with the repos on the `Repos:` line. Then use Grep and Glob over `repos/` with the plan's repo hints and words from the task: service name, endpoint, entity, class, field names. If there is a repo-state file, look at repos marked `changed` first. Record the repo and a one-line reason ("controller for `/accounts` is here").
   - No repo contains the code → NOT VERIFIED, `REPO_NOT_FOUND`, naming the repo you expected. Some services may not be downloaded yet: that is not a failure.
2. **Record the version.**
   - `git -C repos/<name> branch --show-current`
   - `git -C repos/<name> log -1 --format="%h %cs %s"`
   - If the repo-state file shows the update failed for this repo (`updated` is false, or there is no `after`), add `STALE_CODE`. Unchanged commits alone are fine: nothing new was pushed.
3. **Look for the key (bonus).** Finding nothing is normal: clones are shallow.
   - `git -C repos/<name> log --oneline --grep <KEY>`, and a Grep for the key in the repo.
   - If the repo-state file has different `before` and `after`: `git -C repos/<name> diff --stat <before> <after>`, then `git -C repos/<name> diff <before> <after> -- <path>` for the relevant files.
   - If the diff fails (old commit missing, `diff_available` false), carry on with the current code.
4. **Check each criterion.** Read the code. For each acceptance criterion: met / not met / not found, with `path:line`.
5. **Find the test.** Search test folders and `*Test*`, `*Spec*`, `*.spec.*`, `*.test.*`, `test_*`. Check that the test covers the criteria (e.g. more than one page, not only the first). Note the build tool from `pom.xml`, `build.gradle(.kts)`, `package.json` or `pyproject.toml`. Never run tests.
6. **Result.**

| Result | When |
|---|---|
| PASS | Every criterion met. Add `NO_TEST` if no test covers it. |
| FAIL | A criterion is not met or is contradicted, or a test asserts the opposite |
| NOT VERIFIED | `REPO_NOT_FOUND`, `CODE_NOT_FOUND`, or `CRITERIA_UNCLEAR` (too vague to check in code) |

Notes that can go with any result: `NO_TEST`, `STALE_CODE`, `KEY_IN_GIT <hash>`.

## Rules

- The `repos/` rules in `CLAUDE.md` ("Code in repos/") apply to every step above.
- Name code in the report with at most a few words (the function or condition), never paste it.
- About 10 minutes per R-case. If time runs out → NOT VERIFIED, with the reason.

## Report

One table for all R-cases, after the cases' summary:

| Case | Task | Result | Repo @ branch @ commit (date) | Evidence (path:line per criterion) | Test (path:line or NO_TEST) | Notes |
|---|---|---|---|---|---|---|
| R-01 | DEMO-2537 | PASS | ledger-service @ release/demo @ a1b2c3d (2026-12-08) | 1) `src/…/DemoListQuery.java:88` 2) `…:102` | `src/test/…/DemoListQueryTest.java:40` | read, not run |

Under the table, per R-case: the repo picked and why, in one line.

**Roll-up into the report header** (same header format as always):

- Any R-case FAIL → `RESULT: FAIL`, with `STEP` set to the R-case id (e.g. `STEP: R-02`).
- NOT VERIFIED never fails a run.
- A plan with only R-cases, all NOT VERIFIED → `RESULT: NOT TESTABLE`.
- `USER: none` for R-cases.
- **Task verdict** (`CLAUDE.md`, "Reporting results"): an R-case PASS counts as evidence for its criteria, so it can cover a criterion the browser couldn't test. An R-case FAIL makes the task `NOT DONE`; NOT VERIFIED leaves that criterion uncovered.

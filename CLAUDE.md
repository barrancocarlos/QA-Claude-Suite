# CLAUDE.md — QA Suite

## Purpose

Manual-style QA for the Acme Bank DEV environment: Claude runs markdown test plans in real, already logged-in Chrome windows (one per test user), checks the results and writes a report.

## Safety rules

- DEV only, real money: many tests move real funds on shared DEV accounts and can't be undone. Run each money-moving test once, never in a loop.
- Change only records the test created in this run, or the exact existing record the plan names. If a step would close, cancel, block, delete or approve any other existing record, don't do it: mark that case `BLOCKED` with `REASON: NEEDS_AGREED_DATA`, and go on with the next case.

## Credentials and login

Sessions are prepared by a person before you start, with `python runner/login.py`. You work only inside windows that are already logged in.

**Never:**
- log in, type a password, or fill a sign-in form
- generate or type a one-time (TOTP) code yourself
- read `.env`, `.chrome-profiles/` or anything inside them
- run `runner/login.py` or `runner/browsers.py`. If a session is missing, stop and report it (see below)

**Windows.** Each test user has its own Chrome window. Use only the window of the user the step names.

| User | MCP server | Port | App | Header shows |
|---|---|---|---|---|
| `finance` | `chrome-finance` | 9221 | Finance (customer, personal account) | the user's email, in the profile button top-right |
| `admin` | `chrome-admin` | 9222 | Backoffice | `admin`, top-right |
| `checker` | `chrome-checker` | 9223 | Backoffice | `admin-2`, top-right |
| `adminroot` | `chrome-adminroot` | 9224 | Backoffice | the root admin's user name, top-right |

- In Backoffice, the header shows the part of the user's login email before the `@` (`admin@…` shows `admin`).
- Business accounts never log in. To act as one, switch to it inside the `finance` window with the account switcher.
- **Before every step**, check that the window shows the expected user in its header. If it shows someone else, stop: `REASON: WRONG_USER`.

**One-time codes inside the app** (four-eyes approval, Finance "Verify operation"):
1. Fill every other field of the form first (for example, the approval reason), and take the page snapshot you need to find the submit button.
2. Run `python runner/otp_fill.py <user>` with the user of that window, for example `python runner/otp_fill.py checker`. It types a fresh code into the visible code field. You never see the code.
3. Then click the button that submits the form (Approve, Verify…) right away. Don't take a screenshot or read the page while the code is in the field.
4. If the code is rejected, run `otp_fill.py` once more and submit again. It waits for a new code by itself. If it fails twice, or the command prints `FAILED`, stop: `REASON: OTP_FAILED`.

**New session needed = stop.** If a change (a new role, a permission) only shows up after logging out and in again, don't log out and don't wait for someone to do it. Stop and report:

```
RESULT: BLOCKED
REASON: NEEDS_NEW_SESSION
USER: admin
STEP: 1
```

**Sign-in page = stop.** If a window shows a sign-in page (a URL containing `/realms/`, or a username/password form):
- don't try to log in, and don't continue with other steps. Code checks (R-cases) are the exception: see "Code in repos/"
- start the test's `report.md` with this header, then describe what you saw:

```
RESULT: BLOCKED
REASON: SESSION_EXPIRED
USER: checker
STEP: 3
```

## Writing test plans

Plans are written only by the rules of the `test-plan` skill (`.claude/skills/test-plan/SKILL.md` and `template.md`), also when asked for a plan in a normal chat.

## Code in repos/

`repos/` holds read-only copies of the app repos. Code checks (R-cases) read them and follow `.claude/skills/test-plan/code-check.md`.

- Never edit, create, delete, commit, checkout, pull, fetch, stash or reset anything in `repos/`.
- Read code with Read, Grep and Glob.
- Git only in this exact form: `git -C repos/<name> <log|show|diff|status|rev-parse|branch --show-current> …`
  - forward slashes
  - one command per call
  - no `cd`, `&&`, `;` or pipes
  - no `-c`, `--output`, `--ext-diff`, `--exec-path`
- Never run `repos/clone_repos.py`: the runner does that.
- Never read `repos/.env` or any key or certificate file.
- Never copy config values, tokens, passwords, internal URLs with credentials, or code into reports. Evidence is `path:line` + repo, branch and commit.

**Order in a plan with R-cases:**
1. Run every R-case **first**, before any browser case. They need no window and no login.
2. Then write `report.md` with the R-case results under this header, before starting the browser cases:
   ```
   RESULT: BLOCKED
   REASON: RUN_INCOMPLETE
   USER: none
   STEP: <id of the next case>
   ```
3. Update the report after each browser case (`STEP:` = the next case). Replace the header with the final one when the run ends.

A BLOCKED stop (SESSION_EXPIRED, WRONG_USER, OTP_FAILED, NEEDS_NEW_SESSION) ends the browser cases only. The R-case results stay in the report, and the header follows the worst-result rule (see "Reporting results").

## Reporting results

Every `report.md` starts with this header, one line each, so the runner can read it:

```
RESULT: PASS | FAIL | BLOCKED | NOT TESTABLE
REASON: SESSION_EXPIRED | WRONG_USER | OTP_FAILED | NEEDS_NEW_SESSION | <short reason>    (only when BLOCKED)
USER: <user whose window failed>                                       (only when BLOCKED)
STEP: <step number where the test stopped>                             (only when BLOCKED)
```

- Write the header exactly like this: no bold, no extra spaces, nothing before it.
- With several cases, RESULT is the worst case result: FAIL > BLOCKED > NOT TESTABLE > PASS.
- The control page reads this header and the plan's `qa-plan` field block. Both formats are written down in `.claude/skills/test-plan/template.md` ("FORMATS THE CONTROL PAGE READS").
- Anything the test creates in the app (names, reasons, comments) starts with `QA-AUTO-`, so leftovers can be found and cleaned up later.

**Verdict: is each task done?** After the header and the run's info table, and before the case summary, add a `## Verdict` table with one row per Jira task in the plan's Coverage table:

```
| Task | Verdict | Why | Next step |
|---|---|---|---|
| DEMO-1234 | DONE | B-01, R-01 PASS. C-01 not testable in the UI, covered by R-01 | Close the task |
```

| Verdict | When | Next step |
|---|---|---|
| `DONE` | No case for the task failed, and every acceptance criterion is shown by at least one PASS, in the UI or in a code check. A NOT TESTABLE case is fine when another PASS covers its criterion | Close the task |
| `NOT DONE` | Any case for the task failed | Back to the developer: name the case and what failed |
| `NOT VERIFIED` | Nothing failed, but at least one criterion has no PASS anywhere (blocked, not testable with no code check, or a code check NOT VERIFIED) | Name each uncovered criterion and what's needed: a rerun, test data, or an answer from someone (name them if the task does) |

- "Why" cites case ids. For DONE, it says which PASS covers each case that was not testable.
- Under the table, add: "RESULT is the run result (worst case); the verdict says whether each task is done."
- The verdict never changes the `RESULT` header.

**Report contents, in this order:**
1. The header, then a short info table for the run (plan, date and time, Run ID, environment).
2. The `## Verdict` table above.
3. A summary table: Case · Result · Notes, one row per case.
4. Code checks, if any: their table and roll-up, as in `.claude/skills/test-plan/code-check.md` ("Report").
5. Per failed or blocked case: steps, expected, actual, likely layer (front / backend / data), evidence.
6. "Environment state after testing": what was created, cancelled or left pending, and anything that can't be undone. If the run stopped early, list the IDs left pending.

Report and screenshots go where the plan, or the control page's prompt, says. Screenshots are named `<case>_<nn>_<what>.png`. Never take one while a one-time code is in a field.

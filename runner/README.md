# runner

Python scripts that open one Chrome window per test user and log each one in, so Claude works in already-logged-in browsers and never handles credentials. Python 3.9+, Windows. `browsers.py` uses only the standard library; `login.py` also needs Playwright for Python.

## Users

| User | Port | Opens | `.env` prefix |
|---|---|---|---|
| `finance` | 9221 | `DEV_FINANCE_URL` | `FINANCE_*` |
| `admin` | 9222 | `DEV_BACKOFFICE_URL` | `ADMIN_*` |
| `checker` | 9223 | `DEV_BACKOFFICE_URL` | `CHECKER_*` |
| `adminroot` | 9224 | `DEV_BACKOFFICE_URL` | `ADMIN_ROOT_*` |

Each user has its own Chrome profile in `qa-suite/.chrome-profiles/<user>`, with its own cookies, extensions and sign-ins.

## First-time setup

1. Copy `.env.example` to `.env` in the `qa-suite` folder and fill it in.
2. Add `.chrome-profiles/` to `.gitignore`.
3. Run `python runner/browsers.py all`. Four Chrome windows open.
4. In each window, install Claude in Chrome, sign in to Claude, and pick a theme color.
5. Run `python runner/browsers.py --close all`.

The setup is saved in each profile folder. You only do this once.

## Commands

Run from the `qa-suite` folder:

```
python runner/browsers.py admin checker     open these users
python runner/browsers.py all               open all users
python runner/browsers.py --status          show which are running
python runner/browsers.py --close all       close them (or name users)
python runner/browsers.py --list            users, ports and folders
python runner/browsers.py admin --blank     open without the app page
```

If a window is already open, it is skipped, never opened twice.

## Login

Needs Playwright for Python, once: `pip install playwright` (no `playwright install`, it uses your Chrome).

```
python runner/login.py admin checker     log these users in
python runner/login.py all               log everyone in
python runner/login.py --check           OK / EXPIRED / NOT RUNNING per user
python runner/login.py --check --fix     log in only the users that need it
```

- Opens the user's window if needed, then logs in inside it (`connect_over_cdp`), so the window stays logged in.
- Reads `<PREFIX>_USER`, `_PASSWORD` and `_TOTP_SECRET` from `.env`. Never prints passwords, secrets or codes.
- Checks the window shows the right user: the email in Finance, and `<PREFIX>_DISPLAY_NAME` (the name top-right, e.g. `admin`) in Backoffice. Without `_DISPLAY_NAME` it logs in but says `user not checked`.
- `--check` uses a temporary tab, so open tabs are not touched.
- Finance logs in as the personal account. Switching to a business account happens inside the window, not here.
- Selectors and "logged in" checks are at the top of `login.py`, in `KC` and `APP_CHECKS`.

## One-time codes inside the app

Some forms ask for a code after login (four-eyes approval, Finance "Verify operation"). Claude never types codes, so it runs:

```
python runner/otp_fill.py checker
```

This types a fresh code into the visible code field of that user's window. It doesn't submit and never prints the code. Codes already used (by `login.py` or `otp_fill.py`) are recorded as a hash in `.chrome-profiles/.totp-used.json`, so the same code is never sent twice.

Logins end when Keycloak's session expires, and may end when the window is closed. Run `--check --fix` before a test run.

## Control page

A local web page for everything above, plus running tests and viewing results. Needs Streamlit, once: `pip install streamlit`.

```
streamlit run runner/app.py        (from the qa-suite folder)
```

It opens at `http://localhost:8501`, reachable only from this computer (`.streamlit/config.toml`).

Five pages, along the top:

- **Overview:** windows open, sessions, last run and latest results at a glance. One card per test user with Open / Log in / Close, plus Check sessions, Open all and Check and fix all.
- **Plan:** Claude reads Jira and writes a test plan with the `test-plan` skill (`.claude/skills/test-plan/`). **Single task**: a task or epic key. **Bulk**: sprint, statuses and assignees, then **Find tasks** shows the matches with checkboxes, then **Write one plan** for the ticked ones (a warning above 25). Plans go to `sprints/<Jira sprint name>/` as a new dated file each time. **Refresh from Jira** fills the dropdowns (kept in `sprints/_planner/`).
- **Run:** pick a sprint folder from `sprints/` (newest first), then a test and its users. It checks and fixes their sessions, then runs `claude -p`. If the plan has code checks (`code_checks` in its field block), **Update repos first** (on by default) adds three steps before Claude: record repo state, run `clone_repos.py --file repos.txt` in `repos/`, compare repo state. See "Code checks" below. The report goes to the `results/` folder with the same name as the sprint folder (e.g. `results/Sprint 12/DEMO-2537_2026-12-07_1948-results-2026-12-08.md`). The live log is on the right, with a Stop button.
- **Results:** pick a folder in `results/`: counts per result, a table of reports (click a row to open it), and the screenshots it links to.
- **Logs:** every run started from the page, with its full log.

A running test also shows as a strip at the top of every page, with Stop. The look (colors, Inter font, rounded cards) is set in `.streamlit/config.toml`, under `[theme]`.

Good to know:
- The page only runs the same commands as the command line. Everything still works without it.
- Runs continue in the background if you refresh or close the page. One run at a time.
- Logs of every run are kept in `results/_ui-logs/`.
- Claude runs headless: it can't ask you anything, and only what `.claude/settings.json` allows works. A "Permission … denied" line in the log means something is missing there.
- Stop ends Claude at once, but lets a login in progress finish first.

## Code checks

Plans can have code checks (`R-01`, `R-02`…): Claude reads the code in `repos/` instead of using a browser. The procedure and results are in [code-check.md](../.claude/skills/test-plan/code-check.md); the rules for `repos/` in [CLAUDE.md](../CLAUDE.md#code-in-repos).

The page reads which code checks and repos a plan needs from its `qa-plan` field block (format in [template.md](../.claude/skills/test-plan/template.md)), or from the `### R-01` headings and `Repos:` lines of plans written before the block existed.

**Missing repos.** If a repo the plan needs isn't in `repos/repos.txt` (or a folder in `repos/`), the Run page shows it with **Add missing repos to repos.txt and download them**, ticked by default. On Run, the app (not Claude) appends the names to `repos.txt`, and the update below downloads them. A name that doesn't exist on GitHub fails in the update log, and that code check ends NOT VERIFIED.

When **Update repos first** is on, the Run page runs:

| # | Step | If it fails |
|---|---|---|
| 1 | Check and fix sessions (only if users were picked) | stops the run |
| 2 | `python runner/repo_state.py save results/_repos/<time>.json` | carries on |
| 3 | `python clone_repos.py --file repos.txt`, in `repos/`, 15 min limit | carries on |
| 4 | `python runner/repo_state.py compare results/_repos/<time>.json` | carries on |
| 5 | Claude runs the test, with the state file's path in its prompt | |

- The update can't ask for credentials. Put `GIT_USER` and `GIT_TOKEN` in `repos/.env`, or use an SSH `GIT_BASE`. The page warns if neither is there (it looks at key names only).
- If the update fails for some repos, the run goes on, but the job shows as Failed. The report marks those code checks (see code-check.md).
- The Overview's Setup panel shows **Repos** as Ready when `clone_repos.py` and `repos.txt` exist, with the time of the last state file.

`repo_state.py` writes one JSON per run in `results/_repos/` (hidden from the Results page):

```
{"wallet-service": {"branch": "release/demo", "before": "a1b2c3d", "before_date": "…",
                  "after": "e4f5a6b", "after_date": "…", "changed": true,
                  "diff_available": true, "updated": true, "saved": …}}
```

- `changed`: the commit moved. `diff_available`: the old commit is still in the shallow clone, so `git diff <before> <after>` works. `updated`: git fetched or cloned the repo after `save`.
- No remote URLs and nothing from `.env`. It always exits 0 unless `repos/` is missing.

Steps of any job can run in another folder: `jobs.step(..., cwd="repos")` (relative to the `qa-suite` folder). The log shows it as `$ (in repos) python clone_repos.py …`.

## Files

| File | What it does |
|---|---|
| `browsers.py` | Command line: open, check and close windows |
| `login.py` | Command line: log users in and check sessions |
| `chrome.py` | Starts, checks and closes Chrome. The only file that starts Chrome |
| `app.py` | The control page (Streamlit): only the navigation between its pages |
| `views/` | One file per page: `overview.py`, `plan.py`, `run.py`, `results.py`, `logs.py` |
| `ui.py` | Helpers the pages share: commands, sessions, Claude log formatting, the run strip and live log |
| `jobs.py` | Runs the page's commands in the background, with logs. Deletes logs older than 30 days when the page starts |
| `plans.py` | The only code that reads plans and reports (field block, report header, `PLAN_FILE:`) |
| `folders.py` | Sprint and results folders, and repos a plan needs that aren't downloaded |
| `otp_fill.py` | Command line: types a one-time code into a form, for Claude |
| `repo_state.py` | Command line: records each repo's commit before and after an update |
| `totp.py` | One-time codes, never reusing one or using one about to expire |
| `users.py` | Users, ports, folders and app URLs |
| `env.py` | Reads `qa-suite/.env` |
| `test_*.py` | Tests. Run `pytest runner` from the `qa-suite` folder, with the venv active, after every change here. No network, Chrome or Jira needed |

## How it connects to Chrome

Each Chrome is started with `--remote-debugging-port` and its own `--user-data-dir`. This opens a control channel on `127.0.0.1:<port>`, the Chrome DevTools Protocol. The runner, the chrome-devtools MCP (Claude Code) and Playwright (`connect_over_cdp`) all use that port to control the window.

## Optional overrides (`.env`)

Defaults work without them. Use these only if a machine needs something different.

```
QA_CHROME_ROOT=C:\qa-chrome        parent folder for all profiles
CHROME_PATH=C:\...\chrome.exe      Chrome location
CHECKER_CDP_PORT=9230              port for one user
CHECKER_PROFILE_DIR=D:\checker     folder for one user
```

Write `.env` comments on their own line. `KEY=value # note` keeps `# note` as part of the value.

## Rules

- **Always open these windows with the script.** A window opened any other way has no debugging port.
- **Don't delete `.chrome-profiles`.** It holds your setup.
- **Never commit `.chrome-profiles`.** It holds login cookies. Keep it out of OneDrive or Dropbox too.
- **Dev test accounts only.** Any program on this computer can control these windows.

## Troubleshooting

| Message | Fix |
|---|---|
| `FAILED ... port did not open` | That profile is open in a window started without the script. Close it and run again. |
| `Chrome not found` | Set `CHROME_PATH` in `.env`. |
| `both use port ...` | Two users have the same port. Fix the `*_CDP_PORT` overrides in `.env`. |
| `No .env file` | Create `qa-suite/.env` from `.env.example`. |
| `login rejected` / `one-time code rejected` | Check that user's password or `_TOTP_SECRET` in `.env`. |
| `WRONG USER` | The window is logged in as someone else. Log out in that window and run `login.py` again. |
| `did not reach the logged-in page` | The page or its texts changed. Update `KC` / `APP_CHECKS` in `login.py`. |

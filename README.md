# QA Suite · Claude Code tests web apps in real, logged-in Chrome windows

![Made with Python](Pics/python.jpg)

AI-driven QA suite for the customer app and Backoffice of **Acme Bank**, a fictional bank, where [Claude Code](https://claude.com/claude-code) reads tasks from Jira, writes a test plan for each, and tests them in real Chrome windows that are already logged in, one per test user. When a change can't be seen in the browser, it checks it in the code instead, reading local copies of the app's repositories. Built with Python, Playwright, Streamlit and Claude Code.

> **Educational reference.** Acme Bank, its apps, users, accounts, Jira tasks (`DEMO-…`), repositories and every plan, report and screenshot in this repo are fictional, and there is no real app behind `app.dev.example.test`. It was extracted from a real QA project and stripped of all company data. It's published to show **how to structure an AI-assisted QA workflow for a financial app**: test users in separate browser windows, logins and one-time codes handled by scripts so Claude never sees a credential, four-eyes approvals across two users, plans written from Jira tasks, code checks against the repositories, and reports a program can read. The included **demo mode** runs the whole flow on your computer against two small fake apps. To test anything real, adapt it to an app of your own, in a **test environment only, never production**.

The rules in `CLAUDE.md` and the planning skill still describe how the original suite worked against its real test environment (for example "many tests move real funds on shared DEV accounts"). Read them as part of the example.

![Home page screenshot](Pics/home.png)

## What it does

- **Claude never types credentials.** A Python runner (`runner/login.py`, Playwright over the Chrome DevTools Protocol) logs each test user in inside their own window, including the TOTP step. Claude only works in sessions that are already open.
- **One-time codes inside the app** (approvals, payment confirmations) are typed by `runner/otp_fill.py`. Claude runs it and never sees the code. A code is never reused or sent while about to expire.
- **Test plans from Jira.** The `/test-plan` skill reads a task, an epic or a filtered set of tasks and writes a plan from a template: which window does each step, where codes are needed, shared cases for similar tasks, a coverage table, and an environment check first.
- **Code checks.** For changes the UI can't show, a plan can add `R-` cases: Claude reads the fix and its tests in local, read-only clones of your repos.
- **Reports Python can read.** Every report starts with a fixed `RESULT / REASON / USER / STEP` header, then a **verdict per task** (DONE / NOT DONE / NOT VERIFIED).
- **Control page.** Open and log in the windows, write plans from Jira, run them headless with a live log, and browse results.
- **Guard rails.** `.claude/settings.json` lets Claude use only the browser windows, `otp_fill.py`, read-only Jira tools and read-only git. It can't read `.env`, run the login scripts, or write to Jira.

![Run page screenshot](Pics/run.png)

## How it works

```mermaid
flowchart LR
    subgraph You
      CP[Control page<br/>streamlit run runner/app.py]
    end
    subgraph Runner["runner/ (Python)"]
      L[login.py<br/>sign-in + TOTP]
      O[otp_fill.py<br/>in-app codes]
      J[jobs.py<br/>background runs]
    end
    subgraph Chrome["Chrome, one profile per user"]
      W1[finance :9221]
      W2[admin :9222]
      W3[checker :9223]
      W4[adminroot :9224]
    end
    C[Claude Code<br/>claude -p]
    CP --> J --> L
    J --> C
    L -- CDP --> Chrome
    C -- chrome-devtools MCP --> Chrome
    C -- runs --> O -- CDP --> Chrome
    C --> P[(sprints/ plans)]
    C --> R[(results/ reports)]
    C -. read-only .-> G[(repos/ code)]
    C -. read-only .-> JI[(Jira)]
```

## Try it: demo mode

No real apps, accounts or Jira needed: two fake local apps with a Keycloak-style sign-in, and a stand-in for Claude Code that writes fictional plans and reports. The **real** login runner logs in to them in real Chrome windows. See **[demo/README.md](demo/README.md)**.

## Requirements

- Windows, Linux or macOS, with Google Chrome
- Python 3.9+ (packages in `requirements.txt`)
- Node.js, for the Chrome MCP servers (`npx chrome-devtools-mcp`)
- [Claude Code](https://claude.com/claude-code) on PATH (not needed for the demo)
- For planning from Jira: the Atlassian connector in Claude

## Setup

From the `qa-suite` folder:

```
python -m venv .venv
.venv\Scripts\activate                 (Windows)   ·   source .venv/bin/activate   (Linux/macOS)
pip install -r requirements.txt
copy .env.example .env                 (Windows)   ·   cp .env.example .env        (Linux/macOS)
```

Fill in `.env` with **test accounts only**. Don't run `playwright install`: the runner uses your own Chrome. Activate the venv in every new terminal before running the runner, `streamlit` or `claude`.

Then open the windows once (`python runner/browsers.py all`) and, if you want, install Claude in Chrome in each. Details in [runner/README.md](runner/README.md).

## Adapting it to your apps

| What | Where |
|---|---|
| Test users, their app, port and profile folder | `runner/users.py`, `.env` (`<PREFIX>_USER`, `_PASSWORD`, `_TOTP_SECRET`) |
| Sign-in page selectors, "logged in" checks, where the header shows the user | `KC` and `APP_CHECKS` at the top of `runner/login.py` |
| One chrome-devtools MCP server per user | `.mcp.json` |
| What Claude may and may not do | `.claude/settings.json` |
| Rules for running tests and writing reports | `CLAUDE.md` |
| Jira project and plan format | `.claude/skills/test-plan/SKILL.md` and `template.md` |
| Repos for code checks | list them in `repos/repos.txt`, and copy `repos/env.example` to `repos/.env` and fill it in |

The sign-in code expects a Keycloak-style login (username and password, then a one-time code). Other providers need their own selectors in `login.py`.

## Running it

**Control page:**

```
streamlit run runner/app.py
```

- **Overview:** windows, sessions, setup and latest results. Open, log in, close.
- **Plan:** a single task or epic, or **Bulk** (sprint, statuses, assignees → find tasks → tick → one plan).
- **Run:** pick a plan; it checks the sessions, optionally updates `repos/`, then runs `claude -p` with a live log and Stop.
- **Results** and **Logs:** reports with counts and screenshots, and every run's log.

**From the terminal:**

```
python runner/login.py all                 open the windows and log everyone in
python runner/login.py --check --fix       log in only the users whose session expired
python runner/browsers.py --close all      close the windows
claude                                     then: /test-plan DEMO-1234, or "Run sprints/<sprint>/<plan>.md"
```

## Folder structure

| Path | What it is |
|---|---|
| `CLAUDE.md` | Rules Claude follows: windows, logins, codes, safety, report format |
| `.claude/settings.json` | Permissions: allowed and denied tools |
| `.claude/skills/test-plan/` | The `/test-plan` skill: rules, plan template, code-check procedure |
| `.mcp.json` | One chrome-devtools MCP server per test user |
| `runner/` | Python: windows, login, codes, background jobs, control page, tests (`pytest runner`) |
| `sprints/<sprint>/` | Test plans, one folder per Jira sprint. `Sprint 14/` holds two fictional examples; `qasuite-tests/` a reusable test |
| `results/<sprint>/` | Reports and screenshots. `Sprint 14/` holds two fictional examples; real results aren't committed |
| `repos/` | Read-only copies of the app repos for code checks: clone script, repo list, settings template and a mock repo. Real clones aren't committed |
| `demo/` | Demo apps and a stand-in for Claude Code |

## Safety

- **Test environments only.** Never point it at production or at real customers' accounts.
- `.env`, `.chrome-profiles/`, `repos/` and real results are in `.gitignore`. Keep it that way: reports and screenshots can contain personal data.
- Chrome's remote-debugging port lets **any program on your computer** control that window. Use dedicated test accounts, and close the windows when you're done.
- Headless runs (`claude -p`) can't ask for approval: only what `.claude/settings.json` allows works. Keep the allow list narrow; never allow inline scripts such as `python -c`.

## Tests

```
pip install pytest
pytest runner
```

They cover the header user check, TOTP codes (RFC 6238 test values), plan and report parsing, folder mapping and background jobs. No browser, network or Jira needed.

## License

[MIT](LICENSE) · by [barrancocarlos](https://github.com/barrancocarlos)

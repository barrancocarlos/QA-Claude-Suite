# QA Suite. Demo mode

![Made with Python](Pics/python.jpg)

Try the whole suite on your own computer, with no real apps, accounts or Jira:

- `fake_apps.py` runs two small local apps (a customer app and a Backoffice) behind a Keycloak-style sign-in with one-time codes. The **real** `runner/login.py` logs in to them in real Chrome windows.
- `bin/claude` (`claude.cmd` on Windows) stands in for Claude Code. It answers the control page with fictional plans, Jira lists and reports. It never clicks anything.
- `demo.env` holds the demo users. Its passwords and TOTP secrets are fictional and public on purpose.

_Overview page_

![Overview page](Pics/home.png)

_Run page_

![Run page](Pics/run.png)

## Getting Started

### Before you start

- **Use a separate copy.** The demo replaces `.env` with fictional settings, so don't run it in a folder you use for real tests.
- **Close any other QA suite windows first.** The demo uses the same Chrome ports (9221–9224). If windows from another copy are open, the demo uses them instead. Close them from that copy with `python runner/browsers.py --close all`.
- **It creates its own Chrome profiles.** The first login creates four empty profiles in `.chrome-profiles/` in this copy. They're separate from your normal Chrome and safe to delete.

### Installing

Once, to set up:

```bash
# 1. Clone this repo (or unzip it) and open a terminal in the qa-suite folder

# 2. Create the venv
$ python -m venv .venv

# 3. Activate it
$ .venv\Scripts\activate

# 4. Install the packages
$ pip install -r requirements.txt

# 5. Copy the demo settings
$ copy demo\demo.env .env
```

### Running

Each time you run it:

```bash
# Terminal 1: activate the venv, then run this and leave it running
$ python demo/fake_apps.py

# Terminal 2: activate the venv, then put the fake claude first on the path
# PowerShell:
$ $env:PATH = "$PWD\demo\bin;" + $env:PATH
# cmd:
$ set PATH=%CD%\demo\bin;%PATH%

# In that same terminal (the page opens at http://localhost:8501)
$ streamlit run runner/app.py
```

## In the page

1. **Overview:** click **Check and fix all**. Four Chrome windows open and log in by themselves.
2. **Plan:** click **Refresh from Jira**, then type `DEMO-201` and click **Write plan**.
3. **Run:** pick `sprints/Sprint 15`, then the new plan, then click **Run test**.
4. **Results:** open the report. The two examples are under `Sprint 14`.

## To stop

```bash
# 1. Press Ctrl+C in both terminals

# 2. Close the windows
$ python runner/browsers.py --close all
```

3. Optional: delete `sprints/Sprint 15`, `results/Sprint 15` and `.chrome-profiles/`.

## Linux and macOS

Same steps, with these commands instead:

```bash
# Activate the venv
$ source .venv/bin/activate

# Copy the demo settings
$ cp demo/demo.env .env

# Fake claude on the path
$ export PATH="$PWD/demo/bin:$PATH"
```

## Folders

| Folder | What it holds |
|---|---|
| [`runner/`](runner/README.md) | Scripts that open and log in the Chrome windows, and the control page |
| [`demo/`](demo/README.md) | Fake apps and a fake `claude` for this demo |
| [`sprints/`](sprints/README.md) | Test plans, one folder per sprint |
| [`results/`](results/README.md) | Reports and screenshots of each run |
| [`repos/`](repos/README.md) | The app repos that code checks read |
| [`.claude/`](.claude/README.md) | Claude Code permissions and the `test-plan` skill |
| `Pics/` | Images for this README |

## Limits

The fake `claude` doesn't test anything: it only shows the flow and the file formats. Real runs need [Claude Code](https://claude.com/claude-code), your own apps, and the selectors in `runner/login.py` adapted to them.

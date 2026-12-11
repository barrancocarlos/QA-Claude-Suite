# Demo mode

Try the whole suite on your own computer, with no real apps, accounts or Jira:

- `fake_apps.py` runs two small local apps (a customer app and a Backoffice) behind a Keycloak-style sign-in with one-time codes. The **real** `runner/login.py` logs in to them in real Chrome windows.
- `bin/claude` (`claude.cmd` on Windows) stands in for Claude Code. It answers the control page's commands with fictional plans, Jira lists and reports. It never clicks anything.
- `demo.env` holds the demo users. Its passwords and TOTP secrets are fictional and public on purpose.

## Run it

From the `qa-suite` folder, with the venv active (see the main README):

1. Back up your own `.env` if you have one, then copy the demo settings:

   ```
   copy demo\demo.env .env          (Windows)
   cp demo/demo.env .env            (Linux/macOS)
   ```

2. Start the demo apps, in their own terminal:

   ```
   python demo/fake_apps.py
   ```

3. In another terminal, put the fake `claude` first on the PATH, then start the control page **from that same terminal**:

   ```
   $env:PATH = "$PWD\demo\bin;" + $env:PATH      (Windows PowerShell)
   set PATH=%CD%\demo\bin;%PATH%                  (Windows cmd)
   export PATH="$PWD/demo/bin:$PATH"              (Linux/macOS)

   streamlit run runner/app.py
   ```

4. In the control page (http://localhost:8501):
   - **Overview**: click **Check and fix all**. Four Chrome windows open and log in, including the one-time codes.
   - **Plan**: **Refresh from Jira**, then write a plan for `DEMO-201`, or pick **Bulk** → **Find tasks** → **Write one plan**.
   - **Run**: pick the new plan and click **Run test**. The live log shows the fake run; the report appears under **Results**.

## Clean up

- Stop the apps and the page with `Ctrl+C`, and close the windows: `python runner/browsers.py --close all`.
- Restore your own `.env`.
- Optional: delete `sprints/Sprint 15`, `sprints/Sprint 16`, `results/Sprint 15`, `results/Sprint 16` and `.chrome-profiles/`.

## Limits

The fake `claude` doesn't test anything: it only shows the flow and the file formats. Real runs need [Claude Code](https://claude.com/claude-code), your apps, and the selectors in `runner/login.py` adapted to them.

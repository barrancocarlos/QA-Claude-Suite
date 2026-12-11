# .claude/

Claude Code settings and skills for this project. The rules Claude follows while testing are in the root `CLAUDE.md`.

| Path | What it is |
|---|---|
| `settings.json` | What Claude may and may not do here. Shared with everyone who clones the repo |
| `settings.local.json` | Your personal settings. Ignored by git |
| `skills/test-plan/SKILL.md` | How Claude turns Jira tasks into a test plan |
| `skills/test-plan/template.md` | Plan layout, plus the formats the control page reads |
| `skills/test-plan/code-check.md` | How code checks (R-cases) read the repos in `repos/` and report |

## settings.json

**Allowed without asking**, so headless runs don't stop on a prompt:
- the four Chrome windows (`chrome-finance`, `chrome-admin`, `chrome-checker`, `chrome-adminroot` MCP tools)
- `python runner/otp_fill.py <user>`, which types a one-time code Claude never sees
- editing in `results/` and `sprints/`
- read-only Jira and Confluence tools
- read-only git in `repos/` (`log`, `show`, `diff`, `status`, `rev-parse`, `branch --show-current`)

**Always denied:**
- reading or editing `.env` files and `.chrome-profiles/`, so Claude never sees credentials
- running `runner/login.py`, `runner/browsers.py`, `runner/totp.py` and `clone_repos.py`: people and the control page run these, not Claude
- any Jira or Confluence write (create, edit, comment, transition)
- editing anything in `repos/`, so app code is read, never changed
- git options that could run other programs or write files (`-c`, `--output`, `--ext-diff`, `--exec-path`)

## How it's used

- The control page starts Claude with `claude -p`, and these settings apply to every run.
- On the **Plan** page, Claude runs the `test-plan` skill. You can also type `/test-plan DEMO-101` in Claude Code.
- To allow something only on your own machine, put it in `settings.local.json`, not here.

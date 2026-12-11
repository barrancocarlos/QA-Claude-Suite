# results/

Test reports live here. Each sprint folder in `sprints/` gets a folder with the same name here.

| Path | What it is |
|---|---|
| `Sprint 14/` | Fictional example reports for the two plans in `sprints/Sprint 14/` |
| `<sprint>/<plan>-results-<YYYY-MM-DD>.md` | The report of one run |
| `<sprint>/<plan>-screenshots/` | Its screenshots, named `<case>_<nn>_<what>.png`, for example `A-01_03_awaiting_approval.png` |
| `_ui-logs/` | Log of every run started from the control page. Hidden from the Results page |
| `_repos/` | Which commit each repo in `repos/` was on, before and after each update. Hidden from the Results page |

## Reading a report

Every report starts with a header the control page reads:

```
RESULT: PASS | FAIL | BLOCKED | NOT TESTABLE
REASON: ...    (only when BLOCKED, for example SESSION_EXPIRED)
USER: ...      (only when BLOCKED: whose window failed)
STEP: ...      (only when BLOCKED: where the run stopped)
```

- `RESULT` is the worst case result: FAIL > BLOCKED > NOT TESTABLE > PASS.
- After the run info, the **Verdict** table says, per Jira task, whether it is `DONE`, `NOT DONE` or `NOT VERIFIED`, and what to do next.
- Then come the summary per case, code checks, details of each failed or blocked case, and what the run left behind in the environment.

The full rules are in `CLAUDE.md` ("Reporting results").

## How it's used

Open the **Results** page of the control page to browse reports and screenshots. The **Overview** page shows how many passed in the latest folder.

Git ignores everything here except this README and the `Sprint 14/` examples, so your real reports are never pushed.

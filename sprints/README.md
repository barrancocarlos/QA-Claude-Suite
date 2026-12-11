# sprints/

Test plans live here: one folder per Jira sprint, one markdown file per plan.

| Path | What it is |
|---|---|
| `Sprint 14/` | Fictional example sprint with two plans. Copy their layout |
| `Sprint 14/DEMO-101_2026-12-01_1000.md` | Plan for one task (or an epic and its child tasks) |
| `Sprint 14/bulk_2026-12-02_0930.md` | Plan covering a group of tasks |
| `qasuite-tests/` | Hand-written plans that don't belong to a sprint |
| `_planner/` | Jira lists the Plan page generates. Ignored by git |

## File names

- One task or epic: `<TASK>_<YYYY-MM-DD>_<HHMM>.md`, for example `DEMO-101_2026-12-01_1000.md`
- Several tasks: `bulk_<YYYY-MM-DD>_<HHMM>.md`

## How it's used

1. On the control page's **Plan** page, pick a task (or several). Claude reads them from Jira and writes the plan here, following the `test-plan` skill (`.claude/skills/test-plan/`).
2. Each plan starts with a `qa-plan` field block that the control page reads: users, code checks, repos. The format is in `.claude/skills/test-plan/template.md`.
3. On the **Run** page, pick the sprint folder, then the plan, and click **Run test**. The report goes to `results/` under the same folder name.

You can also write a plan by hand. Follow the template and put it in a folder here.

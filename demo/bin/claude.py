"""Fake `claude` for the demo: answers the commands the control page sends.

The control page runs `claude -p "<prompt>" --output-format stream-json --verbose`.
With demo/bin first on PATH, this script answers instead of Claude Code:

    /test-plan options out=<file>          -> fictional Jira lists (sprints, statuses, assignees)
    /test-plan find … out=<file>           -> fictional tasks
    /test-plan DEMO-123 now=…              -> a fictional plan in sprints/<sprint>/
    /test-plan bulk keys=… sprint='…' now=… -> one fictional plan for several tasks
    Run <plan>.md … Save the report as …   -> a fictional PASS report

It never opens a browser and never reads .env. Output is fictional and says so.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path.cwd()  # the control page runs commands from the qa-suite folder
PAUSE = 0.6


def emit(event: dict) -> None:
    print(json.dumps(event), flush=True)
    time.sleep(PAUSE)


def say(text: str) -> None:
    emit({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})


def tool(name: str, args: dict) -> None:
    emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": args}]}})


def finish(result: str, started: float) -> None:
    emit({"type": "result", "subtype": "success", "is_error": False,
          "duration_ms": int((time.time() - started) * 1000), "total_cost_usd": 0.0, "result": result})


def arg(prompt: str, name: str) -> str | None:
    m = re.search(name + r"=(?:'([^']*)'|\"([^\"]*)\"|(\S+))", prompt)
    return next((g for g in m.groups() if g is not None), None) if m else None


def now_parts(prompt: str) -> tuple[str, str]:
    now = arg(prompt, "now") or datetime.now().strftime("%Y-%m-%d_%H%M")
    try:
        planned = datetime.strptime(now, "%Y-%m-%d_%H%M").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        planned = now
    return now, planned


def jira_search(args: dict) -> None:
    tool("mcp__atlassian__searchJiraIssuesUsingJql", args)


TASKS = [
    ("DEMO-201", "Transfers between own accounts show the fee", "In Review", "Jane Doe"),
    ("DEMO-202", "Backoffice: block and unblock an account", "In Review", "John Roe"),
    ("DEMO-203", "Statement download shows a progress bar", "DEV TEST", "Jane Doe"),
    ("DEMO-204", "Four-eyes request shows the requester's name", "In Review", "Alex Poe"),
    ("DEMO-205", "Login page: clearer error for a wrong code", "DEV TEST", "John Roe"),
]


def plan_text(keys: list[str], sprint: str, planned: str, title: str) -> str:
    rows = "\n".join(f"| {k} | A-0{i + 1} | — | Yes |" for i, k in enumerate(keys))
    cases = "\n\n".join(f"""#### A-0{i + 1} · {k} works as described

**Covers:** {k} · **Users:** `admin` · **Type:** happy path

| # | Window | Do | Expected |
|---|---|---|---|
| 1 | `chrome-admin` | Check the header shows `admin` | `admin` |
| 2 | `chrome-admin` | Open the Dashboard | "Dashboard" is shown |

**Result rules:** PASS when step 2 shows the Dashboard. FAIL otherwise.""" for i, k in enumerate(keys))
    return f"""<!-- qa-plan
format: 1
tasks: {", ".join(keys)}
sprint: {sprint}
users: admin
estimate_min: {5 * len(keys)}
code_checks:
repos:
-->
# {title} · Test plan

> Demo plan written by the fake `claude` (demo/bin). Fictional tasks.

| Item | Value |
|---|---|
| Tasks | {", ".join(keys)} |
| Sprint | {sprint} |
| Environment | demo · Finance `127.0.0.1:8801` · Backoffice `127.0.0.1:8802` |
| Apps | Backoffice |
| Users | `admin` (chrome-admin) |
| Planned | {planned} by the test-plan skill (demo) |
| Estimated run | ~{5 * len(keys)} min (0 code steps, 0 four-eyes approvals, 0 code checks) |

## Coverage

| Task | Cases | Code check | Testable |
|---|---|---|---|
{rows}

## Cases

### A · Demo

{cases}

## Clean-up

- Read-only plan: nothing to undo.
"""


def write_plan(keys: list[str], sprint: str, name: str, planned: str, title: str, started: float) -> None:
    for k in keys:
        jira_search({"jql": f"key = {k}", "fields": ["summary", "status", "assignee"]})
    say(f"Read {len(keys)} task(s). Writing the plan.")
    folder = ROOT / "sprints" / sprint
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(plan_text(keys, sprint, planned, title), encoding="utf-8")
    tool("Write", {"file_path": path.relative_to(ROOT).as_posix()})
    finish(f"Plan written (demo).\nPLAN_FILE: {path.relative_to(ROOT).as_posix()}", started)


def run_plan(prompt: str, started: float) -> None:
    m = re.search(r"Run (.+?\.md) exactly", prompt)
    plan = m.group(1) if m else "the plan"
    m = re.search(r"Save the report as (.+?\.md) and screenshots in (.+?/)", prompt)
    report = ROOT / (m.group(1) if m else f"results/demo-{datetime.now():%Y%m%d-%H%M}.md")
    say(f"Running {plan} in the prepared windows (demo: nothing is clicked).")
    tool("mcp__chrome-admin__take_snapshot", {})
    say("The header shows `admin`. Opening the Dashboard.")
    tool("mcp__chrome-admin__navigate_page", {"url": "http://127.0.0.1:8802/"})
    tool("mcp__chrome-admin__take_snapshot", {})
    tasks = "DEMO-201"
    try:
        text = (ROOT / plan).read_text(encoding="utf-8")
        f = re.search(r"^tasks:\s*(.*)$", text, re.MULTILINE)
        tasks = f.group(1).strip() if f and f.group(1).strip() else tasks
    except OSError:
        pass
    verdict = "\n".join(f"| {t.strip()} | DONE | Demo case PASS | Close the task |" for t in tasks.split(","))
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(f"""RESULT: PASS

# Demo run · Results

> Written by the fake `claude` (demo/bin). Nothing was tested: this shows the report format.

| Item | Value |
|---|---|
| Plan | `{plan}` |
| Run | {datetime.now():%Y-%m-%d %H:%M} |
| Run ID | `QA-AUTO-{datetime.now():%Y%m%d-%H%M}` |
| Environment | demo |

## Verdict

| Task | Verdict | Why | Next step |
|---|---|---|---|
{verdict}

RESULT is the run result (worst case); the verdict says whether each task is done.

## Environment state after testing

Demo run: nothing created or changed.
""", encoding="utf-8")
    tool("Write", {"file_path": report.relative_to(ROOT).as_posix()})
    finish("Report written (demo). RESULT: PASS", started)


def main() -> int:
    started = time.time()
    prompt = sys.argv[sys.argv.index("-p") + 1] if "-p" in sys.argv else " ".join(sys.argv[1:])
    emit({"type": "system", "subtype": "init", "mcp_servers": [
        {"name": n, "status": "connected"} for n in ("chrome-finance", "chrome-admin", "chrome-checker", "chrome-adminroot")]})

    if prompt.startswith("/test-plan options"):
        out = ROOT / (arg(prompt, "out") or "sprints/_planner/jira-options.json")
        jira_search({"jql": "project = DEMO AND sprint in openSprints()"})
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"sprints": ["Sprint 15", "Sprint 16"],
                                   "statuses": ["Open", "In Progress", "In Review", "DEV TEST", "Resolved"],
                                   "assignees": ["Alex Poe", "Jane Doe", "John Roe"],
                                   "updated": datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
        finish(f"OUT_FILE: {out.relative_to(ROOT).as_posix()}", started)
    elif prompt.startswith("/test-plan find"):
        out = ROOT / (arg(prompt, "out") or "sprints/_planner/find-demo.json")
        sprint = arg(prompt, "sprint") or "Sprint 15"
        jira_search({"jql": f"project = DEMO AND sprint = \"{sprint}\""})
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps([{"key": k, "summary": s, "status": st, "assignee": a, "type": "Task",
                                    "sprint": sprint} for k, s, st, a in TASKS]), encoding="utf-8")
        finish(f"OUT_FILE: {out.relative_to(ROOT).as_posix()}", started)
    elif prompt.startswith("/test-plan bulk"):
        keys = [k for k in (arg(prompt, "keys") or "DEMO-201").split(",") if k]
        sprint = arg(prompt, "sprint") or "Sprint 15"
        now, planned = now_parts(prompt)
        write_plan(keys, sprint, f"bulk_{now}.md", planned, f"Bulk · {len(keys)} demo tasks", started)
    elif prompt.startswith("/test-plan "):
        key = prompt.split()[1]
        now, planned = now_parts(prompt)
        write_plan([key], "Sprint 15", f"{key}_{now}.md", planned, f"{key} · demo task", started)
    elif prompt.startswith("Run "):
        run_plan(prompt, started)
    else:
        say("This is the demo `claude`: it only answers the control page's commands.")
        finish("demo", started)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Plan page of the control page."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import streamlit as st

from runner import jobs, plans
from runner.env import ROOT
from runner.folders import SPRINTS
from runner.ui import (RUNNING, launch, live_log, page_header, rel)


PLANNER_DIR = SPRINTS / "_planner"
OPTIONS_FILE = PLANNER_DIR / "jira-options.json"
KEY_RE = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")


def claude_step(label: str, prompt: str, minutes: int) -> dict:
    return jobs.step(label, ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"],
                     timeout=minutes * 60, killable=True)


def now_arg() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H%M")


def clean(value: str) -> str:
    """Remove quotes and characters Windows' command line treats specially."""
    return re.sub(r"[\"'&|<>^%]", "", value).strip()


def quoted(values: list[str]) -> str:
    return "'" + ",".join(clean(v) for v in values if clean(v)) + "'"


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def last_job_of(kind: str) -> Path | None:
    for d in jobs.all_jobs()[:30]:
        if jobs.info(d).get("meta", {}).get("kind") == kind:
            return d
    return None


def plan_file_of(job_dir: Path) -> Path | None:
    """The plan a planning run wrote, from Claude's final answer."""
    found = plans.plan_file_from_log(jobs.read_log(job_dir))
    if not found:
        return None
    p = Path(found)
    p = p if p.is_absolute() else ROOT / p
    return p if p.is_file() else None


def recent_plans(limit: int = 15) -> list[Path]:
    if not SPRINTS.is_dir():
        return []
    files = [p for p in SPRINTS.rglob("*.md") if "_planner" not in p.parts and p.name.lower() != "readme.md"]
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[:limit]


def plan_page() -> None:
    busy = jobs.running_job() is not None
    actions = page_header("Plan", "Claude reads Jira tasks and writes a test plan in sprints/<sprint>/")
    options = load_json(OPTIONS_FILE) or {}
    with actions:
        if st.button("Refresh from Jira", icon=":material/sync:", disabled=busy,
                     help="Reads sprints, statuses and assignees from the DEMO project for the dropdowns"):
            launch("jira options", [claude_step(
                "Claude reads Jira options",
                f"/test-plan options out={rel(OPTIONS_FILE)} now={now_arg()}", 10)],
                {"kind": "options"})
    if options.get("updated"):
        upd = str(options["updated"])
        try:  # the skill writes ISO (2026-12-07T20:04:00); older files used 2026-12-07_2004
            upd = datetime.fromisoformat(upd).strftime("%d %b %H:%M")
        except ValueError:
            try:
                upd = datetime.strptime(upd[:15], "%Y-%m-%d_%H%M").strftime("%d %b %H:%M")
            except ValueError:
                pass
        st.caption(f"Jira lists updated {upd}")
    else:
        st.caption("No Jira lists yet: click Refresh from Jira (takes about a minute). You can also type values.")

    left, right = st.columns([2, 3], gap="large")
    with left:
        single, bulk = st.tabs(["Single task", "Bulk"])
        with single, st.container(border=True):
            key = st.text_input("Task", placeholder="DEMO-1234",
                                help="A task or an epic. An epic gets one plan covering its child tasks.")
            key = key.strip().upper()
            minutes = st.number_input("Stop after (minutes)", 5, 120, 30, 5, key="single_min")
            valid = bool(KEY_RE.match(key))
            if key and not valid:
                st.caption(":red[Use a Jira key like DEMO-1234]")
            if st.button("Write plan", icon=":material/edit_note:", type="primary", width="stretch",
                         disabled=busy or not valid):
                launch(f"plan {key}", [claude_step(
                    f"Claude writes the plan for {key}",
                    f"/test-plan {key} now={now_arg()}", int(minutes))],
                    {"kind": "plan", "keys": [key]})

        with bulk, st.container(border=True):
            sprint = st.selectbox("Sprint", options.get("sprints") or [], index=None,
                                  placeholder="Choose or type a sprint", accept_new_options=True,
                                  key="bulk_sprint")
            statuses = st.multiselect("Status", options.get("statuses") or [], accept_new_options=True,
                                      placeholder="Any status", key="bulk_status")
            assignees = st.multiselect("Assignee", options.get("assignees") or [], accept_new_options=True,
                                       placeholder="Anyone", key="bulk_assignee")
            if st.button("Find tasks", icon=":material/search:", disabled=busy or not sprint, width="stretch"):
                out = PLANNER_DIR / f"find-{now_arg()}.json"
                args = [f"out={rel(out)}", f"now={now_arg()}", f"sprint={quoted([sprint])}"]
                if statuses:
                    args.append(f"status={quoted(statuses)}")
                if assignees:
                    args.append(f"assignee={quoted(assignees)}")
                launch(f"find {clean(sprint)}", [claude_step("Claude finds the tasks",
                                                            "/test-plan find " + " ".join(args), 10)],
                       {"kind": "find", "out": rel(out), "sprint": clean(sprint)})
            bulk_preview(busy)

    with right:
        live_log()
        last_plan_panel()


def bulk_preview(busy: bool) -> None:
    d = last_job_of("find")
    if not d or jobs.status(d).get("state") in RUNNING:
        return
    meta = jobs.info(d).get("meta", {})
    tasks = load_json(ROOT / meta.get("out", "")) if meta.get("out") else None
    if tasks is None:
        if jobs.status(d).get("state") != "ok":
            st.caption(":red[The last search failed. See the log.]")
        return
    st.markdown(f"**{len(tasks)} task{'s' if len(tasks) != 1 else ''}** in {meta.get('sprint', '')}")
    if not tasks:
        return
    rows = [{"Use": True, "Key": t.get("key", ""), "Summary": t.get("summary", ""),
             "Status": t.get("status", ""), "Assignee": t.get("assignee", ""), "Type": t.get("type", "")}
            for t in tasks]
    edited = st.data_editor(rows, hide_index=True, width="stretch", key=f"pick_{d.name}",
                            disabled=["Key", "Summary", "Status", "Assignee", "Type"],
                            column_config={"Use": st.column_config.CheckboxColumn(width="small"),
                                           "Summary": st.column_config.TextColumn(width="large")})
    keys = [r["Key"] for r in edited if r.get("Use") and r.get("Key")]
    minutes = st.number_input("Stop after (minutes)", 5, 180, 45, 5, key="bulk_min")
    ok = True
    if len(keys) > 25:
        st.warning(f"{len(keys)} tasks in one plan. Claude merges tasks that test the same "
                   "function, but this will take a while.", icon=":material/warning:")
        ok = st.checkbox(f"Yes, plan all {len(keys)} tasks", key=f"confirm_{d.name}")
    if st.button(f"Write one plan for {len(keys)} tasks", icon=":material/edit_note:", type="primary",
                 width="stretch", disabled=busy or not keys or not ok):
        sprint = meta.get("sprint", "")
        launch(f"plan bulk {sprint}", [claude_step(
            f"Claude writes one plan for {len(keys)} tasks",
            f"/test-plan bulk keys={','.join(keys)} sprint={quoted([sprint])} now={now_arg()}",
            int(minutes))], {"kind": "plan", "keys": keys, "sprint": sprint})


def last_plan_panel() -> None:
    plan_files = recent_plans()
    d = last_job_of("plan")
    newest = plan_file_of(d) if d and jobs.status(d).get("state") == "ok" else None
    with st.container(border=True):
        st.subheader("Plans")
        if not plan_files:
            st.caption("No plans yet.")
            return
        default = plan_files.index(newest) if newest in plan_files else 0
        # key follows the newest plan, so a new plan is selected as soon as it's written
        pick = st.selectbox("Plan", plan_files, index=default, format_func=rel,
                            key=f"plan_pick_{plan_files[0].name}", label_visibility="collapsed")
        st.caption("Run it from the **Run** page: pick its sprint folder, then this file.")
        with st.expander("Preview", expanded=pick == newest):
            body = pick.read_text(encoding="utf-8", errors="replace").splitlines()
            body = [re.sub(r"^(#{1,4}) ", lambda m: "#" * min(len(m[1]) + 2, 6) + " ", ln) for ln in body]
            st.markdown("\n".join(body))

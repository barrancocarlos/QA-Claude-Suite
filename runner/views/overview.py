"""Overview page of the control page."""

from __future__ import annotations

import importlib.util
import shutil

import streamlit as st

from runner import jobs, plans
from runner.env import ROOT
from runner.folders import RESULTS, subfolders
from runner.users import USERS
from runner.ui import (PAGES, RESULT_ORDER, STATE_LABEL, USER_ICON, check_sessions, current_job,
                       last_repo_update, launch, mark_unknown, page_header, py_step, rel, reports_in,
                       repos_ready, session_badge, window_status)


def overview_page() -> None:
    busy = jobs.running_job() is not None
    actions = page_header("Overview", "Test users, sessions and the latest results")
    with actions:
        if st.button("Check sessions", icon=":material/refresh:", disabled=busy):
            check_sessions(list(USERS))
            st.rerun()
        if st.button("Open all", icon=":material/open_in_new:", disabled=busy):
            launch("open all", [py_step("Open windows", "browsers.py", "all")])
        if st.button("Check and fix all", icon=":material/bolt:", type="primary", disabled=busy):
            mark_unknown(list(USERS))
            launch("check-fix all", [py_step("Check sessions and log in where needed",
                                             "login.py", "--check", "--fix", "all")])

    st.space("small")
    kpis()
    st.space("small")
    left, right = st.columns([3, 2], gap="large")
    with left:
        users_panel()
    with right:
        setup_panel()
        latest_results_panel()


@st.fragment(run_every=5)
def kpis() -> None:
    windows = window_status() or []
    sessions = st.session_state.get("sessions", {})
    checked = [s for s, _ in sessions.values() if s not in ("not checked", "re-check")]
    ok = sum(1 for s in checked if s.startswith("OK"))
    d = current_job()
    stt = jobs.status(d) if d else {}
    folders = subfolders(RESULTS)
    heads = [plans.read_report_header(p).get("RESULT") for p in reports_in(folders[0])] if folders else []
    passed = sum(1 for h in heads if h == "PASS")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Windows open", f"{sum(w['running'] for w in windows)} / {len(USERS)}", border=True)
    c2.metric("Sessions OK", f"{ok} / {len(checked)}" if checked else "—", border=True,
              help="From the last session check")
    c3.metric("Last run", STATE_LABEL.get(stt.get("state"), "—"), border=True,
              help=jobs.info(d).get("name") if d else None)
    c4.metric("Passed in latest folder", f"{passed} / {len(heads)}" if heads else "—", border=True,
              help=rel(folders[0]) if folders else None)


@st.fragment(run_every=3)
def users_panel() -> None:
    busy = jobs.running_job() is not None
    windows = {w["user"]: w for w in (window_status() or [])}
    sessions = st.session_state.get("sessions", {})
    st.subheader("Test users")
    for name, user in USERS.items():
        w = windows.get(name, {})
        status, when = sessions.get(name, ("not checked", None))
        label, color = session_badge(status if w.get("running") else "NOT RUNNING")
        with st.container(border=True, horizontal=True, vertical_alignment="center", gap="medium"):
            st.markdown(f"### {USER_ICON.get(name, ':material/person:')}", width=48)
            with st.container(gap=None):
                st.markdown(f"**{name}**")
                app = "Finance" if user.app == "finance" else "Backoffice"
                st.caption(f"{app} · port {w.get('port', user.port)}"
                           + (f" · checked {when}" if when and w.get("running") else ""))
            st.badge(label, color=color, help=status if status not in ("not checked",) else None)
            st.space("stretch")
            if w.get("running"):
                if st.button("Log in", key=f"login_{name}", icon=":material/login:", disabled=busy):
                    mark_unknown([name])
                    launch(f"login {name}", [py_step("Log in", "login.py", name)])
                if st.button("", key=f"close_{name}", icon=":material/close:", disabled=busy,
                             help="Close window"):
                    mark_unknown([name])
                    launch(f"close {name}", [py_step("Close window", "browsers.py", "--close", name)])
            else:
                if st.button("Open", key=f"open_{name}", icon=":material/open_in_new:", disabled=busy):
                    launch(f"open {name}", [py_step("Open window", "browsers.py", name)])
                if st.button("Log in", key=f"login_{name}", icon=":material/login:", disabled=busy):
                    mark_unknown([name])
                    launch(f"login {name}", [py_step("Log in", "login.py", name)])


def setup_panel() -> None:
    st.subheader("Setup")
    checks = [
        (".env", (ROOT / ".env").is_file(), "Credentials and URLs", ":material/key:"),
        ("CLAUDE.md", (ROOT / "CLAUDE.md").is_file(), "Rules for Claude", ":material/description:"),
        ("Playwright", importlib.util.find_spec("playwright") is not None, "Used by login.py",
         ":material/theater_comedy:"),
        ("Claude Code", shutil.which("claude") is not None, "Runs the tests", ":material/smart_toy:"),
        ("Repos", repos_ready(),
         f"Code checks · updated {last_repo_update()}" if last_repo_update()
         else "Code checks · repos/clone_repos.py + repos.txt", ":material/source:"),
    ]
    with st.container(border=True, gap="small"):
        for label, ok, hint, icon in checks:
            with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
                st.markdown(icon, width=24)
                with st.container(gap=None):
                    st.markdown(f"**{label}**")
                    st.caption(hint)
                st.space("stretch")
                st.badge("Ready" if ok else "Missing", color="green" if ok else "red")


def latest_results_panel() -> None:
    st.subheader("Latest results")
    folders = subfolders(RESULTS)
    with st.container(border=True):
        if not folders:
            st.caption("No results yet.")
            return
        folder = folders[0]
        heads = [plans.read_report_header(p).get("RESULT") or "No header" for p in reports_in(folder)]
        st.markdown(f"**{folder.name}** · {len(heads)} report{'s' if len(heads) != 1 else ''}")
        total = max(len(heads), 1)
        for res in [*RESULT_ORDER, "No header"]:
            n = heads.count(res)
            if n:
                st.progress(n / total, text=f"{res if res == 'No header' else res.title()}  ·  {n}")
        if st.button("Open results", icon=":material/arrow_forward:", key="go_results"):
            st.switch_page(PAGES["results"])

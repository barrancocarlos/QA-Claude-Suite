"""QA Suite control page.

    streamlit run runner/app.py          (from the qa-suite folder, venv active)

A remote control only: every button runs the same commands as the command line
(browsers.py, login.py, claude -p). No login or test logic lives here, so the
command line keeps working on its own. Look and feel: .streamlit/config.toml.

This file holds only the navigation. Each page is in runner/views/<page>.py;
helpers shared by the pages are in runner/ui.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runner import jobs  # noqa: E402
from runner.ui import (PAGES, run_strip)  # noqa: E402
from runner.views import logs, overview, plan, results, run  # noqa: E402

st.set_page_config(page_title="QA Suite", page_icon=":material/science:", layout="wide",
                   initial_sidebar_state="collapsed")


# ── Navigation ───────────────────────────────────────────────────────────────

@st.cache_resource(show_spinner=False)
def prune_logs_once() -> int:
    """Once per control-page start: delete run logs older than jobs.KEEP_LOG_DAYS (skipped while a job runs)."""
    return len(jobs.prune_old_logs())


prune_logs_once()

RESULTS_PAGE = st.Page(results.results_page, title="Results", icon=":material/fact_check:", url_path="results")
PAGES["results"] = RESULTS_PAGE
pages = [
    st.Page(overview.overview_page, title="Overview", icon=":material/dashboard:", default=True),
    st.Page(plan.plan_page, title="Plan", icon=":material/edit_note:", url_path="plan"),
    st.Page(run.run_page, title="Run", icon=":material/play_circle:", url_path="run"),
    RESULTS_PAGE,
    st.Page(logs.logs_page, title="Logs", icon=":material/terminal:", url_path="logs"),
]
nav = st.navigation(pages, position="top")
run_strip()
nav.run()

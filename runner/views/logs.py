"""Logs page of the control page."""

from __future__ import annotations

import re
from datetime import datetime

import streamlit as st

from runner import jobs
from runner.ui import (STATE_COLOR, STATE_LABEL, formatted, page_header)


def logs_page() -> None:
    page_header("Logs", "Every run started from this page, kept in results/_ui-logs/")
    past = jobs.all_jobs()
    if not past:
        st.info("No runs yet.")
        return
    left, right = st.columns([2, 3], gap="large")
    with left, st.container(border=True):
        rows = [{"Run": jobs.info(d).get("name", d.name),
                 "Started": datetime.strptime(d.name[:17], "%Y-%m-%d_%H%M%S").strftime("%d %b %H:%M")
                 if re.match(r"\d{4}-\d{2}-\d{2}_\d{6}", d.name) else "",
                 "State": STATE_LABEL.get(jobs.status(d).get("state"), "?")} for d in past]
        sel = st.dataframe(rows, hide_index=True, width="stretch", on_select="rerun",
                           selection_mode="single-row", key="logs_table")
    pick = past[sel.selection.rows[0] if sel.selection.rows else 0]
    with right, st.container(border=True):
        stt = jobs.status(pick)
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader(jobs.info(pick).get("name", pick.name))
            st.space("stretch")
            state = stt.get("state", "?")
            st.badge(STATE_LABEL.get(state, state), color=STATE_COLOR.get(state, "gray"))
        only = st.toggle("Messages only", key="past_only")
        with st.container(height=520, border=False):
            st.code("\n".join(formatted(jobs.read_log(pick), only)) or "(empty)",
                    language=None, wrap_lines=True)

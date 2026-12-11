"""Results page of the control page."""

from __future__ import annotations

import re
from datetime import datetime

import streamlit as st

from runner import plans
from runner.folders import RESULTS, subfolders
from runner.ui import (RESULT_COLOR, RESULT_ORDER, page_header, rel, reports_in)


def results_page() -> None:
    folders = subfolders(RESULTS)
    actions = page_header("Results", "Reports by folder, newest first")
    if not folders:
        st.info("No results yet.")
        return
    with actions:
        folder = st.selectbox("Folder", folders, format_func=lambda d: d.name, key=f"res_folder_{folders[0].name}",
                              label_visibility="collapsed", width=320)

    reports = reports_in(folder)
    heads = {p: plans.read_report_header(p) for p in reports}
    counts = {r: sum(1 for h in heads.values() if h.get("RESULT") == r) for r in RESULT_ORDER}
    cols = st.columns(5)
    cols[0].metric("Reports", len(reports), border=True)
    for col, r in zip(cols[1:], RESULT_ORDER):
        col.metric(r.title(), counts[r], border=True)

    if not reports:
        st.info(f"No reports in {rel(folder)}.")
        return

    rows = [{"Report": p.relative_to(folder).as_posix(),
             "Result": heads[p].get("RESULT", "—"),
             "Reason": heads[p].get("REASON", ""),
             "Updated": datetime.fromtimestamp(p.stat().st_mtime).strftime("%d %b %H:%M")}
            for p in reports]
    with st.container(border=True):
        sel = st.dataframe(rows, hide_index=True, width="stretch", on_select="rerun",
                           selection_mode="single-row", key=f"res_table_{folder.name}",
                           column_config={"Report": st.column_config.TextColumn(width="large")})
    picked = sel.selection.rows[0] if sel.selection.rows else 0
    rep = reports[picked]
    head = heads[rep]

    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader(rep.stem)
            st.space("stretch")
            if head.get("RESULT"):
                st.badge(head["RESULT"], color=RESULT_COLOR.get(head["RESULT"], "gray"))
        extra = " · ".join(f"{k}: {head[k]}" for k in ("REASON", "USER", "STEP") if head.get(k))
        if extra:
            st.caption(extra)
        text = rep.read_text(encoding="utf-8", errors="replace")
        body = plans.report_body(text)  # header already shown as the badge above
        # Shrink the report's own headings so they sit under the card title.
        body = [re.sub(r"^(#{1,4}) ", lambda m: "#" * min(len(m[1]) + 2, 6) + " ", ln) for ln in body]
        st.markdown("\n".join(body))
        images = plans.linked_images(rep, text)
        if images:
            st.markdown("**Screenshots**")
            img_cols = st.columns(3)
            for i, img in enumerate(images):
                img_cols[i % 3].image(str(img), caption=img.name)

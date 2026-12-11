"""Run page of the control page."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import streamlit as st

from runner import jobs, plans
from runner.env import ROOT
from runner.folders import SPRINTS, missing_repos, results_folder_for, subfolders
from runner.users import USERS
from runner.ui import (PY, REPO_STATE_DIR, add_to_repo_list, launch, live_log, page_header, py_step,
                       rel, repos_auth_ok, repos_ready)


def run_page() -> None:
    busy = jobs.running_job() is not None
    page_header("Run a test", "Claude runs headless in the prepared windows and writes the report")
    left, right = st.columns([2, 3], gap="large")

    with left, st.container(border=True):
        sources = subfolders(SPRINTS)
        if (ROOT / "tests").is_dir():
            sources.append(ROOT / "tests")
        if not sources:
            st.info("No sprint folders found in sprints/.")
            return
        # keys follow the newest folder / file, so new work is preselected as soon as it's written
        src = st.selectbox("Folder", sources, format_func=rel, key=f"run_src_{sources[0].name}")
        tests = [rel(p) for p in sorted(src.rglob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)]
        if not tests:
            st.info(f"No .md files in {rel(src)}.")
            return
        test = st.selectbox("Test", tests, key=f"run_test_{src.name}_{Path(tests[0]).name}",
                            format_func=lambda t: t[len(rel(src)) + 1:])
        text = (ROOT / test).read_text(encoding="utf-8", errors="replace")
        needed = [u for u in USERS if u in set(plans.users(text))]
        users = st.multiselect("Users this test needs", list(USERS), default=needed,
                               key=f"run_users_{test}",
                               help="Detected from the chrome-… windows the test mentions. Pick them if none are detected.")
        preflight = st.toggle("Check and fix their sessions first", value=True)
        rcases = plans.code_checks(text)
        update_repos = False
        add_missing: list[str] = []
        if rcases:
            ready = repos_ready()
            update_repos = st.toggle("Update repos first", value=ready, disabled=not ready,
                                     key=f"run_repos_{test}",
                                     help=f"{len(rcases)} code check(s) in this plan. Runs "
                                          "clone_repos.py in repos/ and records each repo's commit "
                                          "before and after.")
            if not ready:
                st.caption(":orange[repos/clone_repos.py or repos/repos.txt is missing: "
                           "code checks use the repos as they are.]")
            elif update_repos and not repos_auth_ok():
                st.caption(":orange[repos/.env has no GIT_USER / GIT_TOKEN and GIT_BASE is not an "
                           "SSH URL: the update can't ask for them here and will fail.]")
            missing = missing_repos(text) if ready else []
            if missing:
                names = ", ".join(f"`{m}`" for m in missing)
                if update_repos:
                    if st.checkbox(f"Add missing repos to repos.txt and download them: {names}",
                                   value=True, key=f"run_addrepos_{test}",
                                   help="The code checks name these repos, but repos/repos.txt doesn't "
                                        "list them. If a name doesn't exist on GitHub, the update log "
                                        "says so and that code check ends NOT VERIFIED."):
                        add_missing = missing
                else:
                    st.caption(f":orange[Repos not downloaded yet: {names}. Turn on \"Update repos "
                               "first\" to add and download them.]")
        est_min = plans.estimate_min(text)
        limit = plans.time_limit_min(est_min)  # the plan's estimate plus 30% margin
        minutes = st.number_input("Stop Claude after (minutes)", min_value=5, max_value=180, value=limit, step=5,
                                  key=f"run_minutes_{test}")
        if est_min:
            st.caption(f"Plan estimate: ~{est_min} min. Default limit includes a 30% margin.")

        out = results_folder_for(src)
        stem = Path(test).stem
        today = datetime.now().strftime("%Y-%m-%d")
        if out:
            report = f"{rel(out)}/{stem}-results-{today}.md"
            shots = f"{rel(out)}/{stem}-screenshots/"
            st.caption(f"Report: `{report}`  \nScreenshots: `{shots}`")
            where = (f" Save the report as {report} and screenshots in {shots} "
                     f"(this replaces any report path written in the test).")
        else:
            where = " Save the report where the test says."

        # Only "run this file, follow CLAUDE.md" plus this run's details: the rules live in CLAUDE.md.
        prompt = (f"Run {test} exactly as written, following CLAUDE.md (credentials and login, "
                  f"code in repos/, reporting results).{where}")
        state_file = rel(REPO_STATE_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}.json")
        if rcases and update_repos:
            prompt += f" Repo-state file for the code checks: {state_file}."
        elif rcases:
            prompt += " Repos were not updated in this run: there is no repo-state file."
        if st.button("Run test", icon=":material/play_arrow:", type="primary", disabled=busy, width="stretch"):
            steps = []
            if preflight and users:
                steps.append(py_step("Check and fix sessions", "login.py", "--check", "--fix", *users))
            if rcases and update_repos:
                if add_missing:
                    add_to_repo_list(add_missing)
                steps += [
                    py_step("Record repo state", "repo_state.py", "save", state_file, stop_on_fail=False),
                    jobs.step("Update repos", [PY, "clone_repos.py", "--file", "repos.txt"],
                              cwd="repos", timeout=900, stop_on_fail=False),
                    py_step("Compare repo state", "repo_state.py", "compare", state_file,
                            stop_on_fail=False),
                ]
            steps.append(jobs.step("Claude runs the test",
                                   ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"],
                                   timeout=int(minutes) * 60, killable=True))
            launch(f"test {stem}", steps)
        st.caption("Headless: Claude can't ask you anything, and only tools allowed in "
                   ".claude/settings.json work.")
        with st.expander("Preview test"):
            st.markdown(text)

    with right:
        live_log()

"""Shared constants and helpers for the control page's pages (runner/views/)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import streamlit as st

from runner import jobs
from runner.env import ROOT
from runner.folders import REPOS, RESULTS


PY = sys.executable
RUNNING = ("starting", "running")

STATE_COLOR = {"ok": "green", "failed": "red", "stopped": "orange", "timeout": "red",
               "died": "red", "running": "blue", "starting": "blue"}
STATE_LABEL = {"ok": "Finished", "failed": "Failed", "stopped": "Stopped", "timeout": "Timed out",
               "died": "Stopped unexpectedly", "running": "Running", "starting": "Starting"}
RESULT_COLOR = {"PASS": "green", "FAIL": "red", "BLOCKED": "orange", "NOT TESTABLE": "gray"}
RESULT_ORDER = ["PASS", "FAIL", "BLOCKED", "NOT TESTABLE"]
USER_ICON = {"finance": ":material/account_balance_wallet:", "admin": ":material/badge:",
             "checker": ":material/verified_user:", "adminroot": ":material/shield_person:"}
REPO_STATE_DIR = RESULTS / "_repos"
PAGES: dict = {}  # pages other pages switch to, set by app.py (e.g. "results")


# ── Helpers ──────────────────────────────────────────────────────────────────

def run_cli(args: list[str], timeout: int = 240) -> tuple[int, str]:
    """Run a runner command and wait for it (only for quick, read-only commands)."""
    kwargs: dict = {"cwd": str(ROOT), "capture_output": True, "text": True,
                    "encoding": "utf-8", "errors": "replace", "timeout": timeout}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        r = subprocess.run([PY, *args], **kwargs)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "timed out"


def last_json(text: str):
    for line in reversed(text.strip().splitlines()):
        line = line.strip()
        if line.startswith("["):
            try:
                return json.loads(line)
            except ValueError:
                return None
    return None


def launch(name: str, steps: list[dict], meta: dict | None = None) -> None:
    try:
        jobs.start(name, steps, meta)
    except jobs.JobBusy:
        st.toast("Another run is still going. Wait for it or stop it.", icon=":material/hourglass:")
        return
    time.sleep(0.5)
    st.rerun(scope="app")


def py_step(label: str, script: str, *args: str, **kw) -> dict:
    return jobs.step(label, [PY, f"runner/{script}", *args], **kw)


def mark_unknown(users: list[str]) -> None:
    sessions = st.session_state.setdefault("sessions", {})
    for u in users:
        sessions[u] = ("re-check", None)


def window_status() -> list[dict] | None:
    _, out = run_cli(["runner/browsers.py", "--status", "--json"], timeout=30)
    return last_json(out)


def check_sessions(users: list[str]) -> None:
    with st.spinner("Checking sessions… (opens a temporary tab in each window)"):
        _, out = run_cli(["runner/login.py", "--check", "--json", *users])
    data = last_json(out)
    if data is None:
        st.toast(out.strip()[:200] or "Session check failed", icon=":material/error:")
        return
    now = datetime.now().strftime("%H:%M")
    sessions = st.session_state.setdefault("sessions", {})
    for r in data:
        sessions[r["user"]] = (r["status"], now)


def session_badge(status: str) -> tuple[str, str]:
    if status.startswith("OK"):
        return "Logged in", "green"
    if status == "EXPIRED":
        return "Expired", "orange"
    if status == "NOT RUNNING":
        return "No window", "gray"
    if status.startswith("WRONG USER"):
        return "Wrong user", "red"
    if status in ("not checked", "re-check"):
        return "Not checked", "gray"
    return "Error", "red"


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def repos_ready() -> bool:
    return (REPOS / "clone_repos.py").is_file() and (REPOS / "repos.txt").is_file()


def repos_auth_ok() -> bool:
    """True if clone_repos.py won't have to ask for credentials: GIT_USER and GIT_TOKEN
    are set (repos/.env or environment), or GIT_BASE is an SSH URL. Only key names
    and the SSH prefix are looked at; no value is kept or shown."""
    present, ssh = set(), False
    try:
        lines = (REPOS / ".env").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        lines = []
    for raw in lines:
        line = raw.strip().removeprefix("export ").strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if value.strip().strip("\"'"):
            present.add(key)
        if key == "GIT_BASE":
            ssh = value.strip().strip("\"'").startswith(("git@", "ssh://"))
    present |={k for k in ("GIT_USER", "GIT_TOKEN") if os.environ.get(k)}
    ssh = ssh or os.environ.get("GIT_BASE", "").startswith(("git@", "ssh://"))
    return ssh or {"GIT_USER", "GIT_TOKEN"} <= present


def add_to_repo_list(entries: list[str]) -> None:
    path = REPOS / "repos.txt"
    text = path.read_text(encoding="utf-8-sig", errors="replace").rstrip("\r\n \t")
    path.write_text(text + "\n" + "\n".join(entries) + "\n", encoding="utf-8")


def last_repo_update() -> str | None:
    files = sorted(REPO_STATE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime) \
        if REPO_STATE_DIR.is_dir() else []
    if not files:
        return None
    return datetime.fromtimestamp(files[-1].stat().st_mtime).strftime("%d %b %H:%M")


def reports_in(folder: Path) -> list[Path]:
    return sorted(folder.rglob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)


def page_header(title: str, subtitle: str = ""):
    """Big title on the left; returns a right-aligned container for actions."""
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    with left:
        st.title(title)
        if subtitle:
            st.caption(subtitle)
    return right.container(horizontal=True, horizontal_alignment="right", gap="small")


# ── Claude log formatting ────────────────────────────────────────────────────

ARG_KEYS = ("url", "uid", "value", "text", "filePath", "file_path", "command", "key", "pageIdx")


def short(value, n: int = 140) -> str:
    s = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def fmt_tool(name: str, args: dict) -> str:
    if name.startswith("mcp__"):
        _, server, tool = (name.split("__", 2) + ["", ""])[:3]
        picked = {k: args[k] for k in ARG_KEYS if k in args}
        detail = " ".join(f"{k}={short(v, 80)}" for k, v in picked.items()) if picked else ""
        return f"→  {server} › {tool}  {detail}".rstrip()
    if name == "Bash":
        return f"$  {short(args.get('command', ''), 160)}"
    if name in ("Write", "Edit", "Read"):
        return f"·  {name.lower()} {args.get('file_path', '')}"
    return f"·  {name} {short(args, 100)}"


def fmt_line(raw: str) -> list[tuple[str, str]]:
    """(kind, text) pairs. kinds: step, msg, tool, err, result, raw."""
    s = raw.strip()
    if not s:
        return []
    if s.startswith("==="):
        return [("step", s)]
    if not s.startswith("{"):
        return [("raw", raw.rstrip())]
    try:
        ev = json.loads(s)
    except ValueError:
        return [("raw", raw.rstrip())]

    t = ev.get("type")
    if t == "system" and ev.get("subtype") == "init":
        servers = [f"{m.get('name')}:{m.get('status')}" for m in ev.get("mcp_servers", [])
                   if str(m.get("name", "")).startswith("chrome")]
        return [("msg", "Claude started" + (f" · {', '.join(servers)}" if servers else ""))]
    if t == "assistant":
        out = []
        for c in ev.get("message", {}).get("content", []):
            if c.get("type") == "text" and c.get("text", "").strip():
                out.append(("msg", "»  " + c["text"].strip()))
            elif c.get("type") == "tool_use" and c.get("name") != "TodoWrite":
                out.append(("tool", fmt_tool(c.get("name", ""), c.get("input") or {})))
        return out
    if t == "user":
        out = []
        for c in ev.get("message", {}).get("content", []) or []:
            if isinstance(c, dict) and c.get("type") == "tool_result" and c.get("is_error"):
                content = c.get("content")
                if isinstance(content, list):
                    content = " ".join(x.get("text", "") for x in content if isinstance(x, dict))
                out.append(("err", "!  " + short(content or "tool error", 200)))
        return out
    if t == "result":
        secs = (ev.get("duration_ms") or 0) / 1000
        cost = ev.get("total_cost_usd")
        head = f"■  Claude finished: {ev.get('subtype', '?')}{' (error)' if ev.get('is_error') else ''}, {secs:.0f}s"
        if cost is not None:
            head += f", ${cost:.2f}"
        return [("result", head)]
    return []


def formatted(lines: list[str], messages_only: bool) -> list[str]:
    out = []
    for raw in lines:
        for kind, text in fmt_line(raw):
            if messages_only and kind == "tool":
                continue
            out.append(text)
    return out


def elapsed(stt: dict) -> str:
    started = stt.get("started") or stt.get("updated") or time.time()
    secs = int((stt.get("finished") or time.time()) - started)
    return f"{secs // 60}m {secs % 60:02d}s" if secs >= 60 else f"{secs}s"


def current_job() -> Path | None:
    return jobs.running_job() or next(iter(jobs.all_jobs()), None)


# ── Run status strip (every page) ────────────────────────────────────────────

@st.fragment(run_every=2)
def run_strip() -> None:
    d = current_job()
    state = jobs.status(d).get("state") if d else None
    prev = st.session_state.get("_job")
    st.session_state["_job"] = (d.name if d else None, state)
    if prev and d and prev[0] == d.name and prev[1] in RUNNING and state not in RUNNING:
        st.rerun(scope="app")  # finished: re-enable buttons, refresh results
    if not d or state not in RUNNING:
        return
    stt = jobs.status(d)
    with st.container(border=True, horizontal=True, vertical_alignment="center", gap="medium"):
        st.badge("Running", icon=":material/progress_activity:", color="blue")
        st.markdown(f"**{jobs.info(d).get('name', d.name)}** · {stt.get('step_label', '')} · {elapsed(stt)}")
        st.space("stretch")
        if st.button("Stop", icon=":material/stop_circle:", key="strip_stop"):
            jobs.request_stop(d)
            st.toast("Stopping… a login in progress finishes first.")


# ── Live log (Plan and Run pages) ────────────────────────────────────────────

@st.fragment(run_every=1.5)
def live_log() -> None:
    d = current_job()
    with st.container(border=True):
        if d is None:
            st.subheader("Live log")
            st.caption("No runs yet. Logs of every run are kept in results/_ui-logs/.")
            return
        stt = jobs.status(d)
        state = stt.get("state", "?")
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader(jobs.info(d).get("name", d.name))
            st.space("stretch")
            st.badge(STATE_LABEL.get(state, state), color=STATE_COLOR.get(state, "gray"))
        st.caption(f"{stt.get('step_label', '')} · {elapsed(stt)}")
        with st.container(horizontal=True, vertical_alignment="center"):
            only = st.toggle("Messages only", key="live_only")
            st.space("stretch")
            if state in RUNNING and st.button("Stop", icon=":material/stop_circle:", key="log_stop"):
                jobs.request_stop(d)
                st.toast("Stopping… a login in progress finishes first.")
        lines = formatted(jobs.read_log(d), only)
        with st.container(height=520, autoscroll=True, border=False):
            st.code("\n".join(lines) or "(waiting for output…)", language=None, wrap_lines=True)


"""Background jobs for the control page. Standard library only.

A job is a list of steps (commands) run one after another by a small background
process, so a run keeps going if the page is refreshed or closed. Each job has a
folder in results/_ui-logs/<time>_<name>/ with:

    job.json     what to run
    log.txt      everything the commands print
    status.json  running / ok / failed / stopped / timeout, updated every few seconds
    stop         created by the page to ask the job to stop

Only one job runs at a time, because the Chrome windows are shared.

Stopping: a step marked "killable" (the Claude run) is stopped at once. Other
steps (logins, opening windows) are allowed to finish first, so a window that
is being opened is never killed half-way.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

if __package__ in (None, ""):  # allow "python runner/jobs.py exec <dir>"
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "runner"

from runner.env import ROOT  # noqa: E402

LOG_ROOT = ROOT / "results" / "_ui-logs"
HEARTBEAT = 3.0  # seconds between status updates while a step runs
DEAD_AFTER = 20.0  # a "running" job with no update for this long is treated as dead
KEEP_LOG_DAYS = 30  # job folders older than this are deleted when the control page starts
IS_WINDOWS = sys.platform == "win32"


class JobBusy(Exception):
    pass


def step(label: str, cmd: list[str], *, timeout: float | None = None,
         stop_on_fail: bool = True, killable: bool = False, cwd: str | None = None) -> dict:
    """cwd: a folder relative to ROOT to run the command in (default: ROOT)."""
    return {"label": label, "cmd": cmd, "timeout": timeout,
            "stop_on_fail": stop_on_fail, "killable": killable, "cwd": cwd}


# ── Reading jobs (used by the page) ──────────────────────────────────────────

def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def all_jobs() -> list[Path]:
    """Job folders, newest first."""
    if not LOG_ROOT.is_dir():
        return []
    return sorted((d for d in LOG_ROOT.iterdir() if (d / "job.json").is_file()), reverse=True)


def status(job_dir: Path) -> dict:
    st = _read_json(job_dir / "status.json")
    if st.get("state") == "running" and time.time() - st.get("updated", 0) > DEAD_AFTER:
        st["state"] = "died"
    return st


def info(job_dir: Path) -> dict:
    return _read_json(job_dir / "job.json")


def running_job() -> Path | None:
    for d in all_jobs()[:5]:
        if status(d).get("state") in ("starting", "running"):
            return d
    return None


def _job_time(job_dir: Path) -> datetime:
    """When the job was started: from its folder name (<YYYY-MM-DD_HHMMSS>_<name>), else its mtime."""
    try:
        return datetime.strptime(job_dir.name[:17], "%Y-%m-%d_%H%M%S")
    except ValueError:
        return datetime.fromtimestamp(job_dir.stat().st_mtime)


def prune_old_logs(days: int = KEEP_LOG_DAYS, now: datetime | None = None) -> list[Path]:
    """Delete job folders in results/_ui-logs/ older than `days`. Returns the folders deleted.

    Does nothing while a job is running. Only touches folders that hold a job.json."""
    if running_job():
        return []
    cutoff = (now or datetime.now()) - timedelta(days=days)
    removed = []
    for d in all_jobs():
        if status(d).get("state") in ("starting", "running"):
            continue
        if _job_time(d) < cutoff:
            shutil.rmtree(d, ignore_errors=True)
            removed.append(d)
    return removed


def read_log(job_dir: Path, max_lines: int = 2000) -> list[str]:
    try:
        text = (job_dir / "log.txt").read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return []
    lines = text.splitlines()
    return lines[-max_lines:]


# ── Starting and stopping (used by the page) ─────────────────────────────────

def start(name: str, steps: list[dict], meta: dict | None = None) -> Path:
    if running_job():
        raise JobBusy("another run is still going")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")[:60] or "job"
    job_dir = LOG_ROOT / f"{datetime.now():%Y-%m-%d_%H%M%S}_{slug}"
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "job.json").write_text(json.dumps(
        {"name": name, "steps": steps, "meta": meta or {}, "created": time.time()}, indent=2),
        encoding="utf-8")
    _write_status(job_dir, state="starting")
    (job_dir / "log.txt").touch()

    args = [sys.executable, "-u", str(Path(__file__).resolve()), "exec", str(job_dir)]
    kwargs: dict = {"cwd": str(ROOT), "stdin": subprocess.DEVNULL,
                    "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if IS_WINDOWS:
        kwargs["creationflags"] = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                                   | subprocess.CREATE_NO_WINDOW)
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(args, **kwargs)
    return job_dir


def request_stop(job_dir: Path) -> None:
    (job_dir / "stop").touch()


# ── The background process ───────────────────────────────────────────────────

def _write_status(job_dir: Path, **fields) -> None:
    st = _read_json(job_dir / "status.json")
    st.update(fields, updated=time.time())
    tmp = job_dir / "status.json.tmp"
    tmp.write_text(json.dumps(st), encoding="utf-8")
    os.replace(tmp, job_dir / "status.json")


def _log(job_dir: Path, text: str) -> None:
    with open(job_dir / "log.txt", "a", encoding="utf-8") as f:
        f.write(text + "\n")


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if IS_WINDOWS:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def _resolve(cmd: list[str]) -> list[str]:
    """Find programs like 'claude' (claude.cmd on Windows) on PATH."""
    import shutil
    first = shutil.which(cmd[0]) or cmd[0]
    return [first, *cmd[1:]]


def run_job(job_dir: Path) -> None:
    job = info(job_dir)
    _write_status(job_dir, state="running", pid=os.getpid(), started=time.time(), step=0)
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    final = "ok"

    for i, s in enumerate(job.get("steps", []), start=1):
        if (job_dir / "stop").exists():
            final = "stopped"
            break
        _write_status(job_dir, step=i, step_label=s["label"])
        _log(job_dir, f"=== {i}. {s['label']}")
        where = f"(in {s['cwd']}) " if s.get("cwd") else ""
        _log(job_dir, "$ " + where + " ".join(s["cmd"]))

        cwd = ROOT / s["cwd"] if s.get("cwd") else ROOT
        kwargs: dict = {"cwd": str(cwd), "env": env, "stdin": subprocess.DEVNULL,
                        "stderr": subprocess.STDOUT}
        if IS_WINDOWS:
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            kwargs["start_new_session"] = True
        began = time.time()
        with open(job_dir / "log.txt", "ab") as out:
            try:
                proc = subprocess.Popen(_resolve(s["cmd"]), stdout=out, **kwargs)
            except OSError as e:
                out.write(f"could not start: {e}\n".encode())
                rc, outcome = -1, "failed"
            else:
                outcome = None
                while True:
                    try:
                        rc = proc.wait(timeout=HEARTBEAT)
                        break
                    except subprocess.TimeoutExpired:
                        _write_status(job_dir)  # heartbeat
                        if s.get("timeout") and time.time() - began > s["timeout"]:
                            _kill_tree(proc)
                            rc, outcome = proc.wait(), "timeout"
                            break
                        if s.get("killable") and (job_dir / "stop").exists():
                            _kill_tree(proc)
                            rc, outcome = proc.wait(), "stopped"
                            break
                outcome = outcome or ("ok" if rc == 0 else "failed")

        _log(job_dir, f"=== {i}. {s['label']}: {outcome} (exit {rc}, {time.time() - began:.0f}s)")
        if outcome in ("stopped", "timeout"):
            final = outcome
            break
        if outcome == "failed":
            final = "failed"
            if s.get("stop_on_fail", True):
                break

    if final == "ok" and (job_dir / "stop").exists():
        final = "stopped"
    _write_status(job_dir, state=final, finished=time.time())


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "exec":
        run_job(Path(sys.argv[2]))
    else:
        print("usage: python runner/jobs.py exec <job folder>   (started by the control page)")
        sys.exit(2)

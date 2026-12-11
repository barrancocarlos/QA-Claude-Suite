"""Tests for the run-log retention in runner/jobs.py. Temporary folders only."""
import json
import time
from datetime import datetime

import pytest

from runner import jobs

NOW = datetime(2026, 12, 10, 12, 0)


@pytest.fixture
def log_root(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "LOG_ROOT", tmp_path)
    return tmp_path


def _job(root, name, state="ok", job_json=True):
    d = root / name
    d.mkdir()
    if job_json:
        (d / "job.json").write_text("{}", encoding="utf-8")
    (d / "status.json").write_text(json.dumps({"state": state, "updated": time.time()}), encoding="utf-8")
    return d


def test_prune_deletes_only_old_job_folders(log_root):
    old = _job(log_root, "2026-11-01_090000_test-old")
    recent = _job(log_root, "2026-11-20_090000_test-recent")
    not_a_job = _job(log_root, "2026-01-01_090000_no-job-json", job_json=False)
    removed = jobs.prune_old_logs(30, now=NOW)
    assert removed == [old]
    assert not old.exists()
    assert recent.exists() and not_a_job.exists()


def test_prune_does_nothing_while_a_job_runs(log_root):
    old = _job(log_root, "2026-11-01_090000_test-old")
    _job(log_root, "2026-12-10_115900_test-running", state="running")
    assert jobs.prune_old_logs(30, now=NOW) == []
    assert old.exists()


def test_prune_keeps_jobs_that_died(log_root):
    # a "running" job with no update for long is "died": not running, so old ones go
    d = _job(log_root, "2026-10-01_090000_test-died", state="running")
    (d / "status.json").write_text(json.dumps({"state": "running", "updated": 0}), encoding="utf-8")
    assert jobs.prune_old_logs(30, now=NOW) == [d]

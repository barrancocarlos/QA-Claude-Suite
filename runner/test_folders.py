"""Tests for runner/folders.py: folder sort, results folder, missing repos. Temporary folders only."""
import os

from runner import folders


def _touch(path, mtime):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    os.utime(path, (mtime, mtime))


# ── Sprint folder sort ───────────────────────────────────────────────────────

def test_subfolders_newest_md_first(tmp_path):
    _touch(tmp_path / "Sprint A" / "old.md", 1000)
    _touch(tmp_path / "Sprint B" / "deep" / "new.md", 3000)  # any depth counts
    _touch(tmp_path / "Sprint C" / "mid.md", 2000)
    _touch(tmp_path / "Sprint C" / "other.txt", 9000)      # only .md files count
    assert [d.name for d in folders.subfolders(tmp_path)] == ["Sprint B", "Sprint C", "Sprint A"]


def test_subfolders_skips_hidden_and_underscore(tmp_path):
    for name in ("Sprint A", "_planner", "_archive", ".git"):
        (tmp_path / name).mkdir()
    (tmp_path / "file.md").write_text("x", encoding="utf-8")
    assert [d.name for d in folders.subfolders(tmp_path)] == ["Sprint A"]


def test_subfolders_missing_parent(tmp_path):
    assert folders.subfolders(tmp_path / "nope") == []


# ── results_folder_for ───────────────────────────────────────────────────────

def test_results_folder_same_name(tmp_path):
    results = tmp_path / "results"
    (results / "Sprint 12").mkdir(parents=True)
    src = tmp_path / "sprints" / "Sprint 12"
    assert folders.results_folder_for(src, results, tmp_path) == results / "Sprint 12"


def test_results_folder_new_sprint(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    src = tmp_path / "sprints" / "Sprint 251226"
    assert folders.results_folder_for(src, results, tmp_path) == results / "Sprint 251226"


def test_results_folder_ignores_other_names_with_the_same_number(tmp_path):
    results = tmp_path / "results"
    (results / "sprint-010126").mkdir(parents=True)
    src = tmp_path / "sprints" / "Sprint 10 (2 Epics)"
    assert folders.results_folder_for(src, results, tmp_path) == results / "Sprint 10 (2 Epics)"


def test_results_folder_for_tests_folder(tmp_path):
    assert folders.results_folder_for(tmp_path / "tests", tmp_path / "results", tmp_path) is None


# ── Missing repos ────────────────────────────────────────────────────────────

def test_missing_repos(tmp_path):
    repos = tmp_path / "repos"
    (repos / "b-service").mkdir(parents=True)                               # downloaded
    (repos / "repos.txt").write_text("A-Service@main\n\n", encoding="utf-8")  # listed (any case, any branch)
    plan = ("<!-- qa-plan\nrepos: a-service, b-service, c-service@dev, c-service, "
            "bad name, -dash-first\n-->\n")
    assert folders.missing_repos(plan, repos) == ["c-service@dev"]


def test_missing_repos_old_plan(tmp_path):
    repos = tmp_path / "repos"
    repos.mkdir()
    plan = "### R-01 x\nRepos: ledger-service, profiles-service\n"
    assert folders.missing_repos(plan, repos) == ["ledger-service", "profiles-service"]


def test_missing_repos_without_repos_txt(tmp_path):
    assert folders.missing_repos("<!-- qa-plan\nrepos: x-svc\n-->\n", tmp_path / "repos") == ["x-svc"]


def test_no_code_checks_no_repos(tmp_path):
    assert folders.missing_repos("# plan without code checks\n", tmp_path) == []

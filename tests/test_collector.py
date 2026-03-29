# tests/test_collector.py
import os
import subprocess
from pathlib import Path
from repo_analyser.collector import collect_commits, build_repo_context

def _init_test_repo(tmp_path: Path) -> Path:
    """Create a small git repo with 2 commits."""
    repo_dir = tmp_path / "test_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo_dir, check=True, capture_output=True)
    # Commit 1
    (repo_dir / "hello.py").write_text("print('hello')\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "first commit"], cwd=repo_dir, check=True, capture_output=True)
    # Commit 2
    (repo_dir / "world.py").write_text("print('world')\n")
    (repo_dir / "hello.py").write_text("print('hello world')\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "second commit"], cwd=repo_dir, check=True, capture_output=True)
    return repo_dir

def test_collect_commits(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    commits = collect_commits(repo_dir)
    assert len(commits) == 2
    # Most recent first
    assert commits[0].message == "second commit"
    assert commits[1].message == "first commit"
    # Second commit should have 2 file changes
    assert len(commits[0].files_changed) == 2
    # Initial commit: file should be "added"
    initial = commits[1]
    assert len(initial.files_changed) == 1
    assert initial.files_changed[0].change_type == "added"
    assert initial.files_changed[0].path == "hello.py"
    # Second commit: hello.py modified, world.py added
    changes = {fc.path: fc.change_type for fc in commits[0].files_changed}
    assert changes["hello.py"] == "modified"
    assert changes["world.py"] == "added"

def test_build_repo_context(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    ctx = build_repo_context(repo_dir)
    assert ctx.repo_name == "test_repo"
    assert ctx.org is None  # no remote
    assert "hello.py" in ctx.file_tree
    assert "world.py" in ctx.file_tree

def test_build_repo_context_with_overrides(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    ctx = build_repo_context(repo_dir, org="my-org", repo="my-repo")
    assert ctx.org == "my-org"
    assert ctx.repo_name == "my-repo"

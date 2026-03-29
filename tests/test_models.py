# tests/test_models.py
from datetime import datetime, timezone
from pathlib import Path
from repo_analyser.models import FileChange, CommitRecord, RepoContext, ReportEnvelope

def test_file_change_basic():
    fc = FileChange(path="src/main.py", insertions=10, deletions=3, change_type="modified")
    assert fc.path == "src/main.py"
    assert fc.old_path is None

def test_file_change_rename():
    fc = FileChange(path="new.py", old_path="old.py", insertions=0, deletions=0, change_type="renamed")
    assert fc.old_path == "old.py"

def test_commit_record():
    cr = CommitRecord(
        sha="abc123",
        author_name="Test",
        author_email="test@example.com",
        timestamp=datetime(2025, 1, 1, tzinfo=timezone.utc),
        message="init",
        files_changed=[],
    )
    assert cr.sha == "abc123"

def test_repo_context():
    ctx = RepoContext(
        repo_name="myrepo",
        org="myorg",
        remote_url="https://github.com/myorg/myrepo",
        default_branch="main",
        local_path=Path("/tmp/myrepo"),
        file_tree=["src/main.py"],
    )
    assert ctx.org == "myorg"

def test_report_envelope_serializes():
    env = ReportEnvelope(
        repo="myrepo",
        org="myorg",
        generated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        report_name="test",
        data={"key": "value"},
    )
    d = env.model_dump()
    assert d["report_name"] == "test"
    json_str = env.model_dump_json()
    assert "myrepo" in json_str

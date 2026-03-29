import subprocess
from pathlib import Path
import pytest
from repo_analyser.analyser import Analyser

def _init_test_repo(tmp_path: Path) -> Path:
    repo_dir = tmp_path / "test_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "hello.py").write_text("print('hello')\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo_dir, check=True, capture_output=True)
    return repo_dir

@pytest.mark.skip(reason="requires reports registered in Task 3")
@pytest.mark.asyncio
async def test_analyse_returns_all_reports(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    analyser = Analyser()
    results = await analyser.analyse(repo_dir)
    assert len(results) > 0
    for r in results:
        assert r.repo == "test_repo"
        assert r.report_name
        assert r.data is not None

@pytest.mark.skip(reason="requires reports registered in Task 3")
@pytest.mark.asyncio
async def test_analyse_filter_reports(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    analyser = Analyser()
    results = await analyser.analyse(repo_dir, reports=["raw_commits"])
    assert len(results) == 1
    assert results[0].report_name == "raw_commits"

@pytest.mark.asyncio
async def test_analyse_with_org_repo_override(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    analyser = Analyser()
    results = await analyser.analyse(repo_dir, org="custom-org", repo="custom-repo")
    for r in results:
        assert r.repo == "custom-repo"
        assert r.org == "custom-org"

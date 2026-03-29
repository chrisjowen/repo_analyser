import pytest
from repo_analyser.analyser import Analyser


@pytest.mark.skip(reason="requires reports registered in Task 3")
async def test_analyse_returns_all_reports(single_commit_repo):
    analyser = Analyser()
    results = await analyser.analyse(single_commit_repo)
    assert len(results) > 0
    for r in results:
        assert r.repo == "test_repo"
        assert r.report_name
        assert r.data is not None


@pytest.mark.skip(reason="requires reports registered in Task 3")
async def test_analyse_filter_reports(single_commit_repo):
    analyser = Analyser()
    results = await analyser.analyse(single_commit_repo, reports=["raw_commits"])
    assert len(results) == 1
    assert results[0].report_name == "raw_commits"


async def test_analyse_with_org_repo_override(single_commit_repo):
    analyser = Analyser()
    results = await analyser.analyse(single_commit_repo, org="custom-org", repo="custom-repo")
    for r in results:
        assert r.repo == "custom-repo"
        assert r.org == "custom-org"

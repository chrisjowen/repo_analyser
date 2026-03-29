from __future__ import annotations
import asyncio
import pytest
from git import Repo, Actor
from pathlib import Path
from repo_analyser.analyser import Analyser
from repo_analyser.reports import REPORTS

ALL_REPORT_NAMES = set(REPORTS.keys())


@pytest.fixture
def full_pipeline_repo(tmp_path):
    repo_dir = tmp_path / "acme_project"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    alice = Actor("Alice", "alice@example.com")
    bob = Actor("Bob", "bob@example.com")

    def commit(files: dict[str, str], message: str, actor: Actor) -> None:
        for rel_path, content in files.items():
            full = repo_dir / rel_path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content)
        repo.index.add(list(files.keys()))
        repo.index.commit(message, author=actor, committer=actor)

    commit(
        {
            "src/app.py": "def run(): pass\n",
            "src/utils.py": "def helper(): return 1\n",
            "docs/guide.md": "# Guide\n\nUsage info.\n",
            "tests/test_app.py": "def test_run(): pass\n",
            "README.md": "# Acme Project\n",
        },
        "initial commit",
        alice,
    )
    commit(
        {
            "src/app.py": "def run():\n    return helper()\n",
            "src/utils.py": "def helper():\n    return 42\n",
        },
        "refactor app and utils",
        alice,
    )
    commit(
        {
            "src/app.py": "def run():\n    return helper()\n\ndef stop(): pass\n",
            "docs/guide.md": "# Guide\n\nUsage info.\n\n## Advanced\n",
        },
        "add stop and expand docs",
        bob,
    )

    return repo_dir


def test_full_pipeline_returns_all_seven_reports(full_pipeline_repo):
    results = asyncio.run(Analyser().analyse(full_pipeline_repo))

    assert len(results) == 7
    returned_names = {r.report_name for r in results}
    assert returned_names == ALL_REPORT_NAMES


def test_full_pipeline_envelope_repo_name(full_pipeline_repo):
    results = asyncio.run(Analyser().analyse(full_pipeline_repo))

    for envelope in results:
        assert envelope.repo == "acme_project"


def test_full_pipeline_envelope_data_not_none(full_pipeline_repo):
    results = asyncio.run(Analyser().analyse(full_pipeline_repo))

    for envelope in results:
        assert envelope.data is not None


def test_full_pipeline_using_multi_author_fixture(multi_author_repo):
    results = asyncio.run(Analyser().analyse(multi_author_repo))

    assert len(results) == 7
    for envelope in results:
        assert envelope.repo == "test_repo"
        assert envelope.data is not None


def test_org_repo_override_end_to_end(full_pipeline_repo):
    results = asyncio.run(Analyser().analyse(
        full_pipeline_repo,
        org="my-org",
        repo="my-repo",
    ))

    assert len(results) == 7
    for envelope in results:
        assert envelope.repo == "my-repo"
        assert envelope.org == "my-org"


def test_report_filtering_end_to_end(full_pipeline_repo):
    wanted = ["raw_commits", "commit_activity", "languages"]
    results = asyncio.run(Analyser().analyse(full_pipeline_repo, reports=wanted))

    assert len(results) == len(wanted)
    returned_names = {r.report_name for r in results}
    assert returned_names == set(wanted)


def test_single_report_filter_returns_one_envelope(full_pipeline_repo):
    results = asyncio.run(Analyser().analyse(full_pipeline_repo, reports=["hotspots"]))

    assert len(results) == 1
    assert results[0].report_name == "hotspots"
    assert results[0].data is not None

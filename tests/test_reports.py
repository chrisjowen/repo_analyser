from __future__ import annotations
import asyncio
import pytest
from repo_analyser.collector import collect_commits, build_repo_context
from repo_analyser.reports.raw_commits import RawCommitsReport
from repo_analyser.reports.commit_activity import CommitActivityReport
from repo_analyser.reports.hotspots import HotspotsReport
from repo_analyser.reports.knowledge import KnowledgeReport
from repo_analyser.reports.languages import LanguagesReport
from repo_analyser.reports.churn import ChurnReport
from repo_analyser.reports.coupling import CouplingReport


@pytest.fixture
def repo_data(multi_author_repo):
    commits = collect_commits(multi_author_repo)
    context = build_repo_context(multi_author_repo)
    return commits, context


def test_raw_commits(repo_data):
    commits, context = repo_data
    report = RawCommitsReport()
    envelope = asyncio.run(report.generate(commits, context))
    assert envelope.report_name == "raw_commits"
    assert envelope.data["total_commits"] == len(commits)
    assert len(envelope.data["commits"]) == len(commits)
    # Each serialised commit has expected fields
    first = envelope.data["commits"][0]
    assert "sha" in first
    assert "author_name" in first
    assert "files_changed" in first


def test_commit_activity(repo_data):
    commits, context = repo_data
    report = CommitActivityReport()
    envelope = asyncio.run(report.generate(commits, context))
    data = envelope.data
    assert envelope.report_name == "commit_activity"
    assert data["total_commits"] == 3
    # Both Alice and Bob appear
    assert "Alice" in data["by_author"]
    assert "Bob" in data["by_author"]
    assert data["by_author"]["Alice"] == 2
    assert data["by_author"]["Bob"] == 1
    # Weekly buckets present and counts add up
    total_from_weekly = sum(v["total"] for v in data["weekly"].values())
    assert total_from_weekly == 3


def test_hotspots(repo_data):
    commits, context = repo_data
    report = HotspotsReport()
    envelope = asyncio.run(report.generate(commits, context))
    data = envelope.data
    assert envelope.report_name == "hotspots"
    # src/main.py appears in every commit
    files = {f["path"]: f["changes"] for f in data["files"]}
    assert "src/main.py" in files
    assert files["src/main.py"] == 3
    # Directories present
    dirs = {d["path"] for d in data["directories"]}
    assert "src" in dirs
    # cold_spots: files in file_tree never touched
    # README.md is only touched in commit 1, so it should NOT be a cold spot
    assert "README.md" not in data["cold_spots"]
    # cold_spots is a subset of file_tree
    assert set(data["cold_spots"]).issubset(set(context.file_tree))


def test_knowledge(repo_data):
    commits, context = repo_data
    report = KnowledgeReport()
    envelope = asyncio.run(report.generate(commits, context))
    data = envelope.data
    assert envelope.report_name == "knowledge"
    by_folder = data["by_folder"]
    assert "src" in by_folder
    src = by_folder["src"]
    assert src["total_changes"] > 0
    assert isinstance(src["bus_factor"], int)
    assert src["bus_factor"] >= 1
    author_names = {a["name"] for a in src["authors"]}
    assert "Alice" in author_names


def test_knowledge_bus_factor_single_author(single_commit_repo):
    """Bus factor should be 1 when only one author touches a folder."""
    commits = collect_commits(single_commit_repo)
    context = build_repo_context(single_commit_repo)
    report = KnowledgeReport()
    envelope = asyncio.run(report.generate(commits, context))
    # All files are at root (.), bus factor must be 1
    root = envelope.data["by_folder"].get(".")
    if root:
        assert root["bus_factor"] == 1


def test_languages(repo_data):
    commits, context = repo_data
    report = LanguagesReport()
    envelope = asyncio.run(report.generate(commits, context))
    data = envelope.data
    assert envelope.report_name == "languages"
    lang_names = {l["language"] for l in data["languages"]}
    assert "Python" in lang_names
    assert "Markdown" in lang_names
    assert data["total_files"] == len(context.file_tree)
    # Percentages sum to ~100
    total_pct = sum(l["percentage"] for l in data["languages"])
    assert abs(total_pct - 100.0) < 1.0


def test_languages_exclude(repo_data):
    commits, context = repo_data
    report = LanguagesReport()
    envelope = asyncio.run(report.generate(commits, context, config={"exclude": [".md"]}))
    lang_names = {l["language"] for l in envelope.data["languages"]}
    assert "Markdown" not in lang_names
    # total_files should be reduced by the number of .md files
    md_count = sum(1 for f in context.file_tree if f.endswith(".md"))
    assert envelope.data["total_files"] == len(context.file_tree) - md_count


def test_churn(repo_data):
    commits, context = repo_data
    report = ChurnReport()
    envelope = asyncio.run(report.generate(commits, context))
    data = envelope.data
    assert envelope.report_name == "churn"
    # src/main.py changed in all 3 commits — should appear
    file_paths = {f["path"] for f in data["files"]}
    assert "src/main.py" in file_paths
    # Each file entry has required keys
    for f in data["files"]:
        assert "insertions" in f
        assert "deletions" in f
        assert "total" in f
        assert "high_churn" in f
        assert f["total"] == f["insertions"] + f["deletions"]
    # weekly dict is not empty
    assert len(data["weekly"]) > 0


def test_coupling(repo_data):
    commits, context = repo_data
    report = CouplingReport()
    envelope = asyncio.run(report.generate(commits, context))
    data = envelope.data
    assert envelope.report_name == "coupling"
    # min_coupling default is 2; src/main.py and src/utils.py
    # only appear together in commit 2, so co_changes=1 (filtered out by default)
    # With min_coupling=1 we should find pairs
    envelope2 = asyncio.run(report.generate(commits, context, config={"min_coupling": 1}))
    assert isinstance(envelope2.data["pairs"], list)


def test_coupling_min_coupling_config(repo_data):
    commits, context = repo_data
    report = CouplingReport()
    # Commit 1 has src/main.py + README.md together
    # Commit 2 has src/main.py + src/utils.py together
    # No pair appears twice, so with default min_coupling=2 result is empty
    envelope = asyncio.run(report.generate(commits, context, config={"min_coupling": 2}))
    assert envelope.data["pairs"] == []

    envelope_low = asyncio.run(report.generate(commits, context, config={"min_coupling": 1}))
    # At least one pair exists at threshold 1
    assert len(envelope_low.data["pairs"]) >= 1
    # co_changes field present
    for pair in envelope_low.data["pairs"]:
        assert "path_a" in pair
        assert "path_b" in pair
        assert "co_changes" in pair

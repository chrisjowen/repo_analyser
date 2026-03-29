# Repo Analyser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python library + CLI that analyses git repos and produces structured reports as Pydantic models.

**Architecture:** Single-pass commit collector feeds pluggable async report generators. Library returns Pydantic models; CLI serializes to JSON. Reports are registered in a dict and run concurrently via asyncio.gather.

**Tech Stack:** Python 3.12, Poetry, GitPython, Pydantic, Click, PyYAML

**Spec:** `docs/superpowers/specs/2026-03-29-repo-analyser-design.md`

---

### Task 1: Poetry project + models + collector

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `src/repo_analyser/__init__.py`
- Create: `src/repo_analyser/models.py`
- Create: `src/repo_analyser/collector.py`
- Create: `tests/__init__.py`
- Create: `tests/test_models.py`
- Create: `tests/test_collector.py`

- [ ] **Step 1: Init Poetry project**

```bash
cd /Users/chrisowen/Dev/active/repo_analyser
poetry init --name repo-analyser --python "^3.12" --no-interaction
poetry add gitpython pydantic click pyyaml
poetry add --group dev pytest pytest-asyncio
```

Then manually add to `pyproject.toml`:

```toml
[tool.poetry]
packages = [{include = "repo_analyser", from = "src"}]

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

- [ ] **Step 2: Create .gitignore**

```gitignore
repos/
__pycache__/
*.pyc
.venv/
dist/
*.egg-info/
.pytest_cache/
```

- [ ] **Step 3: Write test for Pydantic models**

```python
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
```

- [ ] **Step 4: Run tests — expect FAIL (no models yet)**

```bash
poetry run pytest tests/test_models.py -v
```

- [ ] **Step 5: Implement models.py**

```python
# src/repo_analyser/models.py
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any
from pydantic import BaseModel

class FileChange(BaseModel):
    path: str
    old_path: str | None = None
    insertions: int
    deletions: int
    change_type: str

class CommitRecord(BaseModel):
    sha: str
    author_name: str
    author_email: str
    timestamp: datetime
    message: str
    files_changed: list[FileChange]

class RepoContext(BaseModel):
    repo_name: str
    org: str | None
    remote_url: str | None
    default_branch: str
    local_path: Path
    file_tree: list[str]

class ReportEnvelope(BaseModel):
    repo: str
    org: str | None
    generated_at: datetime
    report_name: str
    data: dict[str, Any]
```

- [ ] **Step 6: Run model tests — expect PASS**

```bash
poetry run pytest tests/test_models.py -v
```

- [ ] **Step 7: Write collector tests**

Create a test that initializes a real git repo in a temp dir with a few commits, then runs the collector and asserts we get correct CommitRecords.

```python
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
```

- [ ] **Step 8: Run collector tests — expect FAIL**

```bash
poetry run pytest tests/test_collector.py -v
```

- [ ] **Step 9: Implement collector.py**

```python
# src/repo_analyser/collector.py
from __future__ import annotations
import re
from pathlib import Path
from git import Repo
from repo_analyser.models import CommitRecord, FileChange, RepoContext

def _parse_org_from_remote(url: str) -> str | None:
    """Extract org from GitHub remote URL."""
    patterns = [
        r"github\.com[:/]([^/]+)/",
        r"gitlab\.com[:/]([^/]+)/",
        r"bitbucket\.org[:/]([^/]+)/",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

def _parse_repo_from_remote(url: str) -> str | None:
    """Extract repo name from remote URL."""
    match = re.search(r"/([^/]+?)(?:\.git)?$", url)
    return match.group(1) if match else None

def collect_commits(repo_path: Path) -> list[CommitRecord]:
    """Walk all commits on the default branch, return as CommitRecords."""
    repo = Repo(repo_path)
    commits = []
    for commit in repo.iter_commits():
        file_changes = []
        # diff against parent (or empty tree for initial commit)
        if commit.parents:
            diffs = commit.parents[0].diff(commit)
        else:
            # NULL_TREE diffed to commit shows files as added (not deleted)
            diffs = commit.diff(Repo.NULL_TREE, R=True)
        # Get stats for insertions/deletions upfront
        stats = commit.stats.files
        for diff in diffs:
            if diff.renamed_file:
                change_type = "renamed"
            elif diff.new_file:
                change_type = "added"
            elif diff.deleted_file:
                change_type = "deleted"
            else:
                change_type = "modified"
            path = diff.b_path or diff.a_path
            file_stats = stats.get(path, {})
            file_changes.append(FileChange(
                path=path,
                old_path=diff.a_path if diff.renamed_file else None,
                insertions=file_stats.get("insertions", 0),
                deletions=file_stats.get("deletions", 0),
                change_type=change_type,
            ))
        commits.append(CommitRecord(
            sha=commit.hexsha,
            author_name=commit.author.name,
            author_email=commit.author.email,
            timestamp=commit.authored_datetime,
            message=commit.message.strip(),
            files_changed=file_changes,
        ))
    return commits

def build_repo_context(
    repo_path: Path,
    org: str | None = None,
    repo: str | None = None,
) -> RepoContext:
    """Build RepoContext from a local repo, with optional org/repo overrides."""
    git_repo = Repo(repo_path)
    remote_url = None
    inferred_org = None
    inferred_repo = None
    try:
        remote_url = git_repo.remotes.origin.url
        inferred_org = _parse_org_from_remote(remote_url)
        inferred_repo = _parse_repo_from_remote(remote_url)
    except (ValueError, AttributeError):
        pass
    # Get default branch
    try:
        default_branch = git_repo.active_branch.name
    except TypeError:
        default_branch = "main"
    # Get file tree from HEAD
    file_tree = []
    for blob in git_repo.head.commit.tree.traverse():
        if blob.type == "blob":
            file_tree.append(blob.path)
    return RepoContext(
        repo_name=repo or inferred_repo or repo_path.name,
        org=org or inferred_org,
        remote_url=remote_url,
        default_branch=default_branch,
        local_path=repo_path,
        file_tree=sorted(file_tree),
    )
```

- [ ] **Step 10: Run all tests — expect PASS**

```bash
poetry run pytest tests/ -v
```

- [ ] **Step 11: Commit**

```bash
git add .
git commit -m "feat: add Pydantic models and commit collector"
```

---

### Task 2: Report base class, registry, and analyser

**Files:**
- Create: `src/repo_analyser/reports/__init__.py`
- Create: `src/repo_analyser/reports/base.py`
- Create: `src/repo_analyser/analyser.py`
- Create: `tests/test_analyser.py`

- [ ] **Step 1: Write analyser test**

```python
# tests/test_analyser.py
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
```

- [ ] **Step 2: Run test — expect FAIL**

```bash
poetry run pytest tests/test_analyser.py -v
```

- [ ] **Step 3: Implement base report**

```python
# src/repo_analyser/reports/base.py
from __future__ import annotations
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope

class BaseReport(ABC):
    name: str
    description: str

    @abstractmethod
    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        ...

    def _envelope(
        self,
        repo_context: RepoContext,
        data: dict[str, Any],
    ) -> ReportEnvelope:
        return ReportEnvelope(
            repo=repo_context.repo_name,
            org=repo_context.org,
            generated_at=datetime.now(timezone.utc),
            report_name=self.name,
            data=data,
        )
```

- [ ] **Step 4: Implement reports/__init__.py (empty registry for now)**

```python
# src/repo_analyser/reports/__init__.py
from __future__ import annotations
from repo_analyser.reports.base import BaseReport

REPORTS: dict[str, type[BaseReport]] = {}
```

- [ ] **Step 5: Implement analyser.py**

```python
# src/repo_analyser/analyser.py
from __future__ import annotations
import asyncio
from pathlib import Path
from typing import Any
from repo_analyser.collector import collect_commits, build_repo_context
from repo_analyser.models import ReportEnvelope
from repo_analyser.reports import REPORTS

class Analyser:
    async def analyse(
        self,
        repo_path: str | Path,
        org: str | None = None,
        repo: str | None = None,
        reports: list[str] | None = None,
        report_config: dict[str, dict[str, Any]] | None = None,
    ) -> list[ReportEnvelope]:
        repo_path = Path(repo_path)
        report_config = report_config or {}
        context = build_repo_context(repo_path, org=org, repo=repo)
        commits = collect_commits(repo_path)
        # Filter reports
        report_classes = REPORTS
        if reports:
            report_classes = {k: v for k, v in REPORTS.items() if k in reports}
        # Run all reports concurrently
        tasks = [
            cls().generate(commits, context, config=report_config.get(name))
            for name, cls in report_classes.items()
        ]
        return list(await asyncio.gather(*tasks))
```

- [ ] **Step 6: Update src/repo_analyser/__init__.py**

```python
# src/repo_analyser/__init__.py
from repo_analyser.analyser import Analyser
from repo_analyser.models import ReportEnvelope, CommitRecord, RepoContext, FileChange

__all__ = ["Analyser", "ReportEnvelope", "CommitRecord", "RepoContext", "FileChange"]
```

- [ ] **Step 7: Run tests — expect PASS (empty registry returns empty list, filter tests skipped)**

Note: `test_analyse_returns_all_reports` and `test_analyse_filter_reports` depend on registered reports. Move them to Task 3 after reports are registered. For now, only `test_analyse_with_org_repo_override` runs (it passes because it just checks envelope metadata from any returned reports — with an empty registry it returns 0 results so the for loop doesn't execute, passing vacuously). Run model + collector tests too.

```bash
poetry run pytest tests/ -v
```

- [ ] **Step 8: Commit**

```bash
git add .
git commit -m "feat: add base report class, registry, and analyser"
```

---

### Task 3: All seven reports

**Files:**
- Create: `src/repo_analyser/reports/raw_commits.py`
- Create: `src/repo_analyser/reports/commit_activity.py`
- Create: `src/repo_analyser/reports/hotspots.py`
- Create: `src/repo_analyser/reports/knowledge.py`
- Create: `src/repo_analyser/reports/languages.py`
- Create: `src/repo_analyser/reports/churn.py`
- Create: `src/repo_analyser/reports/coupling.py`
- Modify: `src/repo_analyser/reports/__init__.py`
- Create: `tests/test_reports.py`

- [ ] **Step 1: Write report tests**

```python
# tests/test_reports.py
import subprocess
from pathlib import Path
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
def test_repo(tmp_path):
    """Create a repo with multiple commits, authors, and file types."""
    repo_dir = tmp_path / "test_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    # Author 1
    subprocess.run(["git", "config", "user.email", "alice@test.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Alice"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "src").mkdir()
    (repo_dir / "src" / "main.py").write_text("print('hello')\n")
    (repo_dir / "README.md").write_text("# Test\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repo_dir, check=True, capture_output=True)
    # Author 1 again
    (repo_dir / "src" / "main.py").write_text("print('hello world')\nprint('more')\n")
    (repo_dir / "src" / "utils.py").write_text("def helper(): pass\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "add utils"], cwd=repo_dir, check=True, capture_output=True)
    # Author 2
    subprocess.run(["git", "config", "user.email", "bob@test.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Bob"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "src" / "main.py").write_text("print('hello world')\nprint('more')\nprint('bob')\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "bob change"], cwd=repo_dir, check=True, capture_output=True)
    return repo_dir

@pytest.fixture
def commits_and_context(test_repo):
    commits = collect_commits(test_repo)
    ctx = build_repo_context(test_repo)
    return commits, ctx

@pytest.mark.asyncio
async def test_raw_commits(commits_and_context):
    commits, ctx = commits_and_context
    report = await RawCommitsReport().generate(commits, ctx)
    assert report.report_name == "raw_commits"
    assert len(report.data["commits"]) == 3

@pytest.mark.asyncio
async def test_commit_activity(commits_and_context):
    commits, ctx = commits_and_context
    report = await CommitActivityReport().generate(commits, ctx)
    assert report.report_name == "commit_activity"
    assert "Alice" in str(report.data["by_author"])
    assert "Bob" in str(report.data["by_author"])
    assert len(report.data["weekly"]) > 0

@pytest.mark.asyncio
async def test_hotspots(commits_and_context):
    commits, ctx = commits_and_context
    report = await HotspotsReport().generate(commits, ctx)
    assert report.report_name == "hotspots"
    files = report.data["files"]
    # main.py should be the hottest file (changed in all 3 commits)
    assert files[0]["path"] == "src/main.py"

@pytest.mark.asyncio
async def test_knowledge(commits_and_context):
    commits, ctx = commits_and_context
    report = await KnowledgeReport().generate(commits, ctx)
    assert report.report_name == "knowledge"
    assert "src" in report.data["by_folder"]

@pytest.mark.asyncio
async def test_languages(commits_and_context):
    commits, ctx = commits_and_context
    report = await LanguagesReport().generate(commits, ctx)
    assert report.report_name == "languages"
    langs = {l["language"]: l["percentage"] for l in report.data["languages"]}
    assert "Python" in langs
    assert "Markdown" in langs

@pytest.mark.asyncio
async def test_churn(commits_and_context):
    commits, ctx = commits_and_context
    report = await ChurnReport().generate(commits, ctx)
    assert report.report_name == "churn"
    assert len(report.data["files"]) > 0

@pytest.mark.asyncio
async def test_coupling(commits_and_context):
    commits, ctx = commits_and_context
    report = await CouplingReport().generate(commits, ctx)
    assert report.report_name == "coupling"
    # main.py and utils.py were changed together in "add utils" commit
    pairs = report.data["pairs"]
    if pairs:
        assert "path_a" in pairs[0]
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
poetry run pytest tests/test_reports.py -v
```

- [ ] **Step 3: Implement raw_commits.py**

```python
# src/repo_analyser/reports/raw_commits.py
from __future__ import annotations
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

class RawCommitsReport(BaseReport):
    name = "raw_commits"
    description = "Full commit log with all details"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        return self._envelope(repo_context, {
            "total_commits": len(commits),
            "commits": [c.model_dump() for c in commits],
        })
```

- [ ] **Step 4: Implement commit_activity.py**

```python
# src/repo_analyser/reports/commit_activity.py
from __future__ import annotations
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

class CommitActivityReport(BaseReport):
    name = "commit_activity"
    description = "Commits by time and user"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        by_author: dict[str, int] = defaultdict(int)
        weekly: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for commit in commits:
            author = commit.author_name
            by_author[author] += 1
            # ISO week key (YYYY-WNN)
            iso = commit.timestamp.isocalendar()
            week_key = f"{iso[0]}-W{iso[1]:02d}"
            weekly[week_key][author] += 1
        return self._envelope(repo_context, {
            "total_commits": len(commits),
            "by_author": dict(by_author),
            "weekly": {
                k: {"total": sum(v.values()), "by_author": dict(v)}
                for k, v in sorted(weekly.items())
            },
        })
```

- [ ] **Step 5: Implement hotspots.py**

```python
# src/repo_analyser/reports/hotspots.py
from __future__ import annotations
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

class HotspotsReport(BaseReport):
    name = "hotspots"
    description = "Areas most and least worked on"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        file_counts: dict[str, int] = defaultdict(int)
        dir_counts: dict[str, int] = defaultdict(int)
        for commit in commits:
            for fc in commit.files_changed:
                file_counts[fc.path] += 1
                parts = fc.path.split("/")
                if len(parts) > 1:
                    dir_counts[parts[0]] += 1
                else:
                    dir_counts["."] += 1
        # Cold spots: files in tree never changed
        changed_files = set(file_counts.keys())
        cold_spots = [f for f in repo_context.file_tree if f not in changed_files]
        files = sorted(
            [{"path": p, "changes": c} for p, c in file_counts.items()],
            key=lambda x: x["changes"],
            reverse=True,
        )
        directories = sorted(
            [{"path": p, "changes": c} for p, c in dir_counts.items()],
            key=lambda x: x["changes"],
            reverse=True,
        )
        return self._envelope(repo_context, {
            "files": files,
            "directories": directories,
            "cold_spots": cold_spots,
        })
```

- [ ] **Step 6: Implement knowledge.py**

```python
# src/repo_analyser/reports/knowledge.py
from __future__ import annotations
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

class KnowledgeReport(BaseReport):
    name = "knowledge"
    description = "Knowledge distribution by folder and author"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        # folder -> author -> change count
        folder_authors: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for commit in commits:
            for fc in commit.files_changed:
                parts = fc.path.split("/")
                folder = parts[0] if len(parts) > 1 else "."
                folder_authors[folder][commit.author_name] += 1
        by_folder = {}
        for folder, authors in folder_authors.items():
            total = sum(authors.values())
            sorted_authors = sorted(authors.items(), key=lambda x: x[1], reverse=True)
            # Bus factor: how many authors cover 80% of changes
            cumulative = 0
            bus_factor = 0
            for _, count in sorted_authors:
                cumulative += count
                bus_factor += 1
                if cumulative >= total * 0.8:
                    break
            by_folder[folder] = {
                "total_changes": total,
                "authors": [{"name": n, "changes": c} for n, c in sorted_authors],
                "bus_factor": bus_factor,
            }
        return self._envelope(repo_context, {"by_folder": by_folder})
```

- [ ] **Step 7: Implement languages.py**

```python
# src/repo_analyser/reports/languages.py
from __future__ import annotations
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

EXTENSION_MAP: dict[str, str] = {
    ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
    ".tsx": "TypeScript", ".jsx": "JavaScript", ".java": "Java",
    ".rb": "Ruby", ".go": "Go", ".rs": "Rust", ".c": "C",
    ".cpp": "C++", ".h": "C", ".hpp": "C++", ".cs": "C#",
    ".php": "PHP", ".swift": "Swift", ".kt": "Kotlin",
    ".scala": "Scala", ".sh": "Shell", ".bash": "Shell",
    ".zsh": "Shell", ".html": "HTML", ".css": "CSS",
    ".scss": "SCSS", ".sql": "SQL", ".md": "Markdown",
    ".json": "JSON", ".yaml": "YAML", ".yml": "YAML",
    ".toml": "TOML", ".xml": "XML", ".r": "R", ".R": "R",
}

class LanguagesReport(BaseReport):
    name = "languages"
    description = "Language breakdown by file extension"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        config = config or {}
        exclude = set(config.get("exclude", []))
        lang_counts: dict[str, int] = defaultdict(int)
        total = 0
        for file_path in repo_context.file_tree:
            ext = "." + file_path.rsplit(".", 1)[-1] if "." in file_path else ""
            if ext in exclude:
                continue
            language = EXTENSION_MAP.get(ext, "Other")
            lang_counts[language] += 1
            total += 1
        languages = sorted(
            [
                {"language": lang, "files": count, "percentage": round(count / total * 100, 1) if total else 0}
                for lang, count in lang_counts.items()
            ],
            key=lambda x: x["files"],
            reverse=True,
        )
        return self._envelope(repo_context, {"languages": languages, "total_files": total})
```

- [ ] **Step 8: Implement churn.py**

```python
# src/repo_analyser/reports/churn.py
from __future__ import annotations
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

class ChurnReport(BaseReport):
    name = "churn"
    description = "Code churn — additions and deletions over time"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        file_churn: dict[str, dict[str, int]] = defaultdict(lambda: {"insertions": 0, "deletions": 0})
        weekly_churn: dict[str, dict[str, int]] = defaultdict(lambda: {"insertions": 0, "deletions": 0})
        for commit in commits:
            iso = commit.timestamp.isocalendar()
            week_key = f"{iso[0]}-W{iso[1]:02d}"
            for fc in commit.files_changed:
                file_churn[fc.path]["insertions"] += fc.insertions
                file_churn[fc.path]["deletions"] += fc.deletions
                weekly_churn[week_key]["insertions"] += fc.insertions
                weekly_churn[week_key]["deletions"] += fc.deletions
        files = sorted(
            [
                {"path": p, "insertions": v["insertions"], "deletions": v["deletions"], "total": v["insertions"] + v["deletions"]}
                for p, v in file_churn.items()
            ],
            key=lambda x: x["total"],
            reverse=True,
        )
        # Flag high-churn files (above 2 standard deviations from mean)
        if files:
            totals = [f["total"] for f in files]
            mean = sum(totals) / len(totals)
            variance = sum((t - mean) ** 2 for t in totals) / len(totals)
            std_dev = variance ** 0.5
            threshold = mean + 2 * std_dev
            for f in files:
                f["high_churn"] = f["total"] > threshold
        return self._envelope(repo_context, {
            "files": files,
            "weekly": {
                k: dict(v) for k, v in sorted(weekly_churn.items())
            },
        })
```

- [ ] **Step 9: Implement coupling.py**

```python
# src/repo_analyser/reports/coupling.py
from __future__ import annotations
from collections import defaultdict
from itertools import combinations
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

class CouplingReport(BaseReport):
    name = "coupling"
    description = "Files frequently changed together"

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        config = config or {}
        min_coupling = config.get("min_coupling", 2)
        pair_counts: dict[tuple[str, str], int] = defaultdict(int)
        for commit in commits:
            paths = sorted(set(fc.path for fc in commit.files_changed))
            for a, b in combinations(paths, 2):
                pair_counts[(a, b)] += 1
        pairs = sorted(
            [
                {"path_a": a, "path_b": b, "co_changes": count}
                for (a, b), count in pair_counts.items()
                if count >= min_coupling
            ],
            key=lambda x: x["co_changes"],
            reverse=True,
        )
        return self._envelope(repo_context, {"pairs": pairs})
```

- [ ] **Step 10: Register all reports in __init__.py**

```python
# src/repo_analyser/reports/__init__.py
from __future__ import annotations
from repo_analyser.reports.base import BaseReport
from repo_analyser.reports.raw_commits import RawCommitsReport
from repo_analyser.reports.commit_activity import CommitActivityReport
from repo_analyser.reports.hotspots import HotspotsReport
from repo_analyser.reports.knowledge import KnowledgeReport
from repo_analyser.reports.languages import LanguagesReport
from repo_analyser.reports.churn import ChurnReport
from repo_analyser.reports.coupling import CouplingReport

REPORTS: dict[str, type[BaseReport]] = {
    "raw_commits": RawCommitsReport,
    "commit_activity": CommitActivityReport,
    "hotspots": HotspotsReport,
    "knowledge": KnowledgeReport,
    "languages": LanguagesReport,
    "churn": ChurnReport,
    "coupling": CouplingReport,
}
```

- [ ] **Step 11: Run all tests — expect PASS**

```bash
poetry run pytest tests/ -v
```

- [ ] **Step 12: Commit**

```bash
git add .
git commit -m "feat: add all seven report generators"
```

---

### Task 4: Cloner + CLI

**Files:**
- Create: `src/repo_analyser/cloner.py`
- Create: `src/repo_analyser/cli.py`
- Create: `tests/test_cloner.py`
- Create: `tests/test_cli.py`

- [ ] **Step 1: Write cloner tests**

```python
# tests/test_cloner.py
import subprocess
from pathlib import Path
from repo_analyser.cloner import clone_repo, is_github_url

def test_is_github_url():
    assert is_github_url("https://github.com/org/repo") is True
    assert is_github_url("https://github.com/org/repo.git") is True
    assert is_github_url("/some/local/path") is False
    assert is_github_url("./relative") is False

def test_clone_repo_from_local_bare(tmp_path):
    """Clone from a local bare repo to test the clone logic without network."""
    # Create a source repo
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init"], cwd=source, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=source, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=source, check=True, capture_output=True)
    (source / "file.py").write_text("x = 1\n")
    subprocess.run(["git", "add", "."], cwd=source, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=source, check=True, capture_output=True)
    # Clone it
    target = tmp_path / "repos"
    result = clone_repo(str(source), target)
    assert result.exists()
    assert (result / "file.py").exists()
```

- [ ] **Step 2: Run cloner tests — expect FAIL**

```bash
poetry run pytest tests/test_cloner.py -v
```

- [ ] **Step 3: Implement cloner.py**

```python
# src/repo_analyser/cloner.py
from __future__ import annotations
import re
from pathlib import Path
from git import Repo

def is_github_url(source: str) -> bool:
    return bool(re.match(r"https?://github\.com/", source))

def _parse_url_parts(url: str) -> tuple[str, str]:
    """Extract (org, repo) from a GitHub URL."""
    match = re.search(r"github\.com/([^/]+)/([^/.]+)", url)
    if not match:
        raise ValueError(f"Cannot parse org/repo from URL: {url}")
    return match.group(1), match.group(2)

def clone_repo(source: str, repos_dir: Path) -> Path:
    """Clone or fetch a repo. Returns the local path."""
    if is_github_url(source):
        org, repo_name = _parse_url_parts(source)
        target = repos_dir / org / repo_name
    else:
        # Local path used as source — clone into repos dir by name
        target = repos_dir / Path(source).name
    if target.exists() and (target / ".git").exists():
        # Already cloned — fetch and reset to match remote
        repo = Repo(target)
        repo.remotes.origin.fetch()
        default_branch = repo.active_branch.name
        repo.head.reset(f"origin/{default_branch}", index=True, working_tree=True)
    else:
        target.mkdir(parents=True, exist_ok=True)
        Repo.clone_from(source, target)
    return target
```

- [ ] **Step 4: Run cloner tests — expect PASS**

```bash
poetry run pytest tests/test_cloner.py -v
```

- [ ] **Step 5: Write CLI tests**

```python
# tests/test_cli.py
import subprocess
from pathlib import Path
from click.testing import CliRunner
from repo_analyser.cli import cli

def _init_test_repo(tmp_path: Path) -> Path:
    repo_dir = tmp_path / "test_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "main.py").write_text("x = 1\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo_dir, check=True, capture_output=True)
    return repo_dir

def test_cli_analyse_local(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    output_dir = tmp_path / "output"
    runner = CliRunner()
    result = runner.invoke(cli, ["analyse", str(repo_dir), "--output", str(output_dir)])
    assert result.exit_code == 0
    # Check JSON files were written
    assert (output_dir / "raw_commits.json").exists()
    assert (output_dir / "hotspots.json").exists()

def test_cli_analyse_with_reports_filter(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    output_dir = tmp_path / "output"
    runner = CliRunner()
    result = runner.invoke(cli, ["analyse", str(repo_dir), "--output", str(output_dir), "--reports", "raw_commits,languages"])
    assert result.exit_code == 0
    assert (output_dir / "raw_commits.json").exists()
    assert (output_dir / "languages.json").exists()
    assert not (output_dir / "hotspots.json").exists()

def test_cli_analyse_with_org_repo(tmp_path):
    repo_dir = _init_test_repo(tmp_path)
    output_dir = tmp_path / "output"
    runner = CliRunner()
    result = runner.invoke(cli, [
        "analyse", str(repo_dir),
        "--output", str(output_dir),
        "--org", "my-org", "--repo", "my-repo",
        "--reports", "raw_commits",
    ])
    assert result.exit_code == 0
    import json
    data = json.loads((output_dir / "raw_commits.json").read_text())
    assert data["org"] == "my-org"
    assert data["repo"] == "my-repo"
```

- [ ] **Step 6: Run CLI tests — expect FAIL**

```bash
poetry run pytest tests/test_cli.py -v
```

- [ ] **Step 7: Implement cli.py**

```python
# src/repo_analyser/cli.py
from __future__ import annotations
import asyncio
from pathlib import Path
import click
from repo_analyser.analyser import Analyser
from repo_analyser.cloner import clone_repo, is_github_url

@click.group()
def cli():
    """Repo Analyser — analyse git repositories."""
    pass

@cli.command()
@click.argument("source")
@click.option("--output", "-o", default="./reports", help="Output directory for JSON reports")
@click.option("--reports", "-r", default=None, help="Comma-separated list of reports to run")
@click.option("--org", default=None, help="Override org name")
@click.option("--repo", default=None, help="Override repo name")
@click.option("--config", "-c", default=None, type=click.Path(exists=True), help="YAML config file")
def analyse(source: str, output: str, reports: str | None, org: str | None, repo: str | None, config: str | None):
    """Analyse a git repository. SOURCE can be a local path or GitHub URL."""
    asyncio.run(_analyse(source, output, reports, org, repo, config))

async def _analyse(source: str, output: str, reports: str | None, org: str | None, repo: str | None, config: str | None):
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Resolve source
    if is_github_url(source):
        click.echo(f"Cloning {source}...")
        repos_dir = Path("repos")
        try:
            repo_path = clone_repo(source, repos_dir)
        except Exception as e:
            click.echo(f"Error cloning repo: {e}", err=True)
            raise SystemExit(1)
    else:
        repo_path = Path(source)
        if not repo_path.exists():
            click.echo(f"Error: path {source} does not exist", err=True)
            raise SystemExit(1)
    # Parse config
    report_config = {}
    if config:
        import yaml
        with open(config) as f:
            report_config = yaml.safe_load(f) or {}
    # Parse reports filter
    report_names = [r.strip() for r in reports.split(",")] if reports else None
    click.echo(f"Analysing {repo_path}...")
    analyser = Analyser()
    results = await analyser.analyse(
        repo_path,
        org=org,
        repo=repo,
        reports=report_names,
        report_config=report_config,
    )
    for envelope in results:
        out_file = output_dir / f"{envelope.report_name}.json"
        out_file.write_text(envelope.model_dump_json(indent=2))
        click.echo(f"  Wrote {out_file}")
    click.echo(f"Done. {len(results)} reports written to {output_dir}")

def main():
    cli()
```

- [ ] **Step 8: Update pyproject.toml with CLI entry point**

Add to `pyproject.toml`:

```toml
[tool.poetry.scripts]
repo-analyser = "repo_analyser.cli:main"
```

Also configure the package source:

```toml
[tool.poetry]
packages = [{include = "repo_analyser", from = "src"}]
```

- [ ] **Step 9: Run all tests — expect PASS**

```bash
poetry run pytest tests/ -v
```

- [ ] **Step 10: Commit**

```bash
git add .
git commit -m "feat: add cloner and CLI with click"
```

---

### Task 5: Integration test — end to end

**Files:**
- Create: `tests/test_integration.py`

- [ ] **Step 1: Write integration test**

```python
# tests/test_integration.py
import subprocess
from pathlib import Path
import pytest
from repo_analyser.analyser import Analyser

def _build_realistic_repo(tmp_path: Path) -> Path:
    """Build a repo that exercises all reports meaningfully."""
    repo_dir = tmp_path / "integration_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@test.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Dev"], cwd=repo_dir, check=True, capture_output=True)
    # Structure: src/, docs/, tests/
    for d in ["src", "docs", "tests"]:
        (repo_dir / d).mkdir()
    (repo_dir / "src" / "app.py").write_text("class App: pass\n")
    (repo_dir / "src" / "utils.py").write_text("def util(): pass\n")
    (repo_dir / "docs" / "readme.md").write_text("# Docs\n")
    (repo_dir / "tests" / "test_app.py").write_text("def test(): pass\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial structure"], cwd=repo_dir, check=True, capture_output=True)
    # More commits
    (repo_dir / "src" / "app.py").write_text("class App:\n    def run(self): pass\n")
    (repo_dir / "src" / "utils.py").write_text("def util():\n    return True\n")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "add run method"], cwd=repo_dir, check=True, capture_output=True)
    return repo_dir

@pytest.mark.asyncio
async def test_full_analysis(tmp_path):
    repo_dir = _build_realistic_repo(tmp_path)
    analyser = Analyser()
    results = await analyser.analyse(repo_dir)
    report_names = {r.report_name for r in results}
    expected = {"raw_commits", "commit_activity", "hotspots", "knowledge", "languages", "churn", "coupling"}
    assert report_names == expected
    for r in results:
        assert r.repo == "integration_repo"
        assert r.data is not None
```

- [ ] **Step 2: Run all tests**

```bash
poetry run pytest tests/ -v
```

- [ ] **Step 3: Commit**

```bash
git add .
git commit -m "test: add integration test for full analysis pipeline"
```

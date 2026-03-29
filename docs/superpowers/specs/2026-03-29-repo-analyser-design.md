# Repo Analyser — Design Spec

## Overview

A Python library (with CLI wrapper) that analyses git repositories by walking all commits in a single pass and generating pluggable, async reports. The library returns Pydantic models; the CLI serializes them to JSON files.

## Architecture

### Approach: Single-pass collection, pluggable async report generators

1. **Collector** — walks all commits on the default branch once, produces a list of `CommitRecord` Pydantic models. Also snapshots the current file tree for reports that need it (Languages, Hotspots cold spots).
2. **Report generators** — each takes the commit dataset + repo context + optional config, returns a `ReportEnvelope`
3. **Analyser** — orchestrates: runs the collector, then fans out report generation concurrently via `asyncio.gather`

Reports are async to allow future LLM-powered analysis without changing the interface.

## Project Structure

```
repo_analyser/
├── pyproject.toml
├── .gitignore
├── repos/                      # cloned repos (gitignored)
├── src/
│   └── repo_analyser/
│       ├── __init__.py
│       ├── cli.py              # CLI entry point (click)
│       ├── cloner.py           # clone GitHub URLs to repos/
│       ├── collector.py        # single-pass commit data collection
│       ├── models.py           # Pydantic models
│       ├── reports/
│       │   ├── __init__.py     # report registry
│       │   ├── base.py         # BaseReport ABC
│       │   ├── raw_commits.py
│       │   ├── commit_activity.py
│       │   ├── hotspots.py
│       │   ├── knowledge.py
│       │   ├── languages.py
│       │   ├── churn.py
│       │   └── coupling.py
│       └── analyser.py         # orchestrates collection + reports
```

## Data Models (Pydantic)

### FileChange

```python
class FileChange(BaseModel):
    path: str
    old_path: str | None = None  # populated for renames
    insertions: int
    deletions: int
    change_type: str  # added, modified, deleted, renamed
```

### CommitRecord

```python
class CommitRecord(BaseModel):
    sha: str
    author_name: str
    author_email: str
    timestamp: datetime
    message: str
    files_changed: list[FileChange]
```

### RepoContext

```python
class RepoContext(BaseModel):
    repo_name: str
    org: str | None
    remote_url: str | None
    default_branch: str
    local_path: Path
    file_tree: list[str]  # all file paths in current HEAD tree
```

### ReportEnvelope

```python
class ReportEnvelope(BaseModel):
    repo: str
    org: str | None
    generated_at: datetime  # when the analysis was run
    report_name: str
    data: dict[str, Any]
```

Each report may define its own Pydantic model for the `data` payload internally, then serialize it into the envelope's `data` dict.

## Report Interface

```python
class BaseReport(ABC):
    name: str
    description: str

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        ...
```

- Pure-computation reports return immediately (zero-cost async)
- Future LLM reports can `await` API calls naturally
- Config is optional and report-specific — each report defines what keys it accepts

## Library API

```python
from repo_analyser import Analyser

analyser = Analyser()

# Analyse with all reports
results: list[ReportEnvelope] = await analyser.analyse("/path/to/repo")

# Override org/repo (takes precedence over origin remote inference)
results = await analyser.analyse("/path/to/repo", org="my-org", repo="my-repo")

# Analyse with specific reports and config
results = await analyser.analyse(
    "/path/to/repo",
    reports=["hotspots", "languages"],
    report_config={
        "hotspots": {"min_changes": 5},
        "languages": {"exclude": [".json", ".lock"]},
    },
)
```

The library never writes files. It returns Pydantic models that callers can serialize however they like.

## CLI

Thin wrapper using `click`. Detects GitHub URLs vs local paths.

```bash
# Clone + analyse a GitHub repo
repo-analyser analyse https://github.com/org/repo

# Analyse a local repo
repo-analyser analyse /path/to/repo

# Specific reports only
repo-analyser analyse /path/to/repo --reports hotspots,languages

# Custom output directory (default: ./reports/)
repo-analyser analyse /path/to/repo --output ./my-reports

# Override org/repo
repo-analyser analyse /path/to/repo --org my-org --repo my-repo

# Per-report config via YAML file
repo-analyser analyse /path/to/repo --config config.yaml
```

- `--org` and `--repo` override inference from origin remote
- GitHub URLs are cloned to `repos/` directory (gitignored)
- Each report is written as `{report_name}.json` to the output directory
- `--reports` filters which reports to run (all by default)

## Reports

### 1. Raw Commits (`raw_commits`)
Full commit log — list of all commits with author, message, timestamp, file changes.

### 2. Commit Activity (`commit_activity`)
- Total commits per author
- Weekly buckets (ISO weeks, Mon-Sun, timestamps normalized to UTC) with per-author breakdown
- Overall timeline

### 3. Hotspots (`hotspots`)
- Files ranked by change frequency
- Directories ranked by change frequency
- Cold spots — files in current tree with zero changes (derived from `RepoContext.file_tree`)

### 4. Knowledge Distribution (`knowledge`)
- Per top-level folder: which authors have made the most changes
- Bus factor per folder (how many authors cover 80% of changes)

### 5. Languages (`languages`)
- Inferred from file extensions across the current HEAD tree (via `RepoContext.file_tree`)
- Percentage of files per language (line counting deferred — would require reading file contents)

### 6. Code Churn (`churn`)
- Files ranked by total insertions + deletions
- Churn over time (weekly)
- High-churn files flagged

### 7. File Coupling (`coupling`)
- Pairs of files frequently changed in the same commit
- Ranked by co-change frequency

## Cloner Behaviour

- Accepts GitHub HTTPS URLs (e.g., `https://github.com/org/repo`)
- Clones to `repos/{org}/{repo}` directory
- If the directory already exists, does a `git fetch` + reset instead of re-cloning
- Invalid URLs or network failures raise exceptions — the CLI catches and displays errors
- Private repos are not supported in v1 (no auth mechanism)

## Report Registry

Reports are registered via a dictionary in `reports/__init__.py`:

```python
REPORTS: dict[str, type[BaseReport]] = {
    "raw_commits": RawCommitsReport,
    "commit_activity": CommitActivityReport,
    ...
}
```

The `Analyser` imports this registry. The `--reports` CLI flag and the `reports=` library parameter filter by these keys. New reports are added by creating a module and adding an entry to the registry.

## Limitations

- **Large repos**: All commits are held in memory. For very large repos (100k+ commits), memory usage may be significant. A `--since` date filter can be added later to bound the dataset.
- **CLI overwrites**: Running the same analysis twice to the same output directory overwrites existing report files.

## Key Dependencies

- **Python 3.12**
- **GitPython** — git operations and commit walking
- **Pydantic** — data models and serialization
- **Click** — CLI framework
- **PyYAML** — config file parsing

## Design Decisions

1. **Library-first**: All analysis logic lives in the library. CLI is a thin I/O wrapper.
2. **Pydantic models throughout**: Validation, serialization, and typed data for consumers.
3. **Async report interface**: Supports current pure-computation reports and future LLM-powered reports without interface changes.
4. **Single-pass collection**: One walk over all commits for performance; reports operate on the collected dataset independently.
5. **Pluggable reports with optional config**: Easy to add new report types. Config dict allows per-report customization.
6. **Org/repo resolution**: Use explicit `org`/`repo` params if provided, otherwise infer from origin remote URL, fall back to `None`/directory name.

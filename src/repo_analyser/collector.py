from __future__ import annotations
import re
from pathlib import Path
from git import Repo, NULL_TREE
from repo_analyser.models import CommitRecord, FileChange, RepoContext


def _parse_org_from_remote(url: str) -> str | None:
    """Extract org from a git remote URL (GitHub, GitLab, Bitbucket)."""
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
    """Extract repo name from a git remote URL."""
    match = re.search(r"/([^/]+?)(?:\.git)?$", url)
    return match.group(1) if match else None


def _get_diffs(commit):
    """Get diffs for a commit against its parent (or empty tree for initial)."""
    if commit.parents:
        return commit.parents[0].diff(commit)
    return commit.diff(NULL_TREE)


def _build_file_change(diff, stats: dict) -> FileChange:
    """Convert a single git diff entry into a FileChange model."""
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
    return FileChange(
        path=path,
        old_path=diff.a_path if diff.renamed_file else None,
        insertions=file_stats.get("insertions", 0),
        deletions=file_stats.get("deletions", 0),
        change_type=change_type,
    )


def _get_file_tree(git_repo: Repo) -> list[str]:
    """Get sorted list of all file paths in HEAD."""
    return sorted(
        blob.path
        for blob in git_repo.head.commit.tree.traverse()
        if blob.type == "blob"
    )


def _infer_remote_info(git_repo: Repo) -> tuple[str | None, str | None, str | None]:
    """Return (remote_url, org, repo_name) inferred from origin remote."""
    try:
        url = git_repo.remotes.origin.url
        return url, _parse_org_from_remote(url), _parse_repo_from_remote(url)
    except (ValueError, AttributeError, IndexError):
        return None, None, None


def collect_commits(repo_path: Path) -> list[CommitRecord]:
    """Walk all commits on the default branch, return as CommitRecords."""
    repo = Repo(repo_path)
    commits = []
    for commit in repo.iter_commits():
        diffs = _get_diffs(commit)
        stats = commit.stats.files
        file_changes = [_build_file_change(d, stats) for d in diffs]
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
    remote_url, inferred_org, inferred_repo = _infer_remote_info(git_repo)

    try:
        default_branch = git_repo.active_branch.name
    except TypeError:
        default_branch = "main"

    return RepoContext(
        repo_name=repo or inferred_repo or repo_path.name,
        org=org or inferred_org,
        remote_url=remote_url,
        default_branch=default_branch,
        local_path=repo_path,
        file_tree=_get_file_tree(git_repo),
    )

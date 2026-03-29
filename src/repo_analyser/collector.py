# src/repo_analyser/collector.py
from __future__ import annotations
import re
from pathlib import Path
from git import Repo, NULL_TREE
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
            diffs = commit.diff(NULL_TREE, R=True)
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

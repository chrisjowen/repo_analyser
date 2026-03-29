import re
from pathlib import Path
from git import Repo


def is_github_url(source: str) -> bool:
    return bool(re.match(r"https?://github\.com/", source))


def is_github_shorthand(source: str) -> bool:
    """Matches 'org/repo' pattern (no slashes beyond the single one)."""
    return bool(re.match(r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$", source))


def expand_github_shorthand(source: str) -> str:
    return f"https://github.com/{source}"


def _parse_url_parts(url: str) -> tuple[str, str]:
    match = re.search(r"github\.com/([^/]+)/([^/.]+)", url)
    if not match:
        raise ValueError(f"Cannot parse org/repo from URL: {url}")
    return match.group(1), match.group(2)


def _update_existing_repo(target: Path) -> None:
    repo = Repo(target)
    repo.remotes.origin.fetch()
    default_branch = repo.active_branch.name
    repo.head.reset(f"origin/{default_branch}", index=True, working_tree=True)


def clone_repo(source: str, repos_dir: Path) -> Path:
    if is_github_url(source):
        org, repo_name = _parse_url_parts(source)
        target = repos_dir / org / repo_name
    else:
        target = repos_dir / Path(source).name

    if target.exists() and (target / ".git").exists():
        _update_existing_repo(target)
    else:
        target.mkdir(parents=True, exist_ok=True)
        Repo.clone_from(source, target)
    return target

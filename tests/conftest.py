from pathlib import Path
import pytest
from git import Repo, Actor


ACTOR_ALICE = Actor("Alice", "alice@test.com")
ACTOR_BOB = Actor("Bob", "bob@test.com")
ACTOR_DEFAULT = Actor("Tester", "test@test.com")


def make_repo(tmp_path: Path, name: str = "test_repo") -> tuple[Repo, Path]:
    """Create an empty initialised git repo and return (Repo, path)."""
    repo_dir = tmp_path / name
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    return repo, repo_dir


def add_commit(repo: Repo, files: dict[str, str], message: str, actor: Actor = ACTOR_DEFAULT) -> None:
    """Write files and commit them."""
    repo_dir = Path(repo.working_dir)
    for filepath, content in files.items():
        full_path = repo_dir / filepath
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content)
    repo.index.add(list(files.keys()))
    repo.index.commit(message, author=actor, committer=actor)


@pytest.fixture
def single_commit_repo(tmp_path):
    """Repo with one commit containing hello.py."""
    repo, repo_dir = make_repo(tmp_path)
    add_commit(repo, {"hello.py": "print('hello')\n"}, "first commit")
    return repo_dir


@pytest.fixture
def two_commit_repo(tmp_path):
    """Repo with two commits: hello.py then hello.py modified + world.py added."""
    repo, repo_dir = make_repo(tmp_path)
    add_commit(repo, {"hello.py": "print('hello')\n"}, "first commit")
    add_commit(repo, {
        "world.py": "print('world')\n",
        "hello.py": "print('hello world')\n",
    }, "second commit")
    return repo_dir


@pytest.fixture
def multi_author_repo(tmp_path):
    """Repo with multiple authors, file types, and subdirectories."""
    repo, repo_dir = make_repo(tmp_path)
    add_commit(repo, {
        "src/main.py": "print('hello')\n",
        "README.md": "# Test\n",
    }, "initial", actor=ACTOR_ALICE)
    add_commit(repo, {
        "src/main.py": "print('hello world')\nprint('more')\n",
        "src/utils.py": "def helper(): pass\n",
    }, "add utils", actor=ACTOR_ALICE)
    add_commit(repo, {
        "src/main.py": "print('hello world')\nprint('more')\nprint('bob')\n",
    }, "bob change", actor=ACTOR_BOB)
    return repo_dir

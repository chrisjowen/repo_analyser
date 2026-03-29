from pathlib import Path
import pytest
from git import Repo, Actor
from repo_analyser.cloner import is_github_url, clone_repo


class TestIsGithubUrl:
    def test_https_url(self):
        assert is_github_url("https://github.com/org/repo") is True

    def test_http_url(self):
        assert is_github_url("http://github.com/org/repo") is True

    def test_local_path(self):
        assert is_github_url("/home/user/myrepo") is False

    def test_relative_path(self):
        assert is_github_url("./myrepo") is False

    def test_other_git_host(self):
        assert is_github_url("https://gitlab.com/org/repo") is False

    def test_bare_string(self):
        assert is_github_url("myrepo") is False


class TestCloneRepoFromLocal:
    def test_clones_local_repo(self, tmp_path):
        src_dir = tmp_path / "source_repo"
        src_dir.mkdir()
        src_repo = Repo.init(src_dir)
        (src_dir / "README.md").write_text("hello")
        src_repo.index.add(["README.md"])
        src_repo.index.commit(
            "init",
            author=Actor("Test", "test@test.com"),
            committer=Actor("Test", "test@test.com"),
        )

        repos_dir = tmp_path / "repos"
        result = clone_repo(str(src_dir), repos_dir)

        assert result.exists()
        assert (result / ".git").exists()
        assert (result / "README.md").exists()
        assert result.name == "source_repo"

    def test_clone_destination_is_under_repos_dir(self, tmp_path):
        src_dir = tmp_path / "myproject"
        src_dir.mkdir()
        src_repo = Repo.init(src_dir)
        (src_dir / "main.py").write_text("pass")
        src_repo.index.add(["main.py"])
        src_repo.index.commit(
            "init",
            author=Actor("Test", "test@test.com"),
            committer=Actor("Test", "test@test.com"),
        )

        repos_dir = tmp_path / "repos"
        result = clone_repo(str(src_dir), repos_dir)

        assert result.parent == repos_dir

    def test_existing_clone_is_reused(self, tmp_path):
        src_dir = tmp_path / "existing_repo"
        src_dir.mkdir()
        src_repo = Repo.init(src_dir)
        (src_dir / "file.py").write_text("v1")
        src_repo.index.add(["file.py"])
        src_repo.index.commit(
            "init",
            author=Actor("Test", "test@test.com"),
            committer=Actor("Test", "test@test.com"),
        )

        repos_dir = tmp_path / "repos"
        first = clone_repo(str(src_dir), repos_dir)

        # Clone again — should not raise even though dir already exists
        second = clone_repo(str(src_dir), repos_dir)
        assert first == second

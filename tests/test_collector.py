from repo_analyser.collector import collect_commits, build_repo_context


def test_collect_commits(two_commit_repo):
    commits = collect_commits(two_commit_repo)
    assert len(commits) == 2
    assert commits[0].message == "second commit"
    assert commits[1].message == "first commit"
    assert len(commits[0].files_changed) == 2

    initial = commits[1]
    assert len(initial.files_changed) == 1
    assert initial.files_changed[0].change_type == "added"
    assert initial.files_changed[0].path == "hello.py"

    changes = {fc.path: fc.change_type for fc in commits[0].files_changed}
    assert changes["hello.py"] == "modified"
    assert changes["world.py"] == "added"


def test_build_repo_context(two_commit_repo):
    ctx = build_repo_context(two_commit_repo)
    assert ctx.repo_name == "test_repo"
    assert ctx.org is None
    assert "hello.py" in ctx.file_tree
    assert "world.py" in ctx.file_tree


def test_build_repo_context_with_overrides(two_commit_repo):
    ctx = build_repo_context(two_commit_repo, org="my-org", repo="my-repo")
    assert ctx.org == "my-org"
    assert ctx.repo_name == "my-repo"

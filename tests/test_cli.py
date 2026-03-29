import json
from pathlib import Path
from click.testing import CliRunner
from repo_analyser.cli import cli


class TestCliAnalyseLocal:
    def test_analyse_local_writes_json_files(self, single_commit_repo, tmp_path):
        output_dir = tmp_path / "out"
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["analyse", str(single_commit_repo), "--output", str(output_dir)],
        )

        assert result.exit_code == 0, result.output
        json_files = list(output_dir.rglob("*.json"))
        assert len(json_files) > 0

    def test_analyse_local_output_is_valid_json(self, single_commit_repo, tmp_path):
        output_dir = tmp_path / "out"
        runner = CliRunner()
        runner.invoke(
            cli,
            ["analyse", str(single_commit_repo), "--output", str(output_dir)],
        )

        for path in output_dir.rglob("*.json"):
            data = json.loads(path.read_text())
            assert "report_name" in data
            assert "generated_at" in data

    def test_analyse_nonexistent_path_exits_with_error(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["analyse", "/nonexistent/path/to/repo", "--output", str(tmp_path / "out")],
        )

        assert result.exit_code != 0


class TestCliAnalyseWithReportsFilter:
    def test_reports_flag_limits_output_files(self, single_commit_repo, tmp_path):
        output_dir = tmp_path / "out"
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "analyse", str(single_commit_repo),
                "--output", str(output_dir),
                "--reports", "raw_commits",
            ],
        )

        assert result.exit_code == 0, result.output
        json_files = list(output_dir.rglob("*.json"))
        assert len(json_files) == 1
        assert json_files[0].name == "raw_commits.json"

    def test_reports_flag_comma_separated(self, single_commit_repo, tmp_path):
        output_dir = tmp_path / "out"
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "analyse", str(single_commit_repo),
                "--output", str(output_dir),
                "--reports", "raw_commits,languages",
            ],
        )

        assert result.exit_code == 0, result.output
        names = {f.stem for f in output_dir.rglob("*.json")}
        assert names == {"raw_commits", "languages"}


class TestCliAnalyseWithOrgRepo:
    def test_org_and_repo_appear_in_output(self, single_commit_repo, tmp_path):
        output_dir = tmp_path / "out"
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "analyse", str(single_commit_repo),
                "--output", str(output_dir),
                "--reports", "raw_commits",
                "--org", "myorg",
                "--repo", "myrepo",
            ],
        )

        assert result.exit_code == 0, result.output
        report_file = next(output_dir.rglob("raw_commits.json"))
        data = json.loads(report_file.read_text())
        assert data["org"] == "myorg"
        assert data["repo"] == "myrepo"

from __future__ import annotations
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport


def _iso_week(commit: CommitRecord) -> str:
    dt = commit.timestamp
    year, week, _ = dt.isocalendar()
    return f"{year}-W{week:02d}"


class CommitActivityReport(BaseReport):
    name = "commit_activity"
    description = "Commit counts by author and ISO week."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        by_author: dict[str, int] = defaultdict(int)
        weekly: dict[str, dict] = defaultdict(lambda: {"total": 0, "by_author": defaultdict(int)})

        for commit in commits:
            by_author[commit.author_name] += 1
            week_key = _iso_week(commit)
            weekly[week_key]["total"] += 1
            weekly[week_key]["by_author"][commit.author_name] += 1

        # Convert inner defaultdicts to plain dicts for serialisation
        weekly_out = {
            k: {"total": v["total"], "by_author": dict(v["by_author"])}
            for k, v in weekly.items()
        }

        data = {
            "total_commits": len(commits),
            "by_author": dict(by_author),
            "weekly": weekly_out,
        }
        return self._envelope(repo_context, data)

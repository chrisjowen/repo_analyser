from __future__ import annotations
import math
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport


def _iso_week(commit: CommitRecord) -> str:
    dt = commit.timestamp
    year, week, _ = dt.isocalendar()
    return f"{year}-W{week:02d}"


def _high_churn_threshold(totals: list[int]) -> float:
    """Mean + 2 standard deviations across all file totals."""
    if not totals:
        return 0.0
    n = len(totals)
    mean = sum(totals) / n
    variance = sum((x - mean) ** 2 for x in totals) / n
    return mean + 2 * math.sqrt(variance)


class ChurnReport(BaseReport):
    name = "churn"
    description = "Insertion/deletion churn per file and per ISO week."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        file_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"insertions": 0, "deletions": 0})
        weekly: dict[str, dict[str, int]] = defaultdict(lambda: {"insertions": 0, "deletions": 0})

        for commit in commits:
            week_key = _iso_week(commit)
            for fc in commit.files_changed:
                file_stats[fc.path]["insertions"] += fc.insertions
                file_stats[fc.path]["deletions"] += fc.deletions
                weekly[week_key]["insertions"] += fc.insertions
                weekly[week_key]["deletions"] += fc.deletions

        totals = [v["insertions"] + v["deletions"] for v in file_stats.values()]
        threshold = _high_churn_threshold(totals)

        files = sorted(
            [
                {
                    "path": path,
                    "insertions": stats["insertions"],
                    "deletions": stats["deletions"],
                    "total": stats["insertions"] + stats["deletions"],
                    "high_churn": (stats["insertions"] + stats["deletions"]) > threshold,
                }
                for path, stats in file_stats.items()
            ],
            key=lambda x: x["total"],
            reverse=True,
        )

        return self._envelope(repo_context, {"files": files, "weekly": dict(weekly)})

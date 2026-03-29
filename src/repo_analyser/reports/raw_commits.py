from __future__ import annotations
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport


class RawCommitsReport(BaseReport):
    name = "raw_commits"
    description = "Full dump of every commit record."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        data = {
            "total_commits": len(commits),
            "commits": [c.model_dump() for c in commits],
        }
        return self._envelope(repo_context, data)

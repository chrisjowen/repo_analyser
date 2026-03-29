from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport


def _top_level_dir(path: str) -> str:
    parts = PurePosixPath(path).parts
    return parts[0] if len(parts) > 1 else "."


class HotspotsReport(BaseReport):
    name = "hotspots"
    description = "Files and directories ranked by change frequency."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        file_changes: dict[str, int] = defaultdict(int)
        dir_changes: dict[str, int] = defaultdict(int)

        for commit in commits:
            for fc in commit.files_changed:
                file_changes[fc.path] += 1
                dir_changes[_top_level_dir(fc.path)] += 1

        changed_files = set(file_changes.keys())
        cold_spots = [f for f in repo_context.file_tree if f not in changed_files]

        data = {
            "files": sorted(
                [{"path": p, "changes": c} for p, c in file_changes.items()],
                key=lambda x: x["changes"],
                reverse=True,
            ),
            "directories": sorted(
                [{"path": p, "changes": c} for p, c in dir_changes.items()],
                key=lambda x: x["changes"],
                reverse=True,
            ),
            "cold_spots": cold_spots,
        }
        return self._envelope(repo_context, data)

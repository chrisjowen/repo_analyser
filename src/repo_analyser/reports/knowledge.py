from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport


def _top_level_folder(path: str) -> str:
    parts = PurePosixPath(path).parts
    return parts[0] if len(parts) > 1 else "."


def _bus_factor(author_changes: dict[str, int], total: int) -> int:
    """Minimum number of authors whose changes sum to >= 80% of total."""
    if total == 0:
        return 0
    sorted_counts = sorted(author_changes.values(), reverse=True)
    threshold = total * 0.8
    cumulative = 0
    for i, count in enumerate(sorted_counts, start=1):
        cumulative += count
        if cumulative >= threshold:
            return i
    return len(sorted_counts)


class KnowledgeReport(BaseReport):
    name = "knowledge"
    description = "Author knowledge distribution per top-level folder."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        # folder -> author -> change count
        folder_author: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for commit in commits:
            for fc in commit.files_changed:
                folder = _top_level_folder(fc.path)
                folder_author[folder][commit.author_name] += 1

        by_folder = {}
        for folder, author_map in folder_author.items():
            total = sum(author_map.values())
            authors = sorted(
                [{"name": name, "changes": count} for name, count in author_map.items()],
                key=lambda x: x["changes"],
                reverse=True,
            )
            by_folder[folder] = {
                "total_changes": total,
                "authors": authors,
                "bus_factor": _bus_factor(dict(author_map), total),
            }

        return self._envelope(repo_context, {"by_folder": by_folder})

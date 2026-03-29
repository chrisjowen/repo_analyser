from __future__ import annotations
import itertools
from collections import defaultdict
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport


class CouplingReport(BaseReport):
    name = "coupling"
    description = "File pairs that frequently change together (logical coupling)."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        cfg = config or {}
        min_coupling = cfg.get("min_coupling", 2)

        pair_counts: dict[tuple[str, str], int] = defaultdict(int)

        for commit in commits:
            paths = sorted({fc.path for fc in commit.files_changed})
            for path_a, path_b in itertools.combinations(paths, 2):
                pair_counts[(path_a, path_b)] += 1

        pairs = sorted(
            [
                {"path_a": a, "path_b": b, "co_changes": count}
                for (a, b), count in pair_counts.items()
                if count >= min_coupling
            ],
            key=lambda x: x["co_changes"],
            reverse=True,
        )

        return self._envelope(repo_context, {"pairs": pairs})

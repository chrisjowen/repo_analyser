# src/repo_analyser/reports/base.py
from __future__ import annotations
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope

class BaseReport(ABC):
    name: str
    description: str

    @abstractmethod
    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        ...

    def _envelope(
        self,
        repo_context: RepoContext,
        data: dict[str, Any],
    ) -> ReportEnvelope:
        return ReportEnvelope(
            repo=repo_context.repo_name,
            org=repo_context.org,
            generated_at=datetime.now(timezone.utc),
            report_name=self.name,
            data=data,
        )

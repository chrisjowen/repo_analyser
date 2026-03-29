# src/repo_analyser/analyser.py
from __future__ import annotations
import asyncio
from pathlib import Path
from typing import Any
from repo_analyser.collector import collect_commits, build_repo_context
from repo_analyser.models import ReportEnvelope
from repo_analyser.reports import REPORTS

class Analyser:
    async def analyse(
        self,
        repo_path: str | Path,
        org: str | None = None,
        repo: str | None = None,
        reports: list[str] | None = None,
        report_config: dict[str, dict[str, Any]] | None = None,
    ) -> list[ReportEnvelope]:
        repo_path = Path(repo_path)
        report_config = report_config or {}
        context = build_repo_context(repo_path, org=org, repo=repo)
        commits = collect_commits(repo_path)
        # Filter reports
        report_classes = REPORTS
        if reports:
            report_classes = {k: v for k, v in REPORTS.items() if k in reports}
        # Run all reports concurrently
        tasks = [
            cls().generate(commits, context, config=report_config.get(name))
            for name, cls in report_classes.items()
        ]
        return list(await asyncio.gather(*tasks))

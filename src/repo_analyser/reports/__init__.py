# src/repo_analyser/reports/__init__.py
from __future__ import annotations
from repo_analyser.reports.base import BaseReport

REPORTS: dict[str, type[BaseReport]] = {}

from __future__ import annotations
from repo_analyser.reports.base import BaseReport
from repo_analyser.reports.raw_commits import RawCommitsReport
from repo_analyser.reports.commit_activity import CommitActivityReport
from repo_analyser.reports.hotspots import HotspotsReport
from repo_analyser.reports.knowledge import KnowledgeReport
from repo_analyser.reports.languages import LanguagesReport
from repo_analyser.reports.churn import ChurnReport
from repo_analyser.reports.coupling import CouplingReport

REPORTS: dict[str, type[BaseReport]] = {
    "raw_commits": RawCommitsReport,
    "commit_activity": CommitActivityReport,
    "hotspots": HotspotsReport,
    "knowledge": KnowledgeReport,
    "languages": LanguagesReport,
    "churn": ChurnReport,
    "coupling": CouplingReport,
}

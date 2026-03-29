from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any
from repo_analyser.models import CommitRecord, RepoContext, ReportEnvelope
from repo_analyser.reports.base import BaseReport

EXTENSION_MAP: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".jsx": "JavaScript",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++ Header",
    ".cs": "C#",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".md": "Markdown",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "SASS",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".sql": "SQL",
    ".xml": "XML",
    ".toml": "TOML",
    ".ini": "INI",
    ".cfg": "Config",
    ".txt": "Text",
    ".rst": "reStructuredText",
}


class LanguagesReport(BaseReport):
    name = "languages"
    description = "Language breakdown inferred from file extensions in the file tree."

    async def generate(
        self,
        commits: list[CommitRecord],
        repo_context: RepoContext,
        config: dict[str, Any] | None = None,
    ) -> ReportEnvelope:
        cfg = config or {}
        excluded = set(cfg.get("exclude", []))

        lang_counts: dict[str, int] = defaultdict(int)
        total = 0

        for path in repo_context.file_tree:
            ext = PurePosixPath(path).suffix.lower()
            if ext in excluded:
                continue
            language = EXTENSION_MAP.get(ext, "Other")
            lang_counts[language] += 1
            total += 1

        languages = sorted(
            [
                {
                    "language": lang,
                    "files": count,
                    "percentage": round(count / total * 100, 1) if total else 0.0,
                }
                for lang, count in lang_counts.items()
            ],
            key=lambda x: x["files"],
            reverse=True,
        )

        return self._envelope(repo_context, {"languages": languages, "total_files": total})

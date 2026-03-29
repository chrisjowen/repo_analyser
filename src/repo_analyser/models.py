# src/repo_analyser/models.py
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any
from pydantic import BaseModel

class FileChange(BaseModel):
    path: str
    old_path: str | None = None
    insertions: int
    deletions: int
    change_type: str

class CommitRecord(BaseModel):
    sha: str
    author_name: str
    author_email: str
    timestamp: datetime
    message: str
    files_changed: list[FileChange]

class RepoContext(BaseModel):
    repo_name: str
    org: str | None
    remote_url: str | None
    default_branch: str
    local_path: Path
    file_tree: list[str]

class ReportEnvelope(BaseModel):
    repo: str
    org: str | None
    generated_at: datetime
    report_name: str
    data: dict[str, Any]

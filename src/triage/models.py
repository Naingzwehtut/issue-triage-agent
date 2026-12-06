"""Shared data shapes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

IssueType = Literal["bug", "feature", "question", "docs"]
Severity = Literal["critical", "high", "medium", "low"]


class Issue(BaseModel):
    number: int
    title: str
    body: str = ""
    labels: list[str] = []
    state: Literal["open", "closed"] = "open"
    author: str = ""

    def as_text(self, max_body: int = 4000) -> str:
        body = self.body if len(self.body) <= max_body else self.body[:max_body] + "\n[truncated]"
        return f"#{self.number}: {self.title}\n\n{body}"


class Duplicate(BaseModel):
    issue_number: int
    confidence: float = Field(ge=0, le=1)
    reason: str


class TriageResult(BaseModel):
    """What the agent submits through the submit_triage tool."""

    type: IssueType
    severity: Severity
    severity_reason: str
    labels: list[str]
    duplicate: Duplicate | None
    missing_info: list[str]
    suspected_files: list[str]
    summary: str
    reply: str


class PlannedActions(BaseModel):
    """What we will actually do on GitHub, after policy checks."""

    add_labels: list[str]
    comment: str | None
    notes: list[str] = []

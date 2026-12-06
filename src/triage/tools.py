"""Tool schemas and a validating dispatcher.

Every tool is read-only. The agent's only output is `submit_triage`; anything
that changes GitHub happens afterwards in our own code, after policy checks.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from .index import IssueIndex
from .models import TriageResult
from .repo import RepoAccessError, RepoBrowser


class SearchIssuesInput(BaseModel):
    query: str = Field(min_length=3)
    top_k: int = Field(default=5, ge=1, le=10)


class GetIssueInput(BaseModel):
    number: int


class ListFilesInput(BaseModel):
    prefix: str = ""


class SearchCodeInput(BaseModel):
    pattern: str = Field(min_length=3)


class ReadFileInput(BaseModel):
    path: str
    start: int = Field(default=1, ge=1)
    end: int | None = None


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    for prop in schema.get("properties", {}).values():
        prop.pop("title", None)
    return schema


def _nullable(t: Any) -> dict[str, Any]:
    return {"anyOf": [t, {"type": "null"}]}


def submit_triage_schema(allowed_labels: list[str]) -> dict[str, Any]:
    """Hand-written strict schema: every property required, no extras."""
    string_list = {"type": "array", "items": {"type": "string"}}
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "type",
            "severity",
            "severity_reason",
            "labels",
            "duplicate",
            "missing_info",
            "suspected_files",
            "summary",
            "reply",
        ],
        "properties": {
            "type": {"type": "string", "enum": ["bug", "feature", "question", "docs"]},
            "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"]},
            "severity_reason": {"type": "string"},
            "labels": {"type": "array", "items": {"type": "string", "enum": allowed_labels}}
            if allowed_labels
            else string_list,
            "duplicate": _nullable(
                {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["issue_number", "confidence", "reason"],
                    "properties": {
                        "issue_number": {"type": "integer"},
                        "confidence": {"type": "number"},
                        "reason": {"type": "string"},
                    },
                }
            ),
            "missing_info": string_list,
            "suspected_files": string_list,
            "summary": {"type": "string"},
            "reply": {"type": "string"},
        },
    }


def tool_definitions(allowed_labels: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "name": "search_issues",
            "description": (
                "Search existing issues (open and closed) by keywords. Use it to find "
                "duplicates; try two or three phrasings of the problem."
            ),
            "input_schema": _schema(SearchIssuesInput),
        },
        {
            "name": "get_issue",
            "description": "Read the full text of an existing issue by number.",
            "input_schema": _schema(GetIssueInput),
        },
        {
            "name": "list_files",
            "description": "List text files in the repository, optionally under a path prefix.",
            "input_schema": _schema(ListFilesInput),
        },
        {
            "name": "search_code",
            "description": (
                "Case-insensitive literal search across the repository. Returns path, line "
                "number and the matching line."
            ),
            "input_schema": _schema(SearchCodeInput),
        },
        {
            "name": "read_file",
            "description": "Read a file with line numbers (up to 200 lines per call).",
            "input_schema": _schema(ReadFileInput),
        },
        {
            "name": "submit_triage",
            "description": (
                "Submit the final triage. Call it exactly once, when you are done. Only use "
                "labels from the allowed list. Set duplicate only when an existing issue "
                "describes the same problem, with confidence from 0 to 1."
            ),
            "strict": True,
            "input_schema": submit_triage_schema(allowed_labels),
        },
    ]


@dataclass
class ToolOutcome:
    name: str
    input: dict[str, Any]
    output: Any
    is_error: bool = False

    def as_content(self) -> str:
        return json.dumps(self.output, ensure_ascii=False, default=str)


class ToolBox:
    def __init__(self, index: IssueIndex, repo: RepoBrowser | None, current_issue: int):
        self.index = index
        self.repo = repo
        self.current_issue = current_issue
        self.seen_issue_numbers: set[int] = set()

    def run(self, name: str, raw: dict[str, Any]) -> ToolOutcome:
        handler = getattr(self, f"_tool_{name}", None)
        if handler is None:
            return ToolOutcome(name, raw, {"error": f"Unknown tool {name!r}"}, True)
        try:
            return ToolOutcome(name, raw, handler(raw))
        except ValidationError as e:
            details = [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
            return ToolOutcome(name, raw, {"error": "Invalid input", "details": details}, True)
        except (RepoAccessError, LookupError) as e:
            return ToolOutcome(name, raw, {"error": str(e)}, True)

    def _need_repo(self) -> RepoBrowser:
        if self.repo is None:
            raise LookupError("No repository checkout is available in this run.")
        return self.repo

    def _tool_search_issues(self, raw: dict[str, Any]) -> dict[str, Any]:
        args = SearchIssuesInput.model_validate(raw)
        hits = self.index.search(args.query, args.top_k, exclude=self.current_issue)
        self.seen_issue_numbers.update(i.number for i, _ in hits)
        return {
            "results": [
                {
                    "number": i.number,
                    "title": i.title,
                    "state": i.state,
                    "labels": i.labels,
                    "score": round(s, 2),
                    "excerpt": i.body[:300],
                }
                for i, s in hits
            ]
        }

    def _tool_get_issue(self, raw: dict[str, Any]) -> dict[str, Any]:
        args = GetIssueInput.model_validate(raw)
        issue = self.index.get(args.number)
        if issue is None or issue.number == self.current_issue:
            raise LookupError(f"Issue #{args.number} not found.")
        self.seen_issue_numbers.add(issue.number)
        return issue.model_dump()

    def _tool_list_files(self, raw: dict[str, Any]) -> dict[str, Any]:
        args = ListFilesInput.model_validate(raw)
        return {"files": self._need_repo().list_files(args.prefix)}

    def _tool_search_code(self, raw: dict[str, Any]) -> dict[str, Any]:
        args = SearchCodeInput.model_validate(raw)
        return {"matches": self._need_repo().search(args.pattern)}

    def _tool_read_file(self, raw: dict[str, Any]) -> dict[str, Any]:
        args = ReadFileInput.model_validate(raw)
        return self._need_repo().read_file(args.path, args.start, args.end)

    def _tool_submit_triage(self, raw: dict[str, Any]) -> dict[str, Any]:
        TriageResult.model_validate(raw)
        return {"status": "received"}

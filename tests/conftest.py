import json
from pathlib import Path

import pytest

from triage.index import IssueIndex
from triage.models import Issue
from triage.repo import RepoBrowser

EVALS = Path(__file__).resolve().parents[1] / "evals"


@pytest.fixture(scope="session")
def issues() -> list[Issue]:
    raw = json.loads((EVALS / "fixture_issues.json").read_text(encoding="utf-8"))
    return [Issue(**i) for i in raw]


@pytest.fixture(scope="session")
def index(issues) -> IssueIndex:
    return IssueIndex(issues)


@pytest.fixture(scope="session")
def repo() -> RepoBrowser:
    return RepoBrowser(EVALS / "fixture_repo")

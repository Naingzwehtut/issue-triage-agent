import json

import pytest

from triage.tools import ToolBox, submit_triage_schema, tool_definitions

from .fakes import triage_input

LABELS = ["bug", "enhancement", "documentation"]


@pytest.fixture
def toolbox(index, repo):
    return ToolBox(index, repo, current_issue=99)


def test_definitions(toolbox):
    names = [d["name"] for d in tool_definitions(LABELS)]
    assert names[-1] == "submit_triage"
    submit = tool_definitions(LABELS)[-1]
    assert submit["strict"] is True
    assert submit["input_schema"]["additionalProperties"] is False


def test_submit_schema_restricts_labels_to_repo_labels():
    schema = submit_triage_schema(LABELS)
    assert schema["properties"]["labels"]["items"]["enum"] == LABELS
    assert set(schema["required"]) == set(schema["properties"])


def test_search_issues_records_seen_numbers(toolbox):
    out = toolbox.run("search_issues", {"query": "csv export unicode"})
    assert out.output["results"][0]["number"] == 5
    assert 5 in toolbox.seen_issue_numbers


def test_get_issue_hides_current_issue(index, repo):
    box = ToolBox(index, repo, current_issue=5)
    assert box.run("get_issue", {"number": 5}).is_error
    assert not box.run("get_issue", {"number": 14}).is_error


def test_code_tools(toolbox):
    assert "tinytracker/export.py" in toolbox.run("list_files", {}).output["files"]
    matches = toolbox.run("search_code", {"pattern": "SESSION_TTL"}).output["matches"]
    assert matches[0]["path"] == "tinytracker/auth.py"
    content = toolbox.run("read_file", {"path": "tinytracker/export.py"}).output["content"]
    assert "ascii" in content


def test_path_traversal_is_an_error_result(toolbox):
    out = toolbox.run("read_file", {"path": "../../pyproject.toml"})
    assert out.is_error and "outside" in out.output["error"]


def test_no_repo_checkout(index):
    out = ToolBox(index, None, current_issue=1).run("search_code", {"pattern": "login"})
    assert out.is_error


def test_invalid_input(toolbox):
    assert toolbox.run("search_issues", {"query": "x"}).is_error


def test_submit_validates_result(toolbox):
    assert not toolbox.run("submit_triage", triage_input()).is_error
    bad = triage_input(duplicate={"issue_number": 3, "confidence": 3, "reason": "x"})
    assert toolbox.run("submit_triage", bad).is_error


def test_unknown_tool(toolbox):
    assert toolbox.run("close_issue", {"number": 1}).is_error


def test_outcome_json(toolbox):
    out = toolbox.run("search_issues", {"query": "dark mode"})
    assert json.loads(out.as_content())["results"]

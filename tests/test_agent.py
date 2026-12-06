import pytest

from triage.agent import MissingCredentialsError, TriageAgent, TriageError
from triage.config import Settings
from triage.models import Issue

from .fakes import FakeClient, response, text, tool_use, triage_input

ISSUE = Issue(number=30, title="Export breaks with emoji", body="CSV export crashes on 🎉")
LABELS = ["bug", "enhancement", "needs-info"]


def agent(responses, index, repo, **settings):
    fake = FakeClient(responses)
    return TriageAgent(index, repo, LABELS, client=fake, settings=Settings(**settings)), fake


def test_full_loop(index, repo):
    responses = [
        response([tool_use("a", "search_issues", {"query": "csv export crash"})]),
        response([tool_use("b", "read_file", {"path": "tinytracker/export.py"})]),
        response(
            [
                text("Done."),
                tool_use(
                    "c",
                    "submit_triage",
                    triage_input(
                        duplicate={"issue_number": 5, "confidence": 0.9, "reason": "same crash"}
                    ),
                ),
            ]
        ),
    ]
    a, fake = agent(responses, index, repo)
    run = a.triage(ISSUE)
    assert run.result.duplicate.issue_number == 5
    assert [s.tool for s in run.trace] == ["search_issues", "read_file", "submit_triage"]
    assert 5 in run.seen_issue_numbers
    assert run.input_tokens == 300
    # The issue is wrapped as data and allowed labels are listed.
    first = fake.calls[0]["messages"][0]["content"]
    assert "<issue>" in first and "needs-info" in first
    assert fake.calls[0]["thinking"] == {"type": "adaptive"}


def test_invalid_submission_is_returned_as_error(index, repo):
    bad = triage_input(severity="apocalyptic")
    responses = [
        response([tool_use("a", "submit_triage", bad)]),
        response([tool_use("b", "submit_triage", triage_input())]),
    ]
    a, fake = agent(responses, index, repo)
    run = a.triage(ISSUE)
    assert run.result.severity == "medium"
    assert fake.calls[1]["messages"][-1]["content"][0]["is_error"] is True


def test_nudges_once_then_fails(index, repo):
    a, _ = agent([response([text("hmm")], "end_turn")] * 2, index, repo)
    with pytest.raises(TriageError, match="without calling"):
        a.triage(ISSUE)


def test_nudge_recovers(index, repo):
    responses = [
        response([text("I think it's a bug.")], "end_turn"),
        response([tool_use("a", "submit_triage", triage_input())]),
    ]
    a, fake = agent(responses, index, repo)
    assert a.triage(ISSUE).result.type == "bug"
    assert fake.calls[1]["messages"][-1]["content"].startswith("Please finish")


def test_refusal_raises(index, repo):
    a, _ = agent([response([], "refusal")], index, repo)
    with pytest.raises(TriageError, match="declined"):
        a.triage(ISSUE)


def test_turn_limit(index, repo):
    loop = [response([tool_use(str(i), "list_files", {})]) for i in range(3)]
    a, _ = agent(loop, index, repo, max_turns=3)
    with pytest.raises(TriageError, match="turns"):
        a.triage(ISSUE)


def test_missing_credentials(index, repo):
    a, _ = agent([TypeError("Could not resolve authentication method")], index, repo)
    with pytest.raises(MissingCredentialsError):
        a.triage(ISSUE)

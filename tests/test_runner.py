import json

import httpx

from triage.config import Settings
from triage.github import GitHubClient
from triage.runner import render, triage_issue

from .fakes import FakeClient, response, tool_use, triage_input

ISSUES = [
    {"number": 1, "title": "Login fails", "body": "500 error", "labels": [], "state": "open"},
    {"number": 2, "title": "Export CSV crash", "body": "", "labels": [], "state": "open"},
    {"number": 9, "title": "A PR", "body": "", "labels": [], "state": "open", "pull_request": {}},
]
NEW = {
    "number": 3,
    "title": "CSV export crashes on emoji",
    "body": "Boom",
    "labels": [],
    "state": "open",
    "user": {"login": "someone"},
}
LABELS = [{"name": n} for n in ["bug", "severity:medium", "possible-duplicate"]]


def fake_github():
    writes = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST":
            writes.append((path, json.loads(request.content)))
            return httpx.Response(201, json={})
        if path.endswith("/issues/3"):
            return httpx.Response(200, json=NEW)
        if path.endswith("/issues"):
            page = int(request.url.params.get("page", 1))
            return httpx.Response(200, json=ISSUES + [NEW] if page == 1 else [])
        if path.endswith("/labels"):
            return httpx.Response(200, json=LABELS)
        return httpx.Response(404)

    http = httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(handler))
    return GitHubClient("o/r", "t", client=http), writes


def agent_client():
    dup = {"issue_number": 2, "confidence": 0.9, "reason": "Same crash"}
    return FakeClient(
        [
            response([tool_use("a", "search_issues", {"query": "csv export crash"})]),
            response([tool_use("b", "submit_triage", triage_input(duplicate=dup))]),
        ]
    )


def test_list_issues_skips_pull_requests():
    gh, _ = fake_github()
    assert [i.number for i in gh.list_issues()] == [1, 2, 3]


def test_dry_run_writes_nothing():
    gh, writes = fake_github()
    out = triage_issue(gh, 3, Settings(dry_run=True), agent_client=agent_client())
    assert not out.applied and writes == []
    assert out.plan.add_labels == ["bug", "severity:medium", "possible-duplicate"]


def test_apply_adds_labels_and_comment():
    gh, writes = fake_github()
    settings = Settings(dry_run=False, post_comment=True)
    out = triage_issue(gh, 3, settings, agent_client=agent_client())
    assert out.applied
    assert writes[0] == (
        "/repos/o/r/issues/3/labels",
        {"labels": ["bug", "severity:medium", "possible-duplicate"]},
    )
    assert writes[1][0] == "/repos/o/r/issues/3/comments"


def test_render_mentions_key_facts():
    gh, _ = fake_github()
    text = render(triage_issue(gh, 3, Settings(), agent_client=agent_client()))
    assert "Possible duplicate:** #2" in text
    assert "search_issues → submit_triage" in text
    assert "planned" in text

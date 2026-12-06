import pytest

from triage.index import IssueIndex, tokenize


def test_tokenize():
    assert tokenize("Why does the CSV export crash?") == ["why", "csv", "export", "crash"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("export to csv fails with unicode error on chinese text", 5),
        ("still logged in after changing password", 14),
        ("search doesn't find words in the ticket description", 3),
        ("smtp username password setting", 11),
        ("dark theme please", 8),
    ],
)
def test_finds_related_issue_first(index, query, expected):
    assert index.search(query)[0][0].number == expected


def test_exclude_self(index):
    assert all(i.number != 5 for i, _ in index.search("CSV export crashes", exclude=5))


def test_no_match_returns_empty(index):
    assert index.search("kubernetes helm chart") == []


def test_empty_index():
    assert IssueIndex([]).search("anything") == []


def test_get(index):
    assert index.get(14).title.startswith("Old sessions")
    assert index.get(999) is None

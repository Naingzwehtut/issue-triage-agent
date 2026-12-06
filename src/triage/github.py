"""Minimal GitHub REST client: just the calls triage needs."""

from __future__ import annotations

from typing import Any

import httpx

from .models import Issue

API = "https://api.github.com"


class GitHubClient:
    def __init__(self, repo: str, token: str, client: httpx.Client | None = None):
        if "/" not in repo:
            raise ValueError("repo must look like 'owner/name'")
        self.repo = repo
        self._http = client or httpx.Client(
            base_url=API,
            timeout=30,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

    def _get(self, path: str, **params: Any) -> Any:
        r = self._http.get(path, params=params)
        r.raise_for_status()
        return r.json()

    def list_issues(self, state: str = "all", limit: int = 300) -> list[Issue]:
        issues: list[Issue] = []
        page = 1
        while len(issues) < limit:
            batch = self._get(
                f"/repos/{self.repo}/issues", state=state, per_page=100, page=page
            )
            if not batch:
                break
            # The issues endpoint also returns pull requests; skip them.
            issues += [_to_issue(i) for i in batch if "pull_request" not in i]
            page += 1
        return issues[:limit]

    def get_issue(self, number: int) -> Issue:
        return _to_issue(self._get(f"/repos/{self.repo}/issues/{number}"))

    def list_labels(self) -> list[str]:
        return [label["name"] for label in self._get(f"/repos/{self.repo}/labels", per_page=100)]

    def add_labels(self, number: int, labels: list[str]) -> None:
        r = self._http.post(f"/repos/{self.repo}/issues/{number}/labels", json={"labels": labels})
        r.raise_for_status()

    def create_comment(self, number: int, body: str) -> None:
        r = self._http.post(f"/repos/{self.repo}/issues/{number}/comments", json={"body": body})
        r.raise_for_status()


def _to_issue(raw: dict[str, Any]) -> Issue:
    return Issue(
        number=raw["number"],
        title=raw["title"],
        body=raw.get("body") or "",
        labels=[label["name"] for label in raw.get("labels", [])],
        state=raw.get("state", "open"),
        author=(raw.get("user") or {}).get("login", ""),
    )

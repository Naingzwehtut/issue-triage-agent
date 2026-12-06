"""GitHub Action entry point. Triggered by `issues: opened`.

Reads the event payload, triages the issue and writes a summary to the job page.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .agent import MissingCredentialsError, TriageError
from .config import Settings
from .github import GitHubClient
from .runner import render, triage_issue


def main() -> int:
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    repo = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN")
    if not (event_path and repo and token):
        print("Missing GITHUB_EVENT_PATH, GITHUB_REPOSITORY or GITHUB_TOKEN.", file=sys.stderr)
        return 2

    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    issue = event.get("issue")
    if not issue or "pull_request" in issue:
        print("Not an issue event; nothing to do.")
        return 0
    if (issue.get("user") or {}).get("type") == "Bot":
        print("Issue opened by a bot; skipping.")
        return 0

    settings = Settings.from_env()
    gh = GitHubClient(repo, token)
    try:
        outcome = triage_issue(
            gh, issue["number"], settings, repo_root=Path(os.getenv("GITHUB_WORKSPACE", "."))
        )
    except MissingCredentialsError:
        print("No Claude credentials: add ANTHROPIC_API_KEY as a repository secret.")
        return 2
    except TriageError as e:
        print(f"Triage failed: {e}")
        return 1

    report = render(outcome)
    print(report)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(report + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

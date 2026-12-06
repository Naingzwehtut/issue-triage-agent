"""Triage an issue from the terminal (dry run by default):

triage owner/repo 123 --repo-path .
triage owner/repo 123 --apply --comment
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import sys
from pathlib import Path

from .agent import MissingCredentialsError, TriageError
from .config import Settings
from .github import GitHubClient
from .runner import render, triage_issue


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Triage a GitHub issue with an AI agent.")
    parser.add_argument("repo", help="owner/name")
    parser.add_argument("number", type=int)
    parser.add_argument("--repo-path", type=Path, help="local checkout for code search")
    parser.add_argument("--apply", action="store_true", help="add labels on GitHub")
    parser.add_argument("--comment", action="store_true", help="also post the reply")
    args = parser.parse_args(argv)

    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if not token:
        print("Set GITHUB_TOKEN (for example: export GITHUB_TOKEN=$(gh auth token)).")
        return 2

    settings = dataclasses.replace(
        Settings.from_env(), dry_run=not args.apply, post_comment=args.comment
    )
    try:
        outcome = triage_issue(
            GitHubClient(args.repo, token), args.number, settings, args.repo_path
        )
    except MissingCredentialsError:
        print("No Claude credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY.")
        return 2
    except TriageError as e:
        print(f"Triage failed: {e}")
        return 1
    print(render(outcome))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Glue: load context from GitHub, run the agent, apply the planned actions."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from .agent import TriageAgent, TriageRun
from .config import Settings
from .github import GitHubClient
from .index import IssueIndex
from .models import Issue, PlannedActions
from .policy import plan_actions
from .repo import RepoBrowser

log = logging.getLogger(__name__)


@dataclass
class Outcome:
    issue: Issue
    run: TriageRun
    plan: PlannedActions
    applied: bool


def triage_issue(
    gh: GitHubClient,
    number: int,
    settings: Settings,
    repo_root: Path | None = None,
    agent_client: object | None = None,
) -> Outcome:
    issue = gh.get_issue(number)
    labels = gh.list_labels()
    corpus = [i for i in gh.list_issues(limit=settings.max_open_issues) if i.number != number]
    repo = RepoBrowser(repo_root) if repo_root and repo_root.is_dir() else None

    agent = TriageAgent(IssueIndex(corpus), repo, labels, client=agent_client, settings=settings)
    run = agent.triage(issue)
    plan = plan_actions(run, labels, settings)

    applied = False
    if not settings.dry_run:
        new_labels = [label for label in plan.add_labels if label not in issue.labels]
        if new_labels:
            gh.add_labels(number, new_labels)
        if plan.comment:
            gh.create_comment(number, plan.comment)
        applied = True
    return Outcome(issue, run, plan, applied)


def render(outcome: Outcome) -> str:
    r = outcome.run.result
    lines = [
        f"## Triage for #{outcome.issue.number}: {outcome.issue.title}",
        "",
        f"- **Type:** {r.type}",
        f"- **Severity:** {r.severity} ({r.severity_reason})",
        f"- **Summary:** {r.summary}",
    ]
    if r.duplicate:
        lines.append(
            f"- **Possible duplicate:** #{r.duplicate.issue_number} "
            f"({r.duplicate.confidence:.0%}): {r.duplicate.reason}"
        )
    if r.suspected_files:
        lines.append("- **Suspected files:** " + ", ".join(f"`{f}`" for f in r.suspected_files))
    if r.missing_info:
        lines.append("- **Missing info:** " + "; ".join(r.missing_info))
    lines += [
        f"- **Labels {'added' if outcome.applied else 'planned'}:** "
        + (", ".join(outcome.plan.add_labels) or "none"),
        "- **Agent steps:** " + " → ".join(s.tool for s in outcome.run.trace),
        f"- **Tokens:** {outcome.run.input_tokens} in / {outcome.run.output_tokens} out",
    ]
    for note in outcome.plan.notes:
        lines.append(f"- _Policy:_ {note}")
    lines += ["", "**Suggested reply:**", "", "> " + r.reply.replace("\n", "\n> ")]
    return "\n".join(lines)

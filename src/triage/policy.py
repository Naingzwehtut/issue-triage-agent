"""Guardrails between the agent's suggestion and what we do on GitHub.

The model suggests; this module decides. It drops labels that don't exist,
only trusts duplicates the agent actually looked at, never closes anything,
and flags critical issues for a human.
"""

from __future__ import annotations

from .agent import TriageRun
from .config import Settings
from .models import PlannedActions

TYPE_LABELS = {
    "bug": "bug",
    "feature": "enhancement",
    "question": "question",
    "docs": "documentation",
}
DUPLICATE_LABEL = "possible-duplicate"
NEEDS_INFO_LABEL = "needs-info"
URGENT_LABEL = "needs-maintainer"
BOT_FOOTER = (
    "\n\n<sub>Automated triage by an AI agent. A maintainer will review it; "
    "labels may change.</sub>"
)


def plan_actions(run: TriageRun, allowed_labels: list[str], settings: Settings) -> PlannedActions:
    allowed = {label.lower(): label for label in allowed_labels}
    result = run.result
    notes: list[str] = []
    wanted: list[str] = list(result.labels)

    type_label = TYPE_LABELS[result.type]
    wanted.append(type_label)
    wanted.append(f"severity:{result.severity}")

    dup = result.duplicate
    if dup is not None:
        if dup.issue_number not in run.seen_issue_numbers:
            notes.append(f"Ignored duplicate #{dup.issue_number}: the agent never retrieved it.")
            dup = None
        elif dup.confidence < settings.duplicate_threshold:
            notes.append(
                f"Duplicate #{dup.issue_number} below threshold "
                f"({dup.confidence:.2f} < {settings.duplicate_threshold})."
            )
            dup = None
        else:
            wanted.append(DUPLICATE_LABEL)

    if result.missing_info:
        wanted.append(NEEDS_INFO_LABEL)
    if result.severity == "critical":
        wanted.append(URGENT_LABEL)
        notes.append("Critical severity: flagged for a maintainer.")

    labels: list[str] = []
    for label in wanted:
        real = allowed.get(label.lower())
        if real is None:
            notes.append(f"Skipped label {label!r}: not defined in this repository.")
        elif real not in labels:
            labels.append(real)

    reply = result.reply.strip()
    if dup is None and result.duplicate is not None:
        # Don't tell the reporter about a duplicate we just rejected.
        reply = reply.replace(f"#{result.duplicate.issue_number}", "another issue")
    comment = reply + BOT_FOOTER if settings.post_comment and reply else None
    return PlannedActions(add_labels=labels, comment=comment, notes=notes)

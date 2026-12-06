from triage.agent import TriageRun
from triage.config import Settings
from triage.models import TriageResult
from triage.policy import BOT_FOOTER, plan_actions

from .fakes import triage_input

LABELS = [
    "bug",
    "enhancement",
    "question",
    "documentation",
    "security",
    "severity:critical",
    "severity:high",
    "severity:medium",
    "severity:low",
    "possible-duplicate",
    "needs-info",
    "needs-maintainer",
]


def run(seen=(), **overrides):
    return TriageRun(result=TriageResult(**triage_input(**overrides)), seen_issue_numbers=set(seen))


def test_basic_labels():
    plan = plan_actions(run(), LABELS, Settings())
    assert plan.add_labels == ["bug", "severity:medium"]
    assert plan.comment is None  # comments are off by default


def test_feature_maps_to_enhancement():
    plan = plan_actions(run(type="feature", labels=[], severity="low"), LABELS, Settings())
    assert "enhancement" in plan.add_labels


def test_unknown_labels_are_dropped():
    plan = plan_actions(run(labels=["bug", "wontfix-lol"]), ["bug"], Settings())
    assert plan.add_labels == ["bug"]
    assert any("wontfix-lol" in n for n in plan.notes)


def test_confident_duplicate_that_was_seen_is_labelled():
    dup = {"issue_number": 5, "confidence": 0.92, "reason": "same"}
    plan = plan_actions(run(seen=[5], duplicate=dup), LABELS, Settings())
    assert "possible-duplicate" in plan.add_labels


def test_duplicate_never_retrieved_is_ignored():
    dup = {"issue_number": 77, "confidence": 0.99, "reason": "made up"}
    plan = plan_actions(run(seen=[5], duplicate=dup), LABELS, Settings())
    assert "possible-duplicate" not in plan.add_labels
    assert any("never retrieved" in n for n in plan.notes)


def test_low_confidence_duplicate_is_ignored_and_scrubbed_from_reply():
    dup = {"issue_number": 5, "confidence": 0.5, "reason": "maybe"}
    r = run(seen=[5], duplicate=dup, reply="Looks like #5 to me.")
    plan = plan_actions(r, LABELS, Settings(post_comment=True))
    assert "possible-duplicate" not in plan.add_labels
    assert "#5" not in plan.comment


def test_missing_info_and_critical_add_labels():
    r = run(severity="critical", missing_info=["version"], labels=["security"])
    plan = plan_actions(r, LABELS, Settings())
    assert {"needs-info", "needs-maintainer", "security", "severity:critical"} <= set(
        plan.add_labels
    )


def test_comment_has_bot_footer_when_enabled():
    plan = plan_actions(run(), LABELS, Settings(post_comment=True))
    assert plan.comment.endswith(BOT_FOOTER)


def test_labels_match_case_insensitively_without_duplicates():
    plan = plan_actions(run(labels=["BUG", "bug"]), ["Bug"], Settings())
    assert plan.add_labels == ["Bug"]

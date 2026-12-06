"""The triage agent: a tool-use loop that ends when Claude calls submit_triage."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import anthropic

from .config import Settings
from .index import IssueIndex
from .models import Issue, TriageResult
from .prompts import SYSTEM_PROMPT
from .repo import RepoBrowser
from .tools import ToolBox, tool_definitions

log = logging.getLogger(__name__)

NUDGE = "Please finish by calling submit_triage with your result."


class TriageError(RuntimeError):
    """The agent could not produce a triage."""


class MissingCredentialsError(TriageError):
    """No Claude credentials were found."""


@dataclass
class TraceStep:
    tool: str
    input: dict[str, Any]
    is_error: bool


@dataclass
class TriageRun:
    result: TriageResult
    trace: list[TraceStep] = field(default_factory=list)
    seen_issue_numbers: set[int] = field(default_factory=set)
    input_tokens: int = 0
    output_tokens: int = 0


class TriageAgent:
    def __init__(
        self,
        index: IssueIndex,
        repo: RepoBrowser | None,
        allowed_labels: list[str],
        client: Any | None = None,
        settings: Settings | None = None,
    ):
        self.index = index
        self.repo = repo
        self.allowed_labels = sorted(allowed_labels)
        self.settings = settings or Settings.from_env()
        self.client = client or anthropic.Anthropic()
        self._tools = tool_definitions(self.allowed_labels)

    def _call(self, messages: list[Any]) -> Any:
        try:
            return self.client.beta.messages.create(
                model=self.settings.model,
                max_tokens=self.settings.max_tokens,
                system=[
                    {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}
                ],
                tools=self._tools,
                messages=messages,
                thinking={"type": "adaptive"},
                output_config={"effort": self.settings.effort},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except TypeError as e:
            # The SDK raises TypeError when it cannot find any credentials.
            if "authentication" in str(e).lower():
                raise MissingCredentialsError(str(e)) from e
            raise

    def triage(self, issue: Issue) -> TriageRun:
        toolbox = ToolBox(self.index, self.repo, current_issue=issue.number)
        labels = ", ".join(self.allowed_labels) or "(none defined)"
        messages: list[Any] = [
            {
                "role": "user",
                "content": (
                    f"Allowed labels: {labels}\n\n"
                    f"<issue>\n{issue.as_text()}\n</issue>\n\nTriage this issue."
                ),
            }
        ]
        trace: list[TraceStep] = []
        usage = [0, 0]
        nudged = False

        for _ in range(self.settings.max_turns):
            response = self._call(messages)
            usage[0] += response.usage.input_tokens
            usage[1] += response.usage.output_tokens

            if response.stop_reason == "refusal":
                raise TriageError(f"The model declined to triage issue #{issue.number}.")
            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason == "pause_turn":
                continue
            if response.stop_reason == "max_tokens":
                raise TriageError("The model ran out of output tokens.")

            tool_uses = [b for b in response.content if getattr(b, "type", None) == "tool_use"]
            if not tool_uses:
                if nudged:
                    raise TriageError("The model finished without calling submit_triage.")
                nudged = True
                messages.append({"role": "user", "content": NUDGE})
                continue

            results = []
            for block in tool_uses:
                outcome = toolbox.run(block.name, dict(block.input or {}))
                trace.append(TraceStep(block.name, outcome.input, outcome.is_error))
                if block.name == "submit_triage" and not outcome.is_error:
                    return TriageRun(
                        result=TriageResult.model_validate(outcome.input),
                        trace=trace,
                        seen_issue_numbers=toolbox.seen_issue_numbers,
                        input_tokens=usage[0],
                        output_tokens=usage[1],
                    )
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": outcome.as_content(),
                        "is_error": outcome.is_error,
                    }
                )
            messages.append({"role": "user", "content": results})

        raise TriageError(f"No triage after {self.settings.max_turns} turns.")

"""Scripted stand-in for the Anthropic client."""

from types import SimpleNamespace


def text(t):
    return SimpleNamespace(type="text", text=t)


def tool_use(id_, name, input_):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=input_)


def response(content, stop_reason="tool_use"):
    return SimpleNamespace(
        content=content,
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
    )


class FakeClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        out = self._responses.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def triage_input(**overrides):
    base = {
        "type": "bug",
        "severity": "medium",
        "severity_reason": "Export fails for some users; workaround exists.",
        "labels": ["bug"],
        "duplicate": None,
        "missing_info": [],
        "suspected_files": ["tinytracker/export.py"],
        "summary": "CSV export fails on non-ASCII titles.",
        "reply": "Thanks for the report! We'll take a look.",
    }
    base.update(overrides)
    return base

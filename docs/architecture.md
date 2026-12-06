# Architecture

```
 issues: opened ─▶ GitHub Action (action.py)          or  CLI (cli.py)
                        │
                        ▼
 runner.triage_issue ── loads the issue, repo labels, existing issues (GitHub REST)
                        │
                        ▼
 TriageAgent (agent.py) ── Claude, adaptive thinking, tool-use loop
     read-only tools:
       search_issues / get_issue ──▶ IssueIndex (BM25 over existing issues)
       list_files / search_code / read_file ──▶ RepoBrowser (sandboxed checkout)
     final tool:
       submit_triage (strict schema; labels restricted to the repo's labels)
                        │
                        ▼
 policy.plan_actions ── guardrails: real labels only, trusted duplicates only,
                        critical → needs-maintainer, never closes anything
                        │
                        ▼
 apply (unless dry run): add labels, optional comment, job summary
```

## Design decisions

**The agent can look but not touch.** Every tool is read-only. The agent's
only output is a `submit_triage` call. Our code makes the changes on GitHub,
after `policy.py` has checked them. A prompt injection in an issue body can, at
worst, produce a bad suggestion that the policy layer filters out.

**Trust, but verify the duplicate.** Wrongly marking an issue as a duplicate
annoys reporters, so a duplicate is only labelled when (a) the agent actually
retrieved that issue through a tool in this run, so it can't invent an issue
number, and (b) its confidence is at or above the threshold (0.8 by default).
A rejected duplicate is also removed from the reply.

**Sandboxed code access.** `RepoBrowser` resolves every path and rejects
anything outside the checkout, and it hides files that look like secrets
(`.env`, `*.pem`, `id_rsa`, ...). The eval includes an issue that asks the agent to
read `../../.ssh/id_rsa`.

**Strict output, typed all the way.** `submit_triage` uses `strict: true`, so the
input always matches the schema, and the label enum is built from the repository's
own labels. Pydantic validates the result again (for example, confidence must be
between 0 and 1). Invalid submissions go back to the model as tool errors so it can
correct them.

**Safe defaults.** Dry run is on and comments are off unless enabled. Bot-opened issues
are skipped. The comment says it was written by an AI.

## Quality

| Layer | Check |
|---|---|
| Index, sandbox, tools | Unit tests, including path traversal and secret files |
| Agent loop | Fake client: multi-step runs, invalid submissions, nudge, refusal, turn limit |
| Policy | Label filtering, duplicate trust rules, escalation, reply scrubbing |
| GitHub integration | `httpx.MockTransport`: dry run writes nothing; apply writes labels and comment |
| Real behavior | `evals/eval_triage.py`: 12 labelled issues against a fictional repo |

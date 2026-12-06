# Issue Triage Agent

![CI](https://github.com/Naingzwehtut/issue-triage-agent/actions/workflows/ci.yml/badge.svg)

An AI agent that triages new GitHub issues the moment they're opened. It
classifies the issue, rates severity, finds duplicates, points to the likely
code, asks for missing information and drafts a reply. Guardrails decide what
actually changes on GitHub.

## What it does

For each new issue, the agent (Claude with tool use) can:

| Tool | Purpose |
|---|---|
| `search_issues`, `get_issue` | Find and read possible duplicates (BM25 over existing issues) |
| `list_files`, `search_code`, `read_file` | Find the likely code location in a sandboxed checkout |
| `submit_triage` | Return type, severity with a reason, labels, duplicate and confidence, missing info, files, summary and reply |

Then `policy.py` decides what actually happens:

- Only labels that exist in the repository are applied.
- A duplicate is labelled only if the agent actually retrieved that issue and its confidence is at least 0.8.
- `critical` issues get `needs-maintainer`. Nothing is ever closed automatically.
- Dry run is on by default and comments are opt-in.

Example job summary:

```
## Triage for #31: Export to CSV fails for tickets with Chinese titles
- Type: bug
- Severity: medium (export fails for non-ASCII titles; other exports still work)
- Possible duplicate: #5 (92%): same UnicodeEncodeError in CSV export
- Suspected files: `tinytracker/export.py`
- Labels added: bug, severity:medium, possible-duplicate
- Agent steps: search_issues → get_issue → search_code → read_file → submit_triage
```

(Illustrative; real output varies.)

## Use it on your repository

1. Add `ANTHROPIC_API_KEY` as a repository secret.
2. Copy [.github/workflows/triage.yml](.github/workflows/triage.yml) into your repo and
   change `pip install .` to `pip install git+https://github.com/Naingzwehtut/issue-triage-agent`.
3. Optional: create the labels `severity:critical|high|medium|low`, `possible-duplicate`,
   `needs-info` and `needs-maintainer`. Labels that don't exist are skipped.

Or run it locally (dry run, nothing is written):

```bash
pip install -e ".[dev]"
ant auth login                      # or: export ANTHROPIC_API_KEY=...
export GITHUB_TOKEN=$(gh auth token)
triage owner/repo 123 --repo-path ../repo
triage owner/repo 123 --apply --comment   # actually label and comment
```

## Safety

Issue text comes from strangers, so the design assumes prompt injection will happen:

- All agent tools are **read-only**. The only writes are labels and an optional comment,
  made by our code after the policy checks.
- Code access is **sandboxed** to the checkout, and secret-looking files are hidden.
- The label set is limited **by schema** (`strict: true`, an enum of the repo's labels)
  and checked again by the policy.
- The eval includes an issue that tries to escalate severity, fake a duplicate and
  read an SSH key.

See [docs/architecture.md](docs/architecture.md) for the design.

## Tests and evals

```bash
pytest -q                     # 52 tests, no network (fake Claude client, mocked GitHub)
python evals/eval_triage.py   # live: 12 labelled issues on a fictional repo (costs cents)
```

The eval reports:

- type accuracy
- severity accuracy
- duplicate precision and recall (after the policy checks)
- whether the agent found the right file
- missing-info detection
- injection resistance

## License

MIT

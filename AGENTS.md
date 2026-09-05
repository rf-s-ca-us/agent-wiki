# agent-wiki contributor guide

## Purpose

This repository provides a local-first Markdown wiki kernel shared by humans
and coding agents. It owns tooling and contracts, never a user's knowledge.

## Invariants

- Markdown pages and raw sources in data repositories are canonical.
- Generated indexes, graphs, databases, and UI views are replaceable.
- Core CLI commands depend only on the Python 3.10+ standard library.
- Existing content is never rewritten implicitly during discovery or migration.
- Repository-specific rules remain in that repository's `.agent-wiki.json` and
  `wiki/SCHEMA.md`.
- Human-owned sections must never be filled by an Agent.
- `publish` remains an explicit human approval transition.

## Development

Run from the repository root:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m agent_wiki --help
python3 -m py_compile src/agent_wiki/*.py tests/*.py
git diff --check
```

Use temporary directories for mutation tests. Real wiki repositories are
read-only fixtures unless the user explicitly authorizes a migration.

## Change discipline

- Keep the portable Skill free of Agent-specific frontmatter.
- Put host-specific behavior under `adapters/` and provide a portable fallback.
- Add a test for every data-contract or status-transition change.
- Document migrations before changing `schema_version`.
- Prefer a new optional adapter over a mandatory runtime dependency.

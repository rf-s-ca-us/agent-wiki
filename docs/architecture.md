# Architecture

## Goal

`agent-wiki` keeps durable knowledge usable when any single Agent, editor,
indexer, model provider, or open-source project disappears.

## Layers

### Canonical data

Each knowledge repository owns its Markdown pages, raw sources, local schema,
configuration, and Git history. This is the only irreplaceable layer.

### Deterministic kernel

The CLI discovers wiki roots, validates structural invariants, searches pages,
and exposes the review queue. It uses only the Python standard library and does
not require a daemon.

### Agent adapters

The portable `SKILL.md` describes the workflow. Each Agent discovers the same
skill through its native skill directory. Agent-specific features may improve
the experience, but must not become required for data access or validation.

### Human interface

Obsidian edits the canonical Markdown files directly. Its Properties and Bases
features expose `status`, `type`, `updated`, and other YAML fields as a review
interface. An editor can be replaced without exporting the wiki.

### Derived services

BM25 caches, SQLite indexes, vector stores, graphs, rendered sites, MCP servers,
and LLM compilers are replaceable projections. A projection must document how
to rebuild itself from canonical files.

## Write lifecycle

```text
source captured
      │
      ▼
Agent writes complete draft
      │ agent-wiki propose
      ▼
status: review ───────▶ human edits in Obsidian
      │                         │
      └──────────────┬──────────┘
                     │ agent-wiki publish
                     ▼
             deterministic lint
                     │
                     ▼
              status: published
                     │
                     ▼
                  Git commit
```

`publish` is a human approval transition. Agent instructions prohibit calling
it unless the user explicitly requests publication.

## Multi-repository workspaces

Knowledge stays with the repository whose work it explains. Workspace-wide
discovery and search compose those independent wikis at query time. A central
database is unnecessary and must not become the owner of cross-repository
knowledge.

## Concurrency

The first release makes page creation and status changes atomic and refuses to
overwrite an existing proposal destination. Git remains responsible for
detecting concurrent edits to existing pages. A later release may add advisory
locks or worktree-backed proposals after real conflicts justify the mechanism.

## Why this architecture

A few load-bearing design choices and the reasoning behind them.

**Why markdown files instead of a database.** Markdown is portable (no proprietary format), version-controllable (the wiki is a git repo for free), human-editable (the user can fix things directly when needed), and natively legible to LLMs (no schema translation overhead). The downsides — no true relational queries, no transaction guarantees, no constraint enforcement — are acceptable for a personal/team knowledge base because the LLM enforces conventions through linting rather than the storage layer. For domains where these tradeoffs invert (e.g. tracking 100,000 customer records with strict referential integrity), use an actual database; this pattern is wrong for that.

**Why the LLM owns the wiki layer.** Splitting ownership creates merge conflicts. If both the user and the LLM edit pages, the LLM's mental model of the wiki goes stale and it starts producing inconsistent updates. The user owns sources (they decide what to ingest) and questions (they decide what to ask). The LLM owns the wiki (it does the bookkeeping). The user *can* edit the wiki when they spot something wrong, but those edits should be the exception, not the workflow, and they should be communicated to the LLM ("I cleaned up the page on X, please proceed accordingly").

**Why an explicit schema file.** Without it, conventions drift. Two ingests a week apart produce slightly differently-shaped pages, and a month later the wiki is internally inconsistent. The schema is the contract that makes the LLM's bookkeeping disciplined. It also makes the wiki portable — a different LLM, or a different conversation with the same LLM, can pick up where the last one left off because the conventions are documented rather than implicit in chat history.

**Why filing answers back matters.** A query is an act of synthesis. The LLM read N pages and produced an answer that connects them. That synthesis is itself valuable knowledge — the next query that touches the same topic shouldn't have to re-derive it. Filing back is what turns the wiki from a passive archive into a compounding artifact.

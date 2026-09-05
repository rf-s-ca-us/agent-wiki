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

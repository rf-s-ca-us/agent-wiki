# Data contract v1

## Project configuration

An opted-in repository contains `.agent-wiki.json` at its knowledge-project
root. Paths are relative to that file.

```json
{
  "schema_version": 1,
  "wiki_dir": "wiki",
  "raw_dir": "raw",
  "required_frontmatter": [
    "type",
    "title",
    "status",
    "tags",
    "created",
    "updated"
  ],
  "source_required_frontmatter": ["raw", "ingested"],
  "status_values": ["inbox", "review", "published", "stale"],
  "content_directories": ["sources", "entities", "concepts", "synthesis"],
  "human_owned_sections": [],
  "soft_line_cap": 400,
  "hard_line_cap": 800
}
```

Existing wikis without this file run in compatibility mode. Compatibility mode
does not invent repository-specific source requirements or force review status
onto historical pages.

## Canonical page

```markdown
---
type: concept
title: "Example"
status: review
tags: [example]
sources: [source-slug]
created: 2026-09-05
updated: 2026-09-05
---

# Example

One atomic, source-backed idea.
```

The core parser deliberately supports only the top-level YAML subset needed by
lint and search. Applications may use full YAML for nested metadata. Nested
metadata remains canonical text even when the core does not interpret it.

## Status semantics

| Status | Meaning |
|---|---|
| `inbox` | Captured but not compiled into a trustworthy page. |
| `review` | Agent-authored proposal waiting for a person. |
| `published` | Accepted for normal retrieval and synthesis. |
| `stale` | Previously accepted, now requiring revalidation. |

Historical pages without `status` appear as `(legacy)` until their repository
opts into the v1 review workflow.

## Human-owned sections

Repositories can declare protected sections in `.agent-wiki.json`:

```json
"human_owned_sections": [
  {
    "heading": "## [B] 你的总结",
    "placeholder": "（待你 generate）"
  }
]
```

The status command then exposes pages waiting for human input. Publication is
blocked while the placeholder remains. Authorship cannot be proven from a
Markdown file alone, so Agent compliance is also enforced by the Skill and
reviewed through Git history.

## Links

The core recognizes both `[[wikilinks]]` and relative links to Markdown files.
HTTP, mail, anchor-only, and Obsidian URI links are treated as external. Wiki
links resolve by filename stem and therefore require unique slugs.

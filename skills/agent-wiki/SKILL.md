---
name: agent-wiki
description: Maintain local Markdown wikis with human review.
---

# Agent Wiki

Use the `agent-wiki` CLI and the repository's Markdown files. The repository's
`.agent-wiki.json` and `wiki/SCHEMA.md` override this generic workflow.

## Start every operation

1. Run `agent-wiki discover <scope>` when the wiki root is not explicit.
2. Read `.agent-wiki.json` when present.
3. Read that wiki's `SCHEMA.md` before proposing any write.
4. Run `agent-wiki status <wiki-or-project>` to surface pending human work.
5. Run `agent-wiki doctor <wiki-or-project>` before claiming the knowledge is
   durably protected.

## Query

1. Run `agent-wiki search "<query>" <scope>` to find candidate pages.
2. Read only the relevant pages and their cited sources.
3. Distinguish sourced wiki knowledge from model knowledge.
4. Say plainly when the wiki lacks coverage.

## Ingest

1. Preserve the source under the repository's configured raw directory. Never
   rewrite a raw source as part of synthesis.
2. Write a complete Markdown draft outside the canonical wiki.
3. Cite raw or source pages in frontmatter and in claims where ambiguity matters.
4. Do not write or alter a section listed in `human_owned_sections`.
5. Stage a new page with:

   `agent-wiki propose <draft> --to <type-directory>/<slug>.md --target <project>`

6. Run `agent-wiki lint <project>` and report the page as awaiting human review.

For updates to existing pages, make a surgical edit, set `status: review`, and
preserve prior sourced nuance. Never replace an existing page through `propose`.

## Graph (optional)

Only when the wiki has `graph/ontology.yaml`; a pre-graph wiki is a no-op, never
a reason to seed one uninvited. Needs the `graph` extra (`pip install
'agent-wiki[graph]'`).

1. `agent-wiki graph lint --target <project>` first — it validates typed edges
   and never edits.
2. `agent-wiki graph extract --target <project>` recompiles
   `nodes.jsonl` / `edges.jsonl` / `graph.sqlite` / `graph.graphml`.
3. `agent-wiki graph neighbors|edges|path|facts` navigates the compiled graph.

A typed edge needs an explicit source and an evidence quote. Never emit one
inferred from training data. Cite the wiki pages an edge points at, not the
graph rows.

## Survey

- `agent-wiki stats <scope>` — size, shape, link density, scaling thresholds.
- `agent-wiki search "" <scope> --backlinks <slug>` — what links to a page.
- `agent-wiki search "" <scope> --top-linked N` — the hubs.
- `agent-wiki lint <scope> --suggest-pages` — recurring phrases lacking a page.

Paths come before flags; `agent-wiki search "q" --top 5 <path>` will not parse.

## Publish

Publishing is a human approval action. Do not run `agent-wiki publish` unless
the user explicitly asks to publish the reviewed page. Publication must pass
deterministic lint and must not contain a waiting placeholder in a human-owned
section.

## Invariants

- Markdown and raw sources are canonical.
- Databases, indexes, graphs, and rendered views are rebuildable.
- Never silently repair or rewrite a user's page.
- Never treat earlier Agent prose as stronger evidence than its raw source.
- Never fill a human-owned section, even when the likely answer seems obvious.
- Use Git diff and history as the review and rollback mechanism.

## References

- `workflow.md` — status transitions and failure handling.
- `page-conventions.md` — frontmatter, wikilinks, sizing, naming, hedging.
- `ingest-workflow.md` / `query-workflow.md` / `lint-workflow.md` — the long form
  of the three operations above.
- `graph-workflow.md` — typed-edge schema, ontology, when an edge beats a link.
- `scaling-playbook.md` — what to do at 150 / 300 / 500 / 1,000 pages.
- `agent-memory-integration.md` — which memory file each agent reads, and the
  pointer stanza to put there.

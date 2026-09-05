# Migration strategy

Migration is opt-in and must not rewrite content as a side effect of installing
the CLI.

## Phase 1: compatibility audit

1. Discover wiki roots.
2. Run lint and search without configuration.
3. Confirm that page counts and representative queries match the old tools.
4. Confirm every canonical wiki and raw source is protected by Git and backup.

## Phase 2: repository opt-in

1. Add `.agent-wiki.json` beside the repository's `wiki/` and `raw/` folders.
2. Encode existing `SCHEMA.md` requirements in the JSON contract.
3. Run lint before changing any page.
4. Add `status` only through an explicit, reviewable migration.

## Phase 3: Agent and human interfaces

1. Install the shared skill in each Agent's native skill directory.
2. Open the existing Markdown directory in Obsidian.
3. Copy `integrations/obsidian/review.base` into the vault if desired.
4. Test one proposal through review and publication.

## Phase 4: optional projections

Add persistent indexes, graphs, MCP, or compiler backends only after the file
workflow is stable. Delete and rebuild each projection during its acceptance
test to prove that it is not canonical.

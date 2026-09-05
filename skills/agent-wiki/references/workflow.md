# Workflow reference

## New page

1. Capture an immutable source.
2. Search for existing pages before creating a slug.
3. Prepare one atomic page with complete frontmatter.
4. Stage it with `agent-wiki propose`; the command forces `status: review` and
   refuses to overwrite an existing destination.
5. Run lint and present the proposal to the user.
6. Let the user edit or reject it in their preferred Markdown interface.
7. Publish only after an explicit instruction.

## Existing page

1. Re-read the evidence for claims being changed.
2. Edit only the relevant section.
3. Set `status: review`.
4. Update `updated` and the source list.
5. Run lint and show the diff.

## Failure handling

- Missing source: keep the page in review and report the exact missing path.
- Contradiction: preserve both sourced claims and mark the conflict explicitly.
- Broken link: repair the link or create a separately reviewed page; do not
  invent an empty page to satisfy lint.
- Duplicate slug: stop and ask which identity or path is canonical.
- Human placeholder: leave it untouched and list it in the handoff.

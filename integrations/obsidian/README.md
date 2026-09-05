# Obsidian integration

Obsidian is an optional human interface over the canonical Markdown files.

1. Open the repository's configured `wiki/` directory as a vault.
2. Copy `review.base` into the vault.
3. Enable the Obsidian Bases core plugin.
4. Use the Review queue view to edit `status: review` pages.
5. Publish through the CLI after reviewing content and sources.

Do not make community plugins, Obsidian caches, or workspace layout files part
of the data contract. A different Markdown editor must remain able to operate
the wiki.

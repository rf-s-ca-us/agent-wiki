"""Safe initialization of a new file-backed wiki."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .config import CONFIG_NAME, default_config_document


SCHEMA_TEMPLATE = """# Wiki Schema

This file defines the local rules for this wiki. Agents must read it before
writing. Rules here override the generic workflow in the Agent Skill.

## Canonical data

- Wiki root: `{wiki_dir}/`
- Raw sources: `{raw_dir}/`
- Markdown and raw source files are canonical.
- Search indexes, graphs, databases, and rendered views are derived data.

## Page types

- `source`: one evidence-bearing summary per ingested source.
- `entity`: a specific person, project, paper, product, place, or organization.
- `concept`: one reusable idea, method, or framework.
- `synthesis`: an analysis combining multiple source-backed pages.

## Review workflow

- `inbox`: captured but not compiled.
- `review`: an Agent proposal waiting for human review.
- `published`: accepted knowledge available for normal retrieval.
- `stale`: published knowledge that needs revalidation.

## Local rules

Add domain-specific conventions and human-owned sections here. Mirror rules
that need deterministic discovery in `{config_name}`.
"""

INDEX_TEMPLATE = """# Wiki Index

Human and Agent entry point for this wiki.

## Review queue

Pages with `status: review` await human approval.

## Published pages

Add one short entry for each published page, or generate a derived catalog.
"""

LOG_TEMPLATE = """# Wiki Log

Append material ingest, review, publication, migration, and lint events here.
Git remains the authoritative change history.
"""

PAGE_TEMPLATE = """---
type: concept
title: "Page title"
status: review
tags: []
sources: []
created: YYYY-MM-DD
updated: YYYY-MM-DD
---

# Page title

Write one atomic, source-backed idea here.
"""

REVIEW_BASE = """properties:
  status:
    displayName: Status
  type:
    displayName: Type
  updated:
    displayName: Updated
views:
  - type: table
    name: "Review queue"
    filters:
      and:
        - 'status == "review"'
    order:
      - file.name
      - type
      - updated
      - status
  - type: table
    name: "Needs attention"
    filters:
      or:
        - 'status == "inbox"'
        - 'status == "stale"'
    order:
      - file.name
      - type
      - updated
      - status
  - type: table
    name: "Published"
    filters:
      and:
        - 'status == "published"'
    order:
      - file.name
      - type
      - updated
"""


@dataclass(frozen=True)
class InitResult:
    project_root: Path
    created: tuple[Path, ...]
    skipped: tuple[Path, ...]


def _graph_seeds(wiki_root: Path) -> dict[Path, str]:
    """Graph-layer seeds, copied verbatim from packaged assets.

    Only `ontology.yaml` is canonical; nodes/edges/sqlite/graphml are
    regenerable and the seeded .gitignore keeps the binary ones out of Git.
    """
    assets = Path(__file__).resolve().parent / "assets"
    graph_root = wiki_root / "graph"
    return {
        graph_root / "ontology.yaml": (assets / "ontology.yaml").read_text(encoding="utf-8"),
        graph_root / "README.md": (assets / "graph_README.md").read_text(encoding="utf-8"),
        graph_root / ".gitignore": (assets / "graph_gitignore").read_text(encoding="utf-8"),
    }


def initialize(
    project_root: str | Path,
    *,
    wiki_dir: str = "wiki",
    raw_dir: str = "raw",
    obsidian: bool = False,
    graph: bool = False,
) -> InitResult:
    root = Path(project_root).expanduser().resolve()
    for field_name, value in (("wiki_dir", wiki_dir), ("raw_dir", raw_dir)):
        candidate = Path(value)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError(f"{field_name} must be a relative path inside the project")
    if (root / CONFIG_NAME).exists():
        raise ValueError(f"Refusing to overwrite existing {root / CONFIG_NAME}")

    wiki_root = root / wiki_dir
    raw_root = root / raw_dir
    if wiki_root.is_dir() and any(wiki_root.rglob("*.md")):
        raise ValueError(
            f"Refusing to initialize over an existing wiki: {wiki_root}. "
            "Adopt it through an explicit compatibility migration instead."
        )
    files: dict[Path, str] = {
        root / CONFIG_NAME: json.dumps(
            default_config_document(wiki_dir=wiki_dir, raw_dir=raw_dir),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        wiki_root / "SCHEMA.md": SCHEMA_TEMPLATE.format(
            wiki_dir=wiki_dir,
            raw_dir=raw_dir,
            config_name=CONFIG_NAME,
        ),
        wiki_root / "index.md": INDEX_TEMPLATE,
        wiki_root / "log.md": LOG_TEMPLATE,
        wiki_root / ".page-template.md": PAGE_TEMPLATE,
    }
    if obsidian:
        files[wiki_root / "review.base"] = REVIEW_BASE
    if graph:
        files.update(_graph_seeds(wiki_root))

    directories = [
        root,
        wiki_root,
        raw_root,
        raw_root / "assets",
        *(wiki_root / name for name in ("sources", "entities", "concepts", "synthesis")),
        *([wiki_root / "graph"] if graph else []),
    ]
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)

    created: list[Path] = []
    skipped: list[Path] = []
    for path, content in files.items():
        if path.exists():
            skipped.append(path)
            continue
        path.write_text(content, encoding="utf-8")
        created.append(path)

    return InitResult(root, tuple(created), tuple(skipped))

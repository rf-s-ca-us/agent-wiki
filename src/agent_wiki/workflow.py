"""Safe filesystem transitions for the human review workflow."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .config import WikiConfig
from .frontmatter import parse, set_scalar
from .lint import lint


TYPE_DIRECTORIES = {
    "source": "sources",
    "entity": "entities",
    "concept": "concepts",
    "synthesis": "synthesis",
}


@dataclass(frozen=True)
class Transition:
    path: Path
    previous_status: str | None
    status: str


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _safe_destination(config: WikiConfig, relative_path: str | Path, *, must_exist: bool = False) -> Path:
    relative = Path(relative_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("proposal destination must be a relative path inside the wiki")
    if relative.suffix.lower() != ".md":
        raise ValueError("proposal destination must end in .md")
    if not relative.parts or relative.parts[0] not in config.content_directories:
        allowed = ", ".join(config.content_directories)
        raise ValueError(f"proposal destination must start with one of: {allowed}")
    target = config.wiki_root / relative
    if must_exist and not target.is_file():
        raise ValueError(f"page does not exist: {target}")
    return target


def propose(config: WikiConfig, draft: str | Path, destination: str | Path) -> Transition:
    draft_path = Path(draft).expanduser().resolve()
    if not draft_path.is_file():
        raise ValueError(f"draft does not exist: {draft_path}")
    target = _safe_destination(config, destination)
    if target.exists():
        raise ValueError(f"refusing to overwrite existing page: {target}")

    text = draft_path.read_text(encoding="utf-8")
    parsed = parse(text)
    if not parsed.present or parsed.malformed:
        raise ValueError("draft must contain valid YAML frontmatter")
    page_type = str(parsed.values.get("type", ""))
    expected_directory = TYPE_DIRECTORIES.get(page_type)
    if expected_directory and Path(destination).parts[0] != expected_directory:
        raise ValueError(f"type {page_type!r} belongs in {expected_directory}/")

    updated = set_scalar(text, "status", "review")
    metadata = parse(updated).values
    required = list(config.required_frontmatter)
    if page_type == "source":
        required.extend(config.source_required_frontmatter)
    elif page_type:
        required.append("sources")
    missing = sorted(
        {field for field in required if field not in metadata or metadata[field] in (None, "", [])}
    )
    if missing:
        raise ValueError(f"draft is missing required frontmatter: {', '.join(missing)}")

    _atomic_write(target, updated)
    return Transition(target, str(parsed.values.get("status")) if parsed.values.get("status") else None, "review")


def review(config: WikiConfig, relative_path: str | Path) -> Transition:
    """Move an existing page back to `review` after a surgical edit.

    Deliberately narrow: it rewrites one frontmatter scalar and never touches
    the body. `propose` replaces a whole file, so using it on an existing page
    would silently discard human edits — that is why it refuses to overwrite.
    """
    target = _safe_destination(config, relative_path, must_exist=True)
    text = target.read_text(encoding="utf-8")
    parsed = parse(text)
    if not parsed.present or parsed.malformed:
        raise ValueError(f"page has no usable frontmatter: {target}")

    previous = str(parsed.values.get("status")) if parsed.values.get("status") else None
    if previous == "review":
        raise ValueError(f"page is already in review: {target}")
    if "review" not in config.status_values:
        raise ValueError("this repository does not declare a 'review' status")

    updated = set_scalar(text, "status", "review")
    if parse(updated).body != parsed.body:
        raise ValueError("refusing to write: the body would change")
    _atomic_write(target, updated)
    return Transition(target, previous, "review")


def publish(config: WikiConfig, relative_path: str | Path) -> Transition:
    path = _safe_destination(config, relative_path)
    if not path.is_file():
        raise ValueError(f"page does not exist: {path}")
    original = path.read_text(encoding="utf-8")
    parsed = parse(original)
    previous = parsed.values.get("status")
    if previous != "review":
        raise ValueError(f"only status 'review' can be published; current status is {previous!r}")

    updated = set_scalar(original, "status", "published")
    _atomic_write(path, updated)
    blockers = [
        finding
        for finding in lint(config)
        if finding.path == path
        and (finding.severity == "error" or finding.code == "human-action-required")
    ]
    if blockers:
        _atomic_write(path, original)
        details = "; ".join(f"{item.code}: {item.message}" for item in blockers)
        raise ValueError(f"publication blocked: {details}")
    return Transition(path, str(previous), "published")

"""Wiki configuration, target resolution, and workspace discovery."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


CONFIG_NAME = ".agent-wiki.json"
CONFIG_VERSION = 1
DISCOVERY_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "__pycache__",
    "archive",
    "build",
    "dist",
    "node_modules",
    "vendor",
}


@dataclass(frozen=True)
class HumanOwnedSection:
    heading: str
    placeholder: str = ""


@dataclass(frozen=True)
class WikiConfig:
    project_root: Path
    wiki_root: Path
    raw_root: Path
    config_path: Path | None = None
    schema_version: int = CONFIG_VERSION
    required_frontmatter: tuple[str, ...] = ("type", "title", "tags", "created", "updated")
    source_required_frontmatter: tuple[str, ...] = ("raw", "ingested")
    # source 页至少要满足其中一组(整组齐全)。空 = 不做这项检查。
    source_one_of_frontmatter: tuple[tuple[str, ...], ...] = ()
    # 非 source 页的必填。默认 ("sources",):知识必须能指回某份原始资料。
    non_source_required_frontmatter: tuple[str, ...] = ("sources",)
    status_values: tuple[str, ...] = ("inbox", "review", "published", "stale")
    content_directories: tuple[str, ...] = ("sources", "entities", "concepts", "synthesis")
    human_owned_sections: tuple[HumanOwnedSection, ...] = field(default_factory=tuple)
    soft_line_cap: int = 400
    hard_line_cap: int = 800

    @property
    def label(self) -> str:
        return self.project_root.name or str(self.project_root)

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "project_root": str(self.project_root),
            "wiki_root": str(self.wiki_root),
            "raw_root": str(self.raw_root),
            "config_path": str(self.config_path) if self.config_path else None,
            "required_frontmatter": list(self.required_frontmatter),
            "source_required_frontmatter": list(self.source_required_frontmatter),
            "source_one_of_frontmatter": [list(group) for group in self.source_one_of_frontmatter],
            "non_source_required_frontmatter": list(self.non_source_required_frontmatter),
            "status_values": list(self.status_values),
            "content_directories": list(self.content_directories),
            "human_owned_sections": [
                {"heading": item.heading, "placeholder": item.placeholder}
                for item in self.human_owned_sections
            ],
            "soft_line_cap": self.soft_line_cap,
            "hard_line_cap": self.hard_line_cap,
        }


def default_config_document(wiki_dir: str = "wiki", raw_dir: str = "raw") -> dict[str, Any]:
    """Return defaults for newly initialized wikis.

    New wikis opt into review status. Compatibility discovery for existing
    wikis does not require it.
    """
    return {
        "schema_version": CONFIG_VERSION,
        "wiki_dir": wiki_dir,
        "raw_dir": raw_dir,
        "required_frontmatter": ["type", "title", "status", "tags", "created", "updated"],
        "source_required_frontmatter": ["raw", "ingested"],
        "source_one_of_frontmatter": [],
        "non_source_required_frontmatter": ["sources"],
        "status_values": ["inbox", "review", "published", "stale"],
        "content_directories": ["sources", "entities", "concepts", "synthesis"],
        "human_owned_sections": [],
        "soft_line_cap": 400,
        "hard_line_cap": 800,
    }


def _safe_config_path(project_root: Path, value: object, field_name: str) -> Path:
    relative = Path(str(value))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"{field_name} must be a relative path inside the project")
    resolved = (project_root / relative).resolve()
    try:
        resolved.relative_to(project_root)
    except ValueError as exc:
        raise ValueError(f"{field_name} resolves outside the project") from exc
    return resolved


def load_config(path: Path) -> WikiConfig:
    config_path = path.resolve()
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {config_path}: {exc}") from exc

    version = payload.get("schema_version", CONFIG_VERSION)
    if version != CONFIG_VERSION:
        raise ValueError(
            f"Unsupported schema_version {version!r} in {config_path}; "
            f"this release supports {CONFIG_VERSION}"
        )

    project_root = config_path.parent
    wiki_root = _safe_config_path(project_root, payload.get("wiki_dir", "wiki"), "wiki_dir")
    raw_root = _safe_config_path(project_root, payload.get("raw_dir", "raw"), "raw_dir")
    human_sections = tuple(
        HumanOwnedSection(str(item["heading"]), str(item.get("placeholder", "")))
        for item in payload.get("human_owned_sections", [])
        if isinstance(item, dict) and item.get("heading")
    )

    return WikiConfig(
        project_root=project_root,
        wiki_root=wiki_root,
        raw_root=raw_root,
        config_path=config_path,
        schema_version=version,
        required_frontmatter=tuple(payload.get("required_frontmatter", WikiConfig.required_frontmatter)),
        source_required_frontmatter=tuple(
            payload.get("source_required_frontmatter", WikiConfig.source_required_frontmatter)
        ),
        source_one_of_frontmatter=tuple(
            tuple(str(field) for field in group)
            for group in payload.get("source_one_of_frontmatter", ())
            if group
        ),
        non_source_required_frontmatter=tuple(
            payload.get("non_source_required_frontmatter", WikiConfig.non_source_required_frontmatter)
        ),
        status_values=tuple(payload.get("status_values", WikiConfig.status_values)),
        content_directories=tuple(payload.get("content_directories", WikiConfig.content_directories)),
        human_owned_sections=human_sections,
        soft_line_cap=int(payload.get("soft_line_cap", 400)),
        hard_line_cap=int(payload.get("hard_line_cap", 800)),
    )


def _looks_like_wiki(path: Path) -> bool:
    return path.is_dir() and (
        (path / "SCHEMA.md").is_file()
        or ((path / "index.md").is_file() and (path / "log.md").is_file())
    )


def compatibility_config(wiki_root: Path) -> WikiConfig:
    wiki_root = wiki_root.resolve()
    project_root = wiki_root.parent
    return WikiConfig(
        project_root=project_root,
        wiki_root=wiki_root,
        raw_root=(project_root / "raw").resolve(),
        # Existing schemas are prose and differ by repository. Do not invent
        # type-specific requirements until a repository opts into config v1.
        source_required_frontmatter=(),
    )


def resolve_target(target: str | Path) -> WikiConfig:
    path = Path(target).expanduser().resolve()
    if path.is_file() and path.name == CONFIG_NAME:
        return load_config(path)

    if path.is_file():
        raise ValueError(f"Expected a project, wiki directory, or {CONFIG_NAME}: {path}")

    direct_config = path / CONFIG_NAME
    if direct_config.is_file():
        return load_config(direct_config)

    if _looks_like_wiki(path):
        parent_config = path.parent / CONFIG_NAME
        if parent_config.is_file():
            loaded = load_config(parent_config)
            if loaded.wiki_root == path:
                return loaded
        return compatibility_config(path)

    child_wiki = path / "wiki"
    if _looks_like_wiki(child_wiki):
        return compatibility_config(child_wiki)

    raise ValueError(f"No wiki found at {path}")


def discover(root: str | Path) -> list[WikiConfig]:
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise ValueError(f"Discovery root is not a directory: {root_path}")

    found: dict[Path, WikiConfig] = {}
    for current, dirs, files in os.walk(root_path):
        dirs[:] = [name for name in dirs if name not in DISCOVERY_SKIP_DIRS and not name.startswith(".tmp")]
        current_path = Path(current)

        if CONFIG_NAME in files:
            config = load_config(current_path / CONFIG_NAME)
            found[config.wiki_root] = config

        if current_path.name == "wiki" and _looks_like_wiki(current_path):
            if current_path not in found:
                parent_config = current_path.parent / CONFIG_NAME
                config = load_config(parent_config) if parent_config.is_file() else compatibility_config(current_path)
                found[config.wiki_root] = config
            dirs[:] = []

    return [found[key] for key in sorted(found, key=lambda item: str(item))]


def unique_configs(configs: Iterable[WikiConfig]) -> list[WikiConfig]:
    result: dict[Path, WikiConfig] = {}
    for config in configs:
        result[config.wiki_root] = config
    return [result[key] for key in sorted(result, key=lambda item: str(item))]

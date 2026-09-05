"""Markdown page collection and link extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .config import WikiConfig
from .frontmatter import Frontmatter, parse


WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
LATIN_RE = re.compile(r"[a-z0-9]+")
CJK_RE = re.compile(r"[\u3400-\u9fff]+")

SKIP_ROOT_FILES = {
    "SCHEMA.md",
    "README.md",
    "index.md",
    "log.md",
    "feedback.md",
    "pending.md",
}
SKIP_ROOT_DIRS = {"graph", "indexes", ".agent-wiki", ".obsidian"}


@dataclass(frozen=True)
class MarkdownLink:
    raw: str
    target: Path


@dataclass(frozen=True)
class Page:
    path: Path
    relative_path: Path
    slug: str
    text: str
    frontmatter: Frontmatter
    wikilinks: tuple[str, ...]
    markdown_links: tuple[MarkdownLink, ...]
    line_count: int

    @property
    def metadata(self) -> dict[str, Any]:
        return self.frontmatter.values

    @property
    def title(self) -> str:
        value = self.metadata.get("title")
        return str(value) if value else self.slug

    @property
    def page_type(self) -> str:
        value = self.metadata.get("type")
        return str(value) if value else "(unset)"

    @property
    def status(self) -> str:
        value = self.metadata.get("status")
        return str(value) if value else "(legacy)"


@dataclass(frozen=True)
class ScanError:
    path: Path
    message: str


def tokenize(text: str) -> list[str]:
    """Tokenize Latin text and CJK character bigrams without dependencies."""
    lowered = text.lower()
    tokens = LATIN_RE.findall(lowered)
    for run in CJK_RE.findall(lowered):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tokens


def _markdown_links(body: str, page_path: Path) -> tuple[MarkdownLink, ...]:
    links: list[MarkdownLink] = []
    for match in MARKDOWN_LINK_RE.finditer(body):
        raw = match.group(1).strip().strip("<>")
        if not raw or raw.startswith(("http://", "https://", "mailto:", "obsidian:", "#")):
            continue
        clean = unquote(raw.split("#", 1)[0].split("?", 1)[0])
        if not clean.lower().endswith(".md"):
            continue
        links.append(MarkdownLink(raw=raw, target=(page_path.parent / clean).resolve()))
    return tuple(links)


def _wikilinks(body: str) -> tuple[str, ...]:
    targets = []
    for match in WIKILINK_RE.finditer(body):
        target = match.group(1).strip()
        if target:
            targets.append(Path(target).stem)
    return tuple(targets)


def _is_content_page(path: Path, wiki_root: Path) -> bool:
    relative = path.relative_to(wiki_root)
    if relative.name.startswith("."):
        return False
    if len(relative.parts) == 1 and relative.name in SKIP_ROOT_FILES:
        return False
    if relative.parts[0] in SKIP_ROOT_DIRS:
        return False
    return True


def scan_pages(config: WikiConfig) -> tuple[list[Page], list[ScanError]]:
    pages: list[Page] = []
    errors: list[ScanError] = []
    if not config.wiki_root.is_dir():
        return pages, [ScanError(config.wiki_root, "wiki directory does not exist")]

    for path in sorted(config.wiki_root.rglob("*.md")):
        if not _is_content_page(path, config.wiki_root):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(ScanError(path, str(exc)))
            continue

        parsed = parse(text)
        pages.append(
            Page(
                path=path.resolve(),
                relative_path=path.relative_to(config.wiki_root),
                slug=path.stem,
                text=text,
                frontmatter=parsed,
                wikilinks=_wikilinks(parsed.body),
                markdown_links=_markdown_links(parsed.body, path),
                line_count=text.count("\n") + 1,
            )
        )
    return pages, errors

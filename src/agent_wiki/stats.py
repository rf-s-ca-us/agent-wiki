"""Size, shape, and link-density summary for one wiki."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import WikiConfig
from .pages import scan_pages


SHARD_PAGE_THRESHOLD = 150
SHARD_INDEX_LINES = 300
SEARCH_PAGE_THRESHOLD = 300
WEEKLY_LINT_PAGE_THRESHOLD = 500


@dataclass(frozen=True)
class WikiStats:
    wiki_root: Path
    pages: int
    lines: int
    words: int
    links: int
    index_lines: int
    by_type: tuple[tuple[str, int], ...]
    by_directory: tuple[tuple[str, int], ...]
    largest: tuple[tuple[int, str], ...]
    hubs: tuple[tuple[str, int], ...]
    soft_line_cap: int = 400
    hard_line_cap: int = 800
    thresholds: tuple[str, ...] = field(default_factory=tuple)

    @property
    def average_lines(self) -> int:
        return self.lines // self.pages if self.pages else 0

    @property
    def average_words(self) -> int:
        return self.words // self.pages if self.pages else 0

    @property
    def link_density(self) -> float:
        return self.links / self.pages if self.pages else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "wiki_root": str(self.wiki_root),
            "pages": self.pages,
            "lines": self.lines,
            "words": self.words,
            "links": self.links,
            "index_lines": self.index_lines,
            "average_lines": self.average_lines,
            "average_words": self.average_words,
            "link_density": round(self.link_density, 2),
            "by_type": [{"type": name, "pages": count} for name, count in self.by_type],
            "by_directory": [{"directory": name, "pages": count} for name, count in self.by_directory],
            "largest": [{"lines": lines, "path": path} for lines, path in self.largest],
            "hubs": [{"slug": slug, "inbound": count} for slug, count in self.hubs],
            "thresholds": list(self.thresholds),
        }


def _thresholds(pages: int, index_lines: int, wiki_root: Path) -> tuple[str, ...]:
    notes: list[str] = []
    sharded = (wiki_root / "indexes").is_dir()
    if pages < 50:
        notes.append("Below the first threshold. A flat structure is fine.")
    elif pages < SHARD_PAGE_THRESHOLD and index_lines < SHARD_INDEX_LINES:
        notes.append("Below the shard threshold. Continue with a single index.md.")
    elif (pages >= SHARD_PAGE_THRESHOLD or index_lines >= SHARD_INDEX_LINES) and not sharded:
        notes.append("At the shard threshold. Split index.md into indexes/<type>.md.")
    if pages >= SEARCH_PAGE_THRESHOLD:
        notes.append("Past 300 pages. Treat `agent-wiki search` as a routine fallback.")
    if pages >= WEEKLY_LINT_PAGE_THRESHOLD:
        notes.append("Past 500 pages. Lint weekly or every N ingests.")
    return tuple(notes)


def stats(config: WikiConfig) -> WikiStats:
    """Summarize one wiki.

    Page selection reuses `scan_pages`, so stats never disagree with lint or
    status about what counts as a content page.
    """
    pages, _ = scan_pages(config)

    index_path = config.wiki_root / "index.md"
    index_lines = 0
    if index_path.is_file():
        try:
            index_lines = index_path.read_text(encoding="utf-8").count("\n") + 1
        except (OSError, UnicodeDecodeError):
            index_lines = 0

    by_type: Counter[str] = Counter()
    by_directory: Counter[str] = Counter()
    inbound: Counter[str] = Counter()
    largest: list[tuple[int, str]] = []
    total_lines = 0
    total_words = 0
    total_links = 0

    for page in pages:
        total_lines += page.line_count
        total_words += len(page.text.split())
        total_links += len(page.wikilinks)
        inbound.update(page.wikilinks)
        by_type[page.page_type] += 1
        parts = page.relative_path.parts
        by_directory[parts[0] if len(parts) > 1 else "(root)"] += 1
        largest.append((page.line_count, str(page.relative_path)))

    largest.sort(reverse=True)

    return WikiStats(
        wiki_root=config.wiki_root,
        pages=len(pages),
        lines=total_lines,
        words=total_words,
        links=total_links,
        index_lines=index_lines,
        by_type=tuple(by_type.most_common()),
        by_directory=tuple(by_directory.most_common()),
        largest=tuple(largest[:10]),
        hubs=tuple(inbound.most_common(10)),
        soft_line_cap=config.soft_line_cap,
        hard_line_cap=config.hard_line_cap,
        thresholds=_thresholds(len(pages), index_lines, config.wiki_root),
    )


def render(result: WikiStats) -> str:
    lines = [
        f"{result.wiki_root}: {result.pages} page(s)",
        f"  lines:    {result.lines:,}    words: {result.words:,}    links: {result.links:,}",
    ]
    if result.pages:
        lines.append(
            f"  average:  {result.average_lines} lines / {result.average_words} words"
            f"    density: {result.link_density:.1f} links per page"
        )
    index_note = "  (shard recommended)" if result.index_lines >= SHARD_INDEX_LINES else ""
    lines.append(f"  index.md: {result.index_lines} lines{index_note}")

    if result.by_type:
        lines.append("  types:    " + ", ".join(f"{name}={count}" for name, count in result.by_type))
    if result.by_directory:
        lines.append("  dirs:     " + ", ".join(f"{name}={count}" for name, count in result.by_directory))

    if result.largest:
        lines.append("  largest:")
        for line_count, path in result.largest:
            flag = ""
            if line_count > result.hard_line_cap:
                flag = "  OVER HARD CAP"
            elif line_count > result.soft_line_cap:
                flag = "  over soft cap"
            lines.append(f"    {line_count:5d}  {path}{flag}")

    if result.hubs:
        lines.append("  hubs:")
        for slug, count in result.hubs:
            lines.append(f"    {count:5d}  [[{slug}]]")

    for note in result.thresholds:
        lines.append(f"  NOTE      {note}")
    return "\n".join(lines)

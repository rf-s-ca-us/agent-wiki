"""Dependency-free BM25 search across one or more wiki roots."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime

from .config import WikiConfig
from .pages import Page, scan_pages, tokenize


@dataclass(frozen=True)
class SearchResult:
    score: float
    config: WikiConfig
    page: Page

    def as_dict(self) -> dict[str, object]:
        return {
            "score": round(self.score, 4),
            "wiki": str(self.config.wiki_root),
            "path": str(self.page.path),
            "relative_path": str(self.page.relative_path),
            "title": self.page.title,
            "type": self.page.page_type,
            "status": self.page.status,
        }


def _date(value: object) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _matches(page: Page, page_type: str | None, tags: tuple[str, ...], since: date | None) -> bool:
    if page_type and page.page_type != page_type:
        return False
    page_tags = page.metadata.get("tags", [])
    if isinstance(page_tags, str):
        page_tags = [page_tags]
    if tags and not set(tags).issubset(set(str(item) for item in page_tags)):
        return False
    if since:
        updated = _date(page.metadata.get("updated"))
        if not updated or updated < since:
            return False
    return True


def _tags(page: Page) -> list[str]:
    values = page.metadata.get("tags", [])
    if isinstance(values, list):
        return [str(item) for item in values]
    if values:
        return [str(values)]
    return []


def search(
    configs: list[WikiConfig],
    query: str,
    *,
    top: int = 10,
    page_type: str | None = None,
    tags: tuple[str, ...] = (),
    since: date | None = None,
) -> list[SearchResult]:
    documents: list[tuple[WikiConfig, Page, list[str]]] = []
    for config in configs:
        pages, _ = scan_pages(config)
        for page in pages:
            if not _matches(page, page_type, tags, since):
                continue
            searchable = " ".join(
                [
                    page.title,
                    page.slug,
                    page.page_type,
                    " ".join(_tags(page)),
                    page.frontmatter.body,
                ]
            )
            documents.append((config, page, tokenize(searchable)))

    query_tokens = tokenize(query)
    if not query_tokens or not documents:
        return []

    document_frequency: Counter[str] = Counter()
    term_frequencies: list[Counter[str]] = []
    lengths: list[int] = []
    for _, _, tokens in documents:
        frequencies = Counter(tokens)
        term_frequencies.append(frequencies)
        lengths.append(len(tokens))
        document_frequency.update(frequencies.keys())

    total = len(documents)
    average_length = sum(lengths) / total if total else 0.0
    scored: list[SearchResult] = []
    for index, (config, page, _) in enumerate(documents):
        score = 0.0
        frequencies = term_frequencies[index]
        for term in query_tokens:
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            doc_frequency = document_frequency[term]
            inverse = math.log(1 + (total - doc_frequency + 0.5) / (doc_frequency + 0.5))
            denominator = frequency + 1.5 * (
                1 - 0.75 + 0.75 * (lengths[index] / average_length if average_length else 1)
            )
            score += inverse * (frequency * 2.5) / denominator
        if score > 0:
            scored.append(SearchResult(score=score, config=config, page=page))

    scored.sort(key=lambda item: (-item.score, str(item.page.path)))
    return scored[:top]


@dataclass(frozen=True)
class LinkResult:
    config: WikiConfig
    page: Page

    def as_dict(self) -> dict[str, object]:
        return {
            "wiki": str(self.config.wiki_root),
            "relative_path": str(self.page.relative_path),
            "title": self.page.title,
            "type": self.page.page_type,
        }


def backlinks(configs, slug: str) -> list[LinkResult]:
    """Pages whose body links to `slug`.

    Wiki links resolve by filename stem, so the slug is matched the same way
    `lint` resolves them — grep would also match frontmatter and code blocks.
    """
    found: list[LinkResult] = []
    for config in configs:
        pages, _ = scan_pages(config)
        for page in pages:
            if slug in page.wikilinks:
                found.append(LinkResult(config=config, page=page))
    return found


def top_linked(configs, limit: int = 10) -> list[tuple[str, int]]:
    """Most-linked-to slugs across the given wikis (the hubs)."""
    inbound: Counter[str] = Counter()
    for config in configs:
        pages, _ = scan_pages(config)
        for page in pages:
            inbound.update(page.wikilinks)
    return inbound.most_common(limit)

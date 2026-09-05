"""Deterministic structural checks for Markdown wiki repositories."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .config import WikiConfig
from .pages import Page, scan_pages

# 连续 2-4 个首字母大写的词。只对拉丁文生效 —— CJK 正文里不会命中,
# 这是继承自旧实现的已知限制,不是本次引入的。
CAPITALIZED_PHRASE_RE = re.compile(r"\b((?:[A-Z][a-zA-Z0-9]+(?:\s+|-)){1,3}[A-Z][a-zA-Z0-9]+)\b")
SUGGEST_STOP_WORDS = {"Section", "Where", "Sources", "Tags", "Type", "Title"}


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    wiki: Path
    path: Path
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "wiki": str(self.wiki),
            "path": str(self.path),
            "message": self.message,
        }


def _missing_fields(page: Page, fields: Iterable[str]) -> list[str]:
    return [
        field
        for field in fields
        if field not in page.metadata or page.metadata[field] in (None, "", [])
    ]


def lint(config: WikiConfig) -> list[Finding]:
    findings: list[Finding] = []
    pages, scan_errors = scan_pages(config)

    if not (config.wiki_root / "SCHEMA.md").is_file():
        findings.append(
            Finding("warning", "missing-schema", config.wiki_root, config.wiki_root, "SCHEMA.md is missing")
        )

    for error in scan_errors:
        findings.append(Finding("error", "read-error", config.wiki_root, error.path, error.message))

    slug_paths: dict[str, list[Path]] = defaultdict(list)
    inbound: Counter[str] = Counter()
    for page in pages:
        slug_paths[page.slug].append(page.relative_path)
        inbound.update(page.wikilinks)

    for slug, paths in sorted(slug_paths.items()):
        if len(paths) > 1:
            findings.append(
                Finding(
                    "error",
                    "duplicate-slug",
                    config.wiki_root,
                    config.wiki_root,
                    f"{slug!r} is used by: {', '.join(str(path) for path in paths)}",
                )
            )

    all_slugs = set(slug_paths)
    for page in pages:
        if not page.frontmatter.present:
            findings.append(
                Finding("error", "missing-frontmatter", config.wiki_root, page.path, "YAML frontmatter is missing")
            )
        elif page.frontmatter.malformed:
            findings.append(
                Finding("error", "malformed-frontmatter", config.wiki_root, page.path, "top-level YAML is malformed")
            )

        required = list(config.required_frontmatter)
        if page.page_type == "source":
            required.extend(config.source_required_frontmatter)
        elif page.page_type != "(unset)":
            required.extend(config.non_source_required_frontmatter)
        missing = _missing_fields(page, required)
        if missing:
            findings.append(
                Finding(
                    "error",
                    "missing-field",
                    config.wiki_root,
                    page.path,
                    f"missing required frontmatter: {', '.join(sorted(set(missing)))}",
                )
            )

        if page.page_type == "source" and config.source_one_of_frontmatter:
            groups = config.source_one_of_frontmatter
            if not any(not _missing_fields(page, group) for group in groups):
                options = " | ".join("+".join(group) for group in groups)
                findings.append(
                    Finding(
                        "error",
                        "missing-alternative",
                        config.wiki_root,
                        page.path,
                        f"source page needs one complete group of: {options}",
                    )
                )

        status = page.metadata.get("status")
        if status and str(status) not in config.status_values:
            findings.append(
                Finding(
                    "error",
                    "invalid-status",
                    config.wiki_root,
                    page.path,
                    f"status {status!r} is not one of {', '.join(config.status_values)}",
                )
            )

        if page.line_count > config.hard_line_cap:
            findings.append(
                Finding(
                    "error",
                    "hard-line-cap",
                    config.wiki_root,
                    page.path,
                    f"{page.line_count} lines exceeds hard cap {config.hard_line_cap}",
                )
            )
        elif page.line_count > config.soft_line_cap:
            findings.append(
                Finding(
                    "warning",
                    "soft-line-cap",
                    config.wiki_root,
                    page.path,
                    f"{page.line_count} lines exceeds soft cap {config.soft_line_cap}",
                )
            )

        for target in sorted(set(page.wikilinks)):
            if target not in all_slugs:
                findings.append(
                    Finding(
                        "error",
                        "broken-wikilink",
                        config.wiki_root,
                        page.path,
                        f"[[{target}]] does not resolve to a page",
                    )
                )
        for link in page.markdown_links:
            if not link.target.is_file():
                findings.append(
                    Finding(
                        "error",
                        "broken-markdown-link",
                        config.wiki_root,
                        page.path,
                        f"Markdown link {link.raw!r} does not resolve",
                    )
                )

        if not inbound[page.slug]:
            findings.append(
                Finding("warning", "orphan", config.wiki_root, page.path, "page has no inbound content links")
            )

        if page.page_type == "source":
            raw_value = page.metadata.get("raw")
            if raw_value:
                raw_path = Path(str(raw_value))
                candidate = raw_path if raw_path.is_absolute() else config.project_root / raw_path
                if not candidate.is_file():
                    findings.append(
                        Finding(
                            "error",
                            "missing-raw-source",
                            config.wiki_root,
                            page.path,
                            f"raw source does not exist: {raw_value}",
                        )
                    )

        for section in config.human_owned_sections:
            if section.heading not in page.frontmatter.body:
                continue
            if section.placeholder and section.placeholder in page.frontmatter.body:
                findings.append(
                    Finding(
                        "notice",
                        "human-action-required",
                        config.wiki_root,
                        page.path,
                        f"human-owned section is waiting: {section.heading}",
                    )
                )

    order = {"error": 0, "warning": 1, "notice": 2}
    return sorted(findings, key=lambda item: (order[item.severity], str(item.path), item.code))


def summary(findings: Iterable[Finding]) -> dict[str, int]:
    counts = Counter(item.severity for item in findings)
    return {"errors": counts["error"], "warnings": counts["warning"], "notices": counts["notice"]}


def suggest_pages(config: WikiConfig, minimum: int = 5) -> list[dict[str, object]]:
    """Capitalized phrases that appear across many pages but have no page.

    A gap-finder, not a lint rule: it proposes candidates for the human to
    judge and never creates anything.
    """
    pages, _ = scan_pages(config)
    phrase_pages: dict[str, set[str]] = defaultdict(set)
    for page in pages:
        for match in CAPITALIZED_PHRASE_RE.finditer(page.frontmatter.body):
            phrase_pages[match.group(1).strip()].add(page.slug)

    titles = {str(page.metadata.get("title", "")).lower() for page in pages}
    slugs = {page.slug.lower().replace("-", " ") for page in pages}

    candidates = [
        {"phrase": phrase, "page_count": len(owners), "pages": sorted(owners)[:5]}
        for phrase, owners in phrase_pages.items()
        if len(owners) >= minimum
        and phrase.lower() not in titles
        and phrase.lower() not in slugs
        and phrase.split()[0] not in SUGGEST_STOP_WORDS
    ]
    candidates.sort(key=lambda item: (-item["page_count"], item["phrase"]))
    return candidates

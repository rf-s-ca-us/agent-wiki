"""Human review and collection status summaries."""

from __future__ import annotations

from collections import Counter

from .config import WikiConfig
from .pages import scan_pages


def wiki_status(config: WikiConfig) -> dict[str, object]:
    pages, errors = scan_pages(config)
    by_type = Counter(page.page_type for page in pages)
    by_status = Counter(page.status for page in pages)
    review = []
    human_actions = []

    for page in pages:
        if page.status in {"inbox", "review", "stale"}:
            review.append(
                {
                    "path": str(page.path),
                    "relative_path": str(page.relative_path),
                    "title": page.title,
                    "status": page.status,
                }
            )
        for section in config.human_owned_sections:
            if section.heading not in page.frontmatter.body:
                continue
            if section.placeholder and section.placeholder in page.frontmatter.body:
                human_actions.append(
                    {
                        "path": str(page.path),
                        "relative_path": str(page.relative_path),
                        "title": page.title,
                        "section": section.heading,
                    }
                )

    return {
        "project_root": str(config.project_root),
        "wiki_root": str(config.wiki_root),
        "configured": config.config_path is not None,
        "pages": len(pages),
        "by_type": dict(sorted(by_type.items())),
        "by_status": dict(sorted(by_status.items())),
        "review_queue": review,
        "human_actions": human_actions,
        "scan_errors": [{"path": str(item.path), "message": item.message} for item in errors],
    }

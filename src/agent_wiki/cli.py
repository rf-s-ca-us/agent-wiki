"""Command-line interface for agent-wiki."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from typing import Sequence

from . import __version__
from .config import WikiConfig, discover, resolve_target, unique_configs
from .doctor import doctor
from .initializer import initialize
from .lint import lint, summary
from .search import search
from .status import wiki_status
from .workflow import propose, publish


def _json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _configs(paths: Sequence[str], recursive: bool) -> list[WikiConfig]:
    targets = list(paths) or ["."]
    configs: list[WikiConfig] = []
    for target in targets:
        configs.extend(discover(target) if recursive else [resolve_target(target)])
    return unique_configs(configs)


def _cmd_init(args: argparse.Namespace) -> int:
    result = initialize(args.path, wiki_dir=args.wiki_dir, raw_dir=args.raw_dir, obsidian=args.obsidian)
    print(f"Initialized agent-wiki project: {result.project_root}")
    for path in result.created:
        print(f"  created  {path.relative_to(result.project_root)}")
    for path in result.skipped:
        print(f"  kept     {path.relative_to(result.project_root)}")
    return 0


def _cmd_discover(args: argparse.Namespace) -> int:
    configs = discover(args.path)
    if args.json:
        _json([config.as_dict() for config in configs])
    elif not configs:
        print("No wikis found.")
    else:
        for config in configs:
            marker = "configured" if config.config_path else "compatibility"
            print(f"{config.wiki_root}\t{marker}")
    return 0


def _cmd_lint(args: argparse.Namespace) -> int:
    configs = _configs(args.paths, args.recursive)
    records = []
    total_errors = 0
    total_warnings = 0
    for config in configs:
        findings = lint(config)
        counts = summary(findings)
        total_errors += counts["errors"]
        total_warnings += counts["warnings"]
        records.append(
            {
                "wiki": str(config.wiki_root),
                "summary": counts,
                "findings": [item.as_dict() for item in findings],
            }
        )

    if args.json:
        _json(records)
    else:
        for record in records:
            counts = record["summary"]
            print(
                f"{record['wiki']}: "
                f"{counts['errors']} error(s), {counts['warnings']} warning(s), "
                f"{counts['notices']} notice(s)"
            )
            for item in record["findings"]:
                print(f"  {item['severity'].upper():7} {item['code']:24} {item['path']}: {item['message']}")

    if total_errors or (args.strict and total_warnings):
        return 1
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    configs = _configs(args.paths, args.recursive)
    since = None
    if args.since:
        try:
            since = datetime.strptime(args.since, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError("--since must use YYYY-MM-DD") from exc
    results = search(
        configs,
        args.query,
        top=args.top,
        page_type=args.page_type,
        tags=tuple(args.tag),
        since=since,
    )
    if args.json:
        _json([item.as_dict() for item in results])
    elif not results:
        print("No matches.")
    else:
        for item in results:
            print(
                f"{item.score:7.3f}  [{item.page.page_type}] {item.page.title}\n"
                f"         {item.page.path}"
            )
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    configs = _configs(args.paths, args.recursive)
    records = [wiki_status(config) for config in configs]
    if args.json:
        _json(records)
        return 0

    for record in records:
        print(f"{record['wiki_root']}: {record['pages']} page(s)")
        types = ", ".join(f"{key}={value}" for key, value in record["by_type"].items()) or "none"
        statuses = ", ".join(f"{key}={value}" for key, value in record["by_status"].items()) or "none"
        print(f"  types:    {types}")
        print(f"  statuses: {statuses}")
        print(f"  review queue: {len(record['review_queue'])}")
        print(f"  human actions: {len(record['human_actions'])}")
        for item in record["review_queue"]:
            print(f"    {item['status']:9} {item['relative_path']}")
        for item in record["human_actions"]:
            print(f"    human     {item['relative_path']} — {item['section']}")
    return 0


def _cmd_propose(args: argparse.Namespace) -> int:
    config = resolve_target(args.target)
    result = propose(config, args.draft, args.to)
    print(f"Staged for review: {result.path}")
    return 0


def _cmd_publish(args: argparse.Namespace) -> int:
    config = resolve_target(args.target)
    result = publish(config, args.page)
    print(f"Published: {result.path}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    configs = _configs(args.paths, args.recursive)
    records = []
    errors = 0
    for config in configs:
        findings = doctor(config)
        errors += sum(item.severity == "error" for item in findings)
        records.append(
            {
                "wiki": str(config.wiki_root),
                "findings": [item.as_dict() for item in findings],
            }
        )
    if args.json:
        _json(records)
    else:
        for record in records:
            print(f"{record['wiki']}:")
            if not record["findings"]:
                print("  OK      canonical files are covered by Git")
            for item in record["findings"]:
                print(f"  {item['severity'].upper():7} {item['code']:24} {item['path']}: {item['message']}")
    return 1 if errors else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-wiki",
        description="Local-first Markdown wiki tooling for humans and agents.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Safely initialize a new wiki project.")
    init_parser.add_argument("path", nargs="?", default=".")
    init_parser.add_argument("--wiki-dir", default="wiki")
    init_parser.add_argument("--raw-dir", default="raw")
    init_parser.add_argument("--obsidian", action="store_true", help="Create an Obsidian review Base.")
    init_parser.set_defaults(func=_cmd_init)

    discover_parser = subparsers.add_parser("discover", help="Find wiki roots below a directory.")
    discover_parser.add_argument("path", nargs="?", default=".")
    discover_parser.add_argument("--json", action="store_true")
    discover_parser.set_defaults(func=_cmd_discover)

    lint_parser = subparsers.add_parser("lint", help="Run deterministic structural checks.")
    lint_parser.add_argument("paths", nargs="*")
    lint_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    lint_parser.add_argument("--strict", action="store_true", help="Treat warnings as a failing result.")
    lint_parser.add_argument("--json", action="store_true")
    lint_parser.set_defaults(func=_cmd_lint)

    search_parser = subparsers.add_parser("search", help="BM25 search across one or more wikis.")
    search_parser.add_argument("query")
    search_parser.add_argument("paths", nargs="*")
    search_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    search_parser.add_argument("--top", type=int, default=10)
    search_parser.add_argument("--type", dest="page_type")
    search_parser.add_argument("--tag", action="append", default=[])
    search_parser.add_argument("--since")
    search_parser.add_argument("--json", action="store_true")
    search_parser.set_defaults(func=_cmd_search)

    status_parser = subparsers.add_parser("status", help="Show review and human-action queues.")
    status_parser.add_argument("paths", nargs="*")
    status_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    status_parser.add_argument("--json", action="store_true")
    status_parser.set_defaults(func=_cmd_status)

    propose_parser = subparsers.add_parser("propose", help="Stage a new Markdown page for human review.")
    propose_parser.add_argument("draft", help="Path to a complete Markdown draft.")
    propose_parser.add_argument("--to", required=True, help="Relative destination such as concepts/example.md.")
    propose_parser.add_argument("--target", default=".", help="Wiki project or wiki directory.")
    propose_parser.set_defaults(func=_cmd_propose)

    publish_parser = subparsers.add_parser("publish", help="Publish one reviewed page after validation.")
    publish_parser.add_argument("page", help="Relative path such as concepts/example.md.")
    publish_parser.add_argument("--target", default=".", help="Wiki project or wiki directory.")
    publish_parser.set_defaults(func=_cmd_publish)

    doctor_parser = subparsers.add_parser("doctor", help="Check Git coverage and durability invariants.")
    doctor_parser.add_argument("paths", nargs="*")
    doctor_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    doctor_parser.add_argument("--json", action="store_true")
    doctor_parser.set_defaults(func=_cmd_doctor)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (OSError, ValueError) as exc:
        print(f"agent-wiki: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

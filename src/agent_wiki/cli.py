"""Command-line interface for agent-wiki."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from . import __version__
from .config import WikiConfig, discover, resolve_target, unique_configs
from .doctor import doctor
from .initializer import initialize
from .lint import lint, suggest_pages, summary
from .search import backlinks, search, top_linked
from .stats import render as render_stats, stats
from .status import wiki_status
from .usage import (
    append_event,
    count_by,
    filter_since,
    funnel,
    last_seen,
    load_events,
    queries,
    render_funnel,
    render_queries,
)
from .workflow import propose, publish, review


def _json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _configs(paths: Sequence[str], recursive: bool) -> list[WikiConfig]:
    targets = list(paths) or ["."]
    configs: list[WikiConfig] = []
    for target in targets:
        configs.extend(discover(target) if recursive else [resolve_target(target)])
    return unique_configs(configs)


def _cmd_init(args: argparse.Namespace) -> int:
    result = initialize(args.path, wiki_dir=args.wiki_dir, raw_dir=args.raw_dir,
                        obsidian=args.obsidian, graph=args.graph)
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

    if getattr(args, "suggest_pages", False):
        for config in configs:
            candidates = suggest_pages(config, args.suggest_min)
            if not candidates:
                print(f"{config.wiki_root}: no recurring phrase lacks a page.")
                continue
            print(f"{config.wiki_root}: {len(candidates)} phrase(s) worth a page")
            for item in candidates:
                print(f"  {item['page_count']:5d}  {item['phrase']}  ({', '.join(item['pages'])})")

    if total_errors or (args.strict and total_warnings):
        return 1
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    configs = _configs(args.paths, args.recursive)
    if args.backlinks:
        results = backlinks(configs, args.backlinks)
        if args.json:
            _json([item.as_dict() for item in results])
        elif not results:
            print(f"No pages link to [[{args.backlinks}]].")
        else:
            print(f"Pages linking to [[{args.backlinks}]] ({len(results)}):")
            for item in results:
                print(f"  {item.page.title}  ({item.page.relative_path})")
        return 0
    if args.top_linked:
        hubs = top_linked(configs, args.top_linked)
        if args.json:
            _json([{"slug": slug, "inbound": count} for slug, count in hubs])
        elif not hubs:
            print("No wiki links found.")
        else:
            print(f"Top {len(hubs)} most-linked-to pages (hubs):")
            for slug, count in hubs:
                print(f"  {count:5d}  [[{slug}]]")
        return 0
    return _cmd_search_bm25(args)


def _cmd_search_bm25(args: argparse.Namespace) -> int:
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


def _cmd_graph(args: argparse.Namespace) -> int:
    from .graph import MissingGraphDependency  # imported lazily: optional extra

    config = resolve_target(args.target)
    try:
        if args.graph_command == "extract":
            from .graph import compile_graph

            formats = [name.strip() for name in args.formats.split(",") if name.strip()]
            result = compile_graph(config.wiki_root, formats=formats)
            if args.json:
                _json(result)
            else:
                print(f"{result['wiki_root']}: {result['nodes']} node(s), {result['edges']} edge(s)"
                      f" -> {result['out_dir']}")
                for predicate, count in result["by_predicate"].items():
                    print(f"  {predicate:22} {count}")
            return 0

        if args.graph_command == "lint":
            from .graph import finding_count, graph_lint
            from .graph.lint import render_text

            findings = graph_lint(config.wiki_root)
            if args.json:
                _json(findings)
            else:
                print(render_text(findings))
            return 1 if finding_count(findings) else 0

        from .graph import render_query, run_query

        # 惰性取值:每个子命令只有自己的参数存在于 Namespace 上
        builders = {
            "neighbors": lambda: {"node": args.node},
            "edges": lambda: {"subject": args.subject, "predicate": args.predicate},
            "path": lambda: {"from": getattr(args, "from"), "to": args.to, "max_depth": args.max_depth},
            "facts": lambda: {"about": args.about},
        }
        options = builders[args.graph_command]()
        result = run_query(config.wiki_root, args.graph_command, **options)
        if args.json:
            _json(result)
        else:
            print(render_query(result, args.graph_command))
        return 0
    except MissingGraphDependency as exc:
        print(f"agent-wiki: {exc}", file=sys.stderr)
        return 3
    except (FileNotFoundError, ValueError) as exc:
        print(f"agent-wiki: {exc}", file=sys.stderr)
        return 2


def _cmd_stats(args: argparse.Namespace) -> int:
    configs = _configs(args.paths, args.recursive)
    results = [stats(config) for config in configs]
    if args.json:
        _json([result.as_dict() for result in results])
        return 0
    for result in results:
        print(render_stats(result))
    return 0


def _cmd_propose(args: argparse.Namespace) -> int:
    config = resolve_target(args.target)
    result = propose(config, args.draft, args.to)
    print(f"Staged for review: {result.path}")
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    config = resolve_target(args.target)
    result = review(config, args.page)
    print(f"Back to review: {result.path}")
    return 0


def _cmd_publish(args: argparse.Namespace) -> int:
    config = resolve_target(args.target)
    result = publish(config, args.page)
    print(f"Published: {result.path}")
    return 0


def _cmd_usage(args: argparse.Namespace) -> int:
    path = Path(args.log) if args.log else None
    events = load_events(path)
    if args.last:
        events = filter_since(events, args.last)
    if args.funnel:
        result = funnel(events)
        if args.json:
            _json(result)
        else:
            print(render_funnel(result))
        return 0
    if args.queries:
        result = queries(events)
        if args.json:
            _json(result)
        else:
            print(render_queries(result))
        return 0
    field = {"wiki": "target", "cmd": "cmd", "month": "month"}[args.by]
    counts = count_by(events, field)
    if args.json:
        payload: dict[str, object] = {"events": len(events), "by": counts}
        if args.by == "wiki":
            payload["last_seen"] = last_seen(events, field)
        _json(payload)
        return 0
    label = {"wiki": "wiki", "cmd": "subcommand", "month": "month"}[args.by]
    print(f"{len(events)} event(s) by {label}" + (f", last {args.last}" if args.last else ""))
    if not counts:
        print("  (no usage recorded yet)")
        return 0
    endings = last_seen(events, field) if args.by == "wiki" else {}
    for key, count in counts.items():
        suffix = f"    last {endings[key]}" if key in endings else ""
        print(f"  {count:5d}  {key or '(no target)'}{suffix}")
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
    init_parser.add_argument("--graph", action="store_true",
                             help="Also seed the optional typed-graph layer (ontology + README + .gitignore).")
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
    lint_parser.add_argument("--suggest-pages", dest="suggest_pages", action="store_true",
                             help="Also surface recurring phrases that lack a page.")
    lint_parser.add_argument("--suggest-min", dest="suggest_min", type=int, default=5,
                             help="Minimum pages a phrase must appear in (default: 5).")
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
    search_parser.add_argument("--backlinks", help="List pages linking to this slug; ignores the query.")
    search_parser.add_argument("--top-linked", dest="top_linked", type=int,
                               help="Show the N most-linked-to pages; ignores the query.")
    search_parser.set_defaults(func=_cmd_search)

    status_parser = subparsers.add_parser("status", help="Show review and human-action queues.")
    status_parser.add_argument("paths", nargs="*")
    status_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    status_parser.add_argument("--json", action="store_true")
    status_parser.set_defaults(func=_cmd_status)

    stats_parser = subparsers.add_parser("stats", help="Show size, shape, and link density.")
    stats_parser.add_argument("paths", nargs="*")
    stats_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    stats_parser.add_argument("--json", action="store_true")
    stats_parser.set_defaults(func=_cmd_stats)

    # --target / --json 挂在共享 parent 上,子命令前后都能写
    graph_common = argparse.ArgumentParser(add_help=False)
    graph_common.add_argument("--target", default=".", help="Wiki project or wiki directory.")
    graph_common.add_argument("--json", action="store_true")

    graph_parser = subparsers.add_parser(
        "graph", parents=[graph_common], help="Compile, lint, or query the typed graph layer."
    )
    graph_sub = graph_parser.add_subparsers(dest="graph_command", required=True)

    graph_extract = graph_sub.add_parser("extract", parents=[graph_common],
                                         help="Rebuild nodes/edges/sqlite/graphml from Markdown.")
    graph_extract.add_argument("--formats", default="jsonl,sqlite,graphml")

    graph_sub.add_parser("lint", parents=[graph_common], help="Check typed edges against the ontology.")

    graph_neighbors = graph_sub.add_parser("neighbors", parents=[graph_common])
    graph_neighbors.add_argument("--node", required=True)

    graph_edges = graph_sub.add_parser("edges", parents=[graph_common])
    graph_edges.add_argument("--subject", required=True)
    graph_edges.add_argument("--predicate")

    graph_path = graph_sub.add_parser("path", parents=[graph_common])
    graph_path.add_argument("--from", dest="from", required=True)
    graph_path.add_argument("--to", required=True)
    graph_path.add_argument("--max-depth", dest="max_depth", type=int, default=6)

    graph_facts = graph_sub.add_parser("facts", parents=[graph_common])
    graph_facts.add_argument("--about", required=True)

    graph_parser.set_defaults(func=_cmd_graph)

    propose_parser = subparsers.add_parser("propose", help="Stage a new Markdown page for human review.")
    propose_parser.add_argument("draft", help="Path to a complete Markdown draft.")
    propose_parser.add_argument("--to", required=True, help="Relative destination such as concepts/example.md.")
    propose_parser.add_argument("--target", default=".", help="Wiki project or wiki directory.")
    propose_parser.set_defaults(func=_cmd_propose)

    review_parser = subparsers.add_parser(
        "review", help="Send an edited page back to review (frontmatter only; never touches the body)."
    )
    review_parser.add_argument("page", help="Relative path such as concepts/example.md.")
    review_parser.add_argument("--target", default=".", help="Wiki project or wiki directory.")
    review_parser.set_defaults(func=_cmd_review)

    publish_parser = subparsers.add_parser("publish", help="Publish one reviewed page after validation.")
    publish_parser.add_argument("page", help="Relative path such as concepts/example.md.")
    publish_parser.add_argument("--target", default=".", help="Wiki project or wiki directory.")
    publish_parser.set_defaults(func=_cmd_publish)

    usage_parser = subparsers.add_parser(
        "usage",
        help="Aggregate local usage events (observational only; counts CLI calls, not page reads).",
    )
    usage_parser.add_argument("--by", choices=["wiki", "cmd", "month"], default="cmd",
                              help="Group events by target wiki, subcommand, or month.")
    usage_parser.add_argument("--last", help="Only count events newer than this, e.g. 90d.")
    usage_parser.add_argument("--funnel", action="store_true",
                              help="propose → publish conversion, joined by page slug.")
    usage_parser.add_argument("--queries", action="store_true",
                              help="Frequency of successful search queries and their terms.")
    usage_parser.add_argument("--log", help="Read this usage.jsonl instead of the default location.")
    usage_parser.add_argument("--json", action="store_true")
    usage_parser.set_defaults(func=_cmd_usage)

    doctor_parser = subparsers.add_parser("doctor", help="Check Git coverage and durability invariants.")
    doctor_parser.add_argument("paths", nargs="*")
    doctor_parser.add_argument("--recursive", action="store_true", help="Discover every wiki below each path.")
    doctor_parser.add_argument("--json", action="store_true")
    doctor_parser.set_defaults(func=_cmd_doctor)

    return parser


def _log_usage(argv: Sequence[str] | None, args: argparse.Namespace, rc: int, seconds: float) -> None:
    """Append one usage event after every dispatched subcommand.

    The whole body is fail-silent on purpose: observation must never be
    able to change the CLI's output, exit code, or latency profile.
    Disable entirely with AGENT_WIKI_NO_LOG=1.
    """
    if os.environ.get("AGENT_WIKI_NO_LOG"):
        return
    try:
        raw_target = getattr(args, "target", None) or ""
        if not raw_target:
            paths = getattr(args, "paths", None) or []
            raw_target = paths[0] if paths else getattr(args, "path", "")
        event = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "cmd": args.func.__name__.removeprefix("_cmd_"),
            "target": str(Path(str(raw_target)).resolve()) if raw_target else "",
            "exit": rc,
            "ms": round(seconds * 1000),
            "argv": [str(item)[:300] for item in list(argv or sys.argv[1:])[:12]],
        }
        append_event(event)
    except Exception:
        pass


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    # argparse 的 nargs="*" 位置参数遇到前面的可选参数就不再收尾部实参,
    # 于是 `search "q" --top 5 <path>` 里的 <path> 会被判成 unrecognized。
    # parse_intermixed_args 不支持 subparser,所以把尾部的非 flag 残余收回 paths;
    # 真正的未知 flag 仍旧报错。
    args, extra = parser.parse_known_args(argv)
    if extra:
        stray_flags = [item for item in extra if item.startswith("-")]
        if stray_flags or not hasattr(args, "paths"):
            parser.error(f"unrecognized arguments: {' '.join(extra)}")
        args.paths = list(args.paths) + extra
    started = time.monotonic()
    try:
        rc = int(args.func(args))
    except (OSError, ValueError) as exc:
        print(f"agent-wiki: {exc}", file=sys.stderr)
        rc = 2
    _log_usage(argv, args, rc, time.monotonic() - started)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

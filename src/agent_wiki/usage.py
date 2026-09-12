"""Local usage-event log: append at CLI exit, aggregate on demand.

Raw events are the source of truth; every aggregate view is rebuildable
from them. The log lives under XDG_STATE_HOME, outside any repository,
and is never committed — it is observational data, not wiki content.
It counts structured CLI operations only, not page reads.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

EVENT_FIELDS = ("ts", "cmd", "target", "exit", "ms", "argv")

# search 的带值 flag;跳过它们及其值后,第一个位置参数就是查询词。
_SEARCH_VALUE_FLAGS = {"--top", "--type", "--tag", "--since", "--backlinks", "--top-linked"}


def default_log_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "agent-wiki" / "usage.jsonl"


def append_event(event: dict[str, object], path: Path | None = None) -> None:
    """Append one event as a JSONL line. Never raises: statistics must not
    be able to fail a wiki operation, so disk-full or unwritable state is
    silently dropped."""
    target = path or default_log_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        pass


def load_events(path: Path | None = None) -> list[dict[str, object]]:
    """Read well-formed events; malformed lines are skipped, not fatal —
    a torn or hand-edited log must stay readable."""
    target = path or default_log_path()
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    events: list[dict[str, object]] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and all(field in event for field in EVENT_FIELDS):
            events.append(event)
    return events


def filter_since(events: list[dict[str, object]], window: str) -> list[dict[str, object]]:
    """Keep events newer than ``window`` (e.g. ``90d``). Events whose
    timestamp cannot be parsed are kept: dropping data silently is worse
    than admitting an odd row."""
    if not window.endswith("d") or not window[:-1].isdigit():
        raise ValueError("--last must look like 30d")
    cutoff = datetime.now(timezone.utc) - timedelta(days=int(window[:-1]))
    kept: list[dict[str, object]] = []
    for event in events:
        try:
            ts = datetime.fromisoformat(str(event["ts"]))
        except ValueError:
            kept.append(event)
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts >= cutoff:
            kept.append(event)
    return kept


def count_by(events: list[dict[str, object]], key: str) -> dict[str, int]:
    if key == "month":
        keys = (str(event["ts"])[:7] for event in events)
    else:
        keys = (str(event[key]) for event in events)
    return dict(Counter(keys).most_common())


def last_seen(events: list[dict[str, object]], key: str) -> dict[str, str]:
    seen: dict[str, str] = {}
    for event in events:
        value = str(event[key])
        if value not in seen or str(event["ts"]) > seen[value]:
            seen[value] = str(event["ts"])
    return seen


def _flag_value(argv: list[str], flag: str) -> str:
    for index, token in enumerate(argv):
        if token == flag and index + 1 < len(argv):
            return argv[index + 1]
    return ""


def _first_positional(argv: list[str]) -> str:
    for token in argv:
        if token.startswith("-"):
            continue
        return token
    return ""


def search_query(argv: list[str]) -> str:
    """Recover the query from a recorded search argv. Positional order is
    query then paths, so the first non-flag token wins; value-taking flags
    and their values are skipped."""
    tokens = argv[1:] if argv and argv[0] == "search" else argv
    skip_value = False
    for token in tokens:
        if skip_value:
            skip_value = False
            continue
        if token in _SEARCH_VALUE_FLAGS:
            skip_value = True
            continue
        if token.startswith("-"):
            continue
        return token
    return ""


def funnel(events: list[dict[str, object]]) -> dict[str, object]:
    """propose → publish conversion, joined by page slug. Only successful
    calls count as events of the transition."""
    proposed: dict[str, str] = {}
    published: set[str] = set()
    for event in events:
        if event.get("exit") != 0:
            continue
        argv = [str(item) for item in event.get("argv") or []]
        if event["cmd"] == "propose":
            slug = _flag_value(argv, "--to")
            if slug:
                proposed[slug] = str(event["ts"])
        elif event["cmd"] == "publish":
            page = _first_positional(argv[1:])
            if page:
                published.add(page)
    waiting = sorted(set(proposed) - published)
    return {
        "proposed": sorted(proposed),
        "published": sorted(published),
        "waiting": waiting,
        "rate": round(len(published) / len(proposed), 3) if proposed else None,
    }


def queries(events: list[dict[str, object]]) -> dict[str, object]:
    """Frequency of successful search queries, whole-string and per-term.
    Cross-referencing the terms with `lint --suggest-pages` output is the
    caller's next step, not encoded here."""
    counter: Counter[str] = Counter()
    for event in events:
        if event["cmd"] != "search" or event.get("exit") != 0:
            continue
        query = " ".join(search_query([str(item) for item in event.get("argv") or []]).split())
        if query:
            counter[query] += 1
    terms: Counter[str] = Counter()
    for query, count in counter.items():
        for token in query.lower().split():
            if len(token) >= 2:
                terms[token] += count
    return {
        "queries": dict(counter.most_common()),
        "terms": dict(terms.most_common()),
    }


def render_funnel(result: dict[str, object]) -> str:
    lines = [
        f"proposed: {len(result['proposed'])} page(s), "
        f"published: {len(result['published'])}, rate: {result['rate']}"
    ]
    for slug in result["waiting"]:
        lines.append(f"  waiting  {slug}")
    if not result["waiting"]:
        lines.append("  nothing waiting — every proposed slug reached publish")
    return "\n".join(lines)


def render_queries(result: dict[str, object]) -> str:
    lines = []
    for label, key in (("queries", "queries"), ("terms", "terms")):
        rows = result[key]
        lines.append(f"top {label}:")
        if not rows:
            lines.append("  (none)")
        for value, count in list(rows.items())[:20]:
            lines.append(f"  {count:5d}  {value}")
    lines.append("compare terms against: agent-wiki lint <project> --suggest-pages")
    return "\n".join(lines)

"""Small, dependency-free parser for the top level of YAML frontmatter.

The wiki may use full YAML for richer metadata. The core only needs a stable
subset for discovery, search, and structural linting. Nested values are left
untouched rather than pretending this module is a complete YAML parser.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


BOUNDARY_RE = re.compile(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.DOTALL)
KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:[ \t]*(.*))?$")


@dataclass(frozen=True)
class Frontmatter:
    values: dict[str, Any]
    body: str
    present: bool
    malformed: bool


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def _parse_value(value: str) -> Any:
    value = value.strip()
    if not value:
        return []
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_unquote(part) for part in inner.split(",") if part.strip()]
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.lower() in {"null", "~"}:
        return None
    return _unquote(value)


def parse(text: str) -> Frontmatter:
    if not text.startswith("---"):
        return Frontmatter({}, text, False, False)

    match = BOUNDARY_RE.match(text)
    if not match:
        return Frontmatter({}, text, True, True)

    values: dict[str, Any] = {}
    current_list: str | None = None
    malformed = False

    for raw_line in match.group(1).splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue

        if raw_line.startswith("  - ") and current_list:
            values[current_list].append(_unquote(raw_line[4:]))
            continue

        if raw_line[0].isspace():
            current_list = None
            continue

        key_match = KEY_RE.match(raw_line)
        if not key_match:
            malformed = True
            current_list = None
            continue

        key = key_match.group(1)
        value = _parse_value(key_match.group(2) or "")
        values[key] = value
        current_list = key if isinstance(value, list) and not value else None

    return Frontmatter(values, text[match.end():], True, malformed)


def set_scalar(text: str, key: str, value: str) -> str:
    """Set one top-level scalar while preserving the rest of the document."""
    match = BOUNDARY_RE.match(text)
    if not match:
        raise ValueError("cannot update a document without valid YAML frontmatter")

    lines = match.group(1).splitlines()
    replacement = f"{key}: {value}"
    for index, line in enumerate(lines):
        key_match = KEY_RE.match(line) if line and not line[0].isspace() else None
        if key_match and key_match.group(1) == key:
            lines[index] = replacement
            break
    else:
        lines.append(replacement)

    newline = "\r\n" if "\r\n" in text[: match.end()] else "\n"
    return f"---{newline}{newline.join(lines)}{newline}---{newline}{text[match.end():]}"

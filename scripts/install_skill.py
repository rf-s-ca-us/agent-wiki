#!/usr/bin/env python3
"""Install the canonical Agent Skill without silently overwriting anything."""

from __future__ import annotations

import argparse
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


AGENT_DIRECTORIES = {
    "codex": Path(".agents/skills"),
    "claude": Path(".claude/skills"),
    "hermes": Path(".hermes/skills"),
}


@dataclass(frozen=True)
class InstallResult:
    agent: str
    destination: Path
    action: str


def canonical_skill() -> Path:
    return (Path(__file__).resolve().parents[1] / "skills" / "agent-wiki").resolve()


def install(
    agents: Sequence[str],
    *,
    home: Path,
    mode: str = "symlink",
    source: Path | None = None,
) -> list[InstallResult]:
    skill = (source or canonical_skill()).resolve()
    if not (skill / "SKILL.md").is_file():
        raise ValueError(f"canonical skill is missing SKILL.md: {skill}")
    if mode not in {"symlink", "copy"}:
        raise ValueError("mode must be 'symlink' or 'copy'")

    plans: list[tuple[str, Path, str]] = []
    for agent in dict.fromkeys(agents):
        if agent not in AGENT_DIRECTORIES:
            raise ValueError(f"unknown Agent: {agent}")
        destination = home.expanduser().resolve() / AGENT_DIRECTORIES[agent] / "agent-wiki"
        if destination.is_symlink() and destination.resolve() == skill:
            plans.append((agent, destination, "unchanged"))
            continue
        if destination.exists() or destination.is_symlink():
            raise ValueError(f"refusing to overwrite existing skill: {destination}")
        plans.append((agent, destination, mode))

    results: list[InstallResult] = []
    for agent, destination, action in plans:
        if action == "unchanged":
            results.append(InstallResult(agent, destination, action))
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        if action == "symlink":
            destination.symlink_to(skill, target_is_directory=True)
        else:
            shutil.copytree(skill, destination)
        results.append(InstallResult(agent, destination, action))
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--agent",
        action="append",
        choices=sorted(AGENT_DIRECTORIES),
        help="Agent to install for; repeatable. Defaults to all three.",
    )
    parser.add_argument("--mode", choices=("symlink", "copy"), default="symlink")
    parser.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    agents = args.agent or sorted(AGENT_DIRECTORIES)
    try:
        results = install(agents, home=args.home, mode=args.mode)
    except (OSError, ValueError) as exc:
        print(f"install-skill: {exc}", file=sys.stderr)
        return 2
    for result in results:
        print(f"{result.agent:7} {result.action:9} {result.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

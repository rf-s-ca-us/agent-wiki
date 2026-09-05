"""Durability checks for canonical wiki data and Git coverage."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import WikiConfig
from .pages import scan_pages


@dataclass(frozen=True)
class DoctorFinding:
    severity: str
    code: str
    path: Path
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "path": str(self.path),
            "message": self.message,
        }


def _git(project_root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(project_root), *arguments],
        check=False,
        capture_output=True,
        text=True,
    )


def _canonical_files(config: WikiConfig) -> list[Path]:
    pages, _ = scan_pages(config)
    paths = {page.path for page in pages}
    for name in ("SCHEMA.md", "index.md", "log.md"):
        candidate = config.wiki_root / name
        if candidate.is_file():
            paths.add(candidate.resolve())
    ontology = config.wiki_root / "graph" / "ontology.yaml"
    if ontology.is_file():
        paths.add(ontology.resolve())
    if config.config_path and config.config_path.is_file():
        paths.add(config.config_path.resolve())
    if config.raw_root.is_dir():
        paths.update(path.resolve() for path in config.raw_root.rglob("*") if path.is_file())
    return sorted(paths, key=lambda path: str(path))


def doctor(config: WikiConfig) -> list[DoctorFinding]:
    findings: list[DoctorFinding] = []
    if not config.config_path:
        findings.append(
            DoctorFinding(
                "notice",
                "compatibility-mode",
                config.wiki_root,
                "repository has not opted into .agent-wiki.json",
            )
        )
    if not (config.wiki_root / "SCHEMA.md").is_file():
        findings.append(
            DoctorFinding("warning", "missing-schema", config.wiki_root, "SCHEMA.md is missing")
        )

    try:
        root_result = _git(config.project_root, "rev-parse", "--show-toplevel")
    except FileNotFoundError:
        return findings + [
            DoctorFinding("error", "git-unavailable", config.project_root, "git executable is unavailable")
        ]
    if root_result.returncode != 0:
        return findings + [
            DoctorFinding("error", "no-git-repository", config.project_root, "canonical data is not inside Git")
        ]

    git_root = Path(root_result.stdout.strip()).resolve()
    remote_result = _git(git_root, "remote", "get-url", "origin")
    if remote_result.returncode != 0 or not remote_result.stdout.strip():
        findings.append(
            DoctorFinding("warning", "no-origin", git_root, "Git repository has no origin backup remote")
        )

    for path in _canonical_files(config):
        try:
            relative = path.relative_to(git_root)
        except ValueError:
            findings.append(
                DoctorFinding("error", "outside-git-root", path, f"file is outside Git root {git_root}")
            )
            continue

        ignored = _git(git_root, "check-ignore", "--quiet", "--", str(relative))
        if ignored.returncode == 0:
            findings.append(
                DoctorFinding("error", "ignored-canonical", path, "canonical file is ignored by Git")
            )
            continue

        tracked = _git(git_root, "ls-files", "--error-unmatch", "--", str(relative))
        if tracked.returncode != 0:
            findings.append(
                DoctorFinding("error", "untracked-canonical", path, "canonical file is not tracked by Git")
            )

    order = {"error": 0, "warning": 1, "notice": 2}
    return sorted(findings, key=lambda item: (order[item.severity], str(item.path), item.code))

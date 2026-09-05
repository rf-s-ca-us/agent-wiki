# Agent adapters

The same `skills/agent-wiki/` directory is the canonical skill package. Install
or link that directory into each Agent's native discovery location.

| Agent | Personal location | Project location |
|---|---|---|
| Codex | `~/.agents/skills/agent-wiki/` | `.agents/skills/agent-wiki/` |
| Claude Code | `~/.claude/skills/agent-wiki/` | `.claude/skills/agent-wiki/` |
| Hermes | `~/.hermes/skills/agent-wiki/` | Hermes user skill directory |

Installation must not create divergent copies silently. Until an installer can
verify checksums and upgrades, prefer an explicit symlink where the Agent
supports it, or copy a tagged release and record its version. From a source
checkout, install all three user-level adapters with:

```bash
python3 scripts/install_skill.py
```

The installer is idempotent for links to the same canonical directory and
refuses to overwrite any other existing path.

Agent-specific wrappers may add invocation metadata, but the portable
`SKILL.md`, CLI behavior, and data contract remain authoritative.

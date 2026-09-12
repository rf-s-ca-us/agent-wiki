# agent-wiki

`agent-wiki` 是一个面向人类与编码 Agent 的本地 Markdown Wiki 内核。

它不托管知识内容，也不要求数据库或常驻服务。Markdown、原始资料和 Git 是唯一真源；搜索索引、知识图谱、MCP 服务和 LLM 编译器都属于可删除、可重建的增强层。

## 设计边界

```text
Claude Code / Codex / Hermes
            │
            ▼
      Agent Skill + CLI
            │
            ▼
 Markdown + YAML + raw sources  ◀──▶  Obsidian
            │
            ▼
            Git
```

本仓库拥有：

- `agent-wiki` CLI；
- 可版本化的数据契约和验证规则；
- 通用 Agent Skill；
- Claude Code、Codex、Hermes 的安装说明；
- Obsidian Bases 等可选界面资产。

本仓库不拥有：

- 用户的 Wiki 页面；
- 原始资料；
- 专属于某个知识库的写作规则；
- 不可重建的数据库。

## 当前命令

```bash
agent-wiki init PATH [--wiki-dir wiki] [--raw-dir raw] [--obsidian]
agent-wiki discover [PATH] [--json]
agent-wiki lint [PATH ...] [--recursive] [--strict] [--json]
agent-wiki search QUERY [PATH ...] [--recursive] [--top N] [--json]
agent-wiki status [PATH ...] [--recursive] [--json]
agent-wiki propose DRAFT --to concepts/slug.md [--target PATH]
agent-wiki publish concepts/slug.md [--target PATH]
agent-wiki doctor [PATH ...] [--recursive] [--json]
agent-wiki usage [--by wiki|cmd|month] [--last 90d] [--funnel] [--queries] [--json] [--log PATH]
```

未安装时也可以从源码运行：

```bash
PYTHONPATH=src python3 -m agent_wiki --help
```

开发中的 checkout 可以安装成用户级可执行命令：

```bash
python3 -m pip install --user --no-build-isolation -e .
```

## 快速开始

初始化一套新的 Wiki：

```bash
agent-wiki init ./my-project --obsidian
```

检查已有 Wiki：

```bash
agent-wiki lint ./my-project
```

跨工作区发现并搜索多套 Wiki：

```bash
agent-wiki discover ~/ai-workspace
agent-wiki search "反向传播" ~/ai-workspace --recursive
```

把仓库里的同一份 Skill 安装给 Codex、Claude Code 和 Hermes：

```bash
python3 scripts/install_skill.py
```

安装器默认创建用户级目录软链接，重复运行是幂等的，并拒绝覆盖不同来源的已有 Skill。使用 `--mode copy` 可以改为复制 tagged checkout 中的版本。

配置文件是项目根目录下的 `.agent-wiki.json`。没有配置文件时，CLI 会以兼容模式识别包含 `SCHEMA.md`，或同时包含 `index.md` 与 `log.md` 的 `wiki/` 目录。

## 使用量事件日志

每次 CLI 调用结束时会向 `~/.local/state/agent-wiki/usage.jsonl`（尊重 `XDG_STATE_HOME`）追加一行 JSON 事件：时间、子命令、目标 wiki、退出码、耗时与截断的 argv。`agent-wiki usage` 离线聚合这些事件。约束：

- 观测面可牺牲：写入失败静默放弃，绝不影响主命令的输出与退出码。
- 数据不进 git：日志在本机 state 目录，是运行产物，不是 wiki 内容。
- 记录一切、分析时分拣：`init`/`doctor` 等开发期调用照记，口径由 `usage` 的视图与 `--last` 过滤。
- 覆盖范围是结构化 CLI 操作，不含对页面文件的直接读取，不是全量阅读量。
- 设 `AGENT_WIKI_NO_LOG=1` 可整体停用。

## 稳定性约束

1. 核心命令只依赖 Python 标准库。
2. 初始化和迁移默认不覆盖已有文件。
3. 生成物不得成为知识真源。
4. 仓库专属规则留在数据仓中。
5. Agent 必须读取数据仓的配置与 `SCHEMA.md` 后才能写入。
6. `agent-wiki doctor` 会把未被 Git 跟踪或被忽略的 canonical 文件视为错误。

## 开发验证

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m py_compile src/agent_wiki/*.py tests/*.py
git diff --check
```

架构与数据契约见 [`docs/architecture.md`](docs/architecture.md) 和 [`docs/data-contract.md`](docs/data-contract.md)。

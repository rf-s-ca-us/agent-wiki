# agent-wiki 交接

> 给接手的 Agent。最后更新：2026-09-05，时区 Asia/Singapore。
> 从本文件继续，不要重新讨论已经确定的架构。

## 0. 一句话状态

`agent-wiki` 的第一个可执行版本、`reading-notes` 人类审核试点，以及根 Wiki 的
Git 归属问题，都已完成并形成本地 commit；CLI 与三套 Agent Skill 已安装。

用户已拍板：根 `wiki/` 与 `raw/` **不进现有 `ai-workspace` 仓**，改为独立数据仓
`workspace-wiki`（按 `dl-lab` 的既有约定：嵌套在工作区目录下、独立远端、被根仓
白名单 `.gitignore` 自动忽略）。迁移已完成，`doctor` 的 9 条 `ignored-canonical`
已清零。

当前下一步是第 6.2 节：dl-lab 与 soc 的兼容接入。

所有 commit 均未 push。`workspace-wiki` 的远端尚未创建。

## 1. 阅读顺序

1. 本文件。
2. `AGENTS.md`：本仓维护约束与验证命令。
3. `README.md`：命令面与快速开始。
4. `docs/architecture.md`：分层、写入生命周期、并发边界。
5. `docs/data-contract.md`：`.agent-wiki.json` 与状态语义。
6. `docs/migration.md`：兼容迁移顺序。
7. 上一轮总交接：
   `/home/rf_s/ai-workspace/archive/_workspace/workflow-rebuild-v2/HANDOFF.md`。
   该目录目前在根仓中仍是 untracked，只作为本机上下文。

## 2. 用户已经决定的架构

用户不再寻找一个拥有全部数据的 LLM Wiki 全家桶。已经决定新建独立中间件仓：

```text
git@github.com:rf-s-ca-us/agent-wiki.git
```

架构是：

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

不可翻回的核心原则：

- Markdown、raw source 和 Git 是唯一真源。
- Agent Skill、CLI、Obsidian 都不拥有知识内容。
- SQLite、向量库、图谱、MCP、compiler 都只能是可删除重建的投影。
- Wiki 继续按仓拆；跨 Wiki 能力由 CLI 在查询时组合。
- 人类审核状态为 `inbox → review → published`，另有 `stale`。
- `publish` 是人类批准动作；Agent 未获用户明确指令不得调用。
- 仓库专属规则留在该数据仓的 `.agent-wiki.json` 和 `wiki/SCHEMA.md`。
- reading-notes 的 `[B] 你的总结` 第一遍必须由用户亲自写，Agent 永远不得代写。

## 3. 已完成的实现

### 3.1 agent-wiki 仓

路径：`/home/rf_s/ai-workspace/agent-wiki`

本地 commit：

```text
eb6ce62 init: 建立 agent-wiki 本地优先中间件
5cb2b82 docs: 交接 agent-wiki 实施与迁移状态
```

（本文件后续更新会再加 commit，以实际 `git log` 为准。）

实现的命令：

```text
agent-wiki init
agent-wiki discover
agent-wiki lint
agent-wiki search
agent-wiki status
agent-wiki doctor
agent-wiki propose
agent-wiki publish
```

主要能力：

- Python 3.10+，核心运行时零第三方依赖。
- 自动发现显式配置和旧式兼容 Wiki。
- 跨 Wiki BM25，包含 CJK bigram 分词。
- 检查 frontmatter、wikilink、Markdown link、raw source、孤儿页和页面大小。
- `doctor` 验证 canonical 文件是否进入 Git，以及是否被 ignore。
- `propose` 强制新页进入 `review`，拒绝覆盖已有目标，并使用原子写入。
- `publish` 只接受 `review`，遇到结构错误或 human-owned placeholder 会回滚。
- 新 Wiki 初始化默认带状态契约，可选创建 Obsidian Base。
- 旧 Wiki 无配置时使用兼容模式，不强迫历史页面补 `status`。
- 配置中的路径不得为绝对路径或逃出项目根，避免扫描/写入错误位置。
- 提供 sdist 清单、wheel/CLI 包装、可移植 Agent Skill、Obsidian Base。
- 根 `CLAUDE.md` 是指向 `AGENTS.md` 的纯软链。

### 3.2 Agent 原生接入

同一份 canonical skill：

```text
/home/rf_s/ai-workspace/agent-wiki/skills/agent-wiki
```

已经由 `scripts/install_skill.py` 建立三个用户级软链：

```text
~/.agents/skills/agent-wiki  -> canonical skill
~/.claude/skills/agent-wiki -> canonical skill
~/.hermes/skills/agent-wiki -> canonical skill
```

三个 `SKILL.md` 的 SHA-256 已验证一致。Hermes 已实跑 `hermes skills list`，显示：

```text
agent-wiki  local  local  enabled
```

Claude 与 Codex 只验证了官方目录和文件系统软链；尚未各启动一个全新会话做触发测试。
当前会话启动于安装前，不应用它来判断 Codex 的新会话发现结果。

### 3.3 CLI 用户安装

已经执行：

```bash
python3 -m pip install --user --no-build-isolation -e .
```

当前命令：

```text
/home/rf_s/.local/bin/agent-wiki
agent-wiki 0.1.0
```

这是 editable 安装，仓库路径移动后会失效。

### 3.4 reading-notes 试点

路径：`/home/rf_s/ai-workspace/reading-notes`

本地 commit：

```text
0084edd wiki: 接入 agent-wiki 人类审核试点
```

包含：

- `.agent-wiki.json`：保留旧 schema 的必填字段，不要求 32 个历史页补状态。
- `wiki/review.base`：Obsidian 的待审核、需要处理、已发布三个视图。
- `[B] 你的总结` 声明为 human-owned section。
- 只将当前确实待用户填写的
  `wiki/sources/psychology-of-money-ch1-no-ones-crazy.md` 标为 `status: review`。

当前状态：

```text
33 pages
32 legacy
1 review
1 human action required
```

不要把那 32 个历史页机械改成 `published`；是否迁移应另做明确、可审查的步骤。

## 4. 已验证的结果

### 4.1 自动测试

```bash
cd /home/rf_s/ai-workspace/agent-wiki
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

结果：10 tests，全部通过。

覆盖：初始化、拒绝覆盖旧 Wiki、路径逃逸、frontmatter、CJK search、lint、
Git doctor、proposal/publish、human placeholder 回滚、三 Agent 安装器。

### 4.2 构建与安装

- `py_compile` 通过。
- editable 用户安装通过。
- sdist 与 wheel 构建通过。
- sdist 已确认包含 Skill、Obsidian Base 和文档。
- 从 `/tmp` 调用已安装 CLI 通过。

### 4.3 真实数据只读验证

```text
dl-lab/llmwiki/wiki       8 pages   compatibility
reading-notes/wiki       33 pages   configured
soc/knowledge/wiki        0 pages   compatibility
workspace-wiki/wiki       4 pages   configured
```

（最后一行原为 `ai-workspace/wiki … compatibility`，见 6.1 的迁移。）

代表性搜索：

- `反向传播 梯度` 命中 micrograd / backpropagation 相关页。
- `Hermes 飞书` 命中根 Wiki 的排障资料。
- `行为 知识` 命中 reading-notes 的 `behavior-over-knowledge`。

四套结构 lint：

- dl-lab：0 error / 0 warning。
- reading-notes：0 error / 0 warning / 1 expected human-action notice。
- soc：0 error / 1 warning，缺 `SCHEMA.md`。
- 根 Wiki：lint 0 error / 0 warning（迁入 `workspace-wiki` 后仍为 0/0/0）。

### 4.4 doctor 找到的硬问题（已在 6.1 修掉）

根 Wiki 的下列 canonical 文件曾被根 `.gitignore` 忽略：

```text
raw/lark-hermes-no-inbound-debug-2026-08-24.md
wiki/SCHEMA.md
wiki/index.md
wiki/log.md
wiki/concepts/hermes-feishu-policy-defaults.md
wiki/concepts/lark-event-delivery-permissions.md
wiki/entities/lubancat-hermes-gateway.md
wiki/sources/lark-hermes-debug-2026-08-24.md
wiki/graph/ontology.yaml
```

这意味着这些文件当时没有 Git 历史，是与用户“稳定可控”目标冲突的唯一硬性数据问题。
现已随 `workspace-wiki` 独立成仓解决：`agent-wiki doctor workspace-wiki` 的 9 条
`ignored-canonical` 全部清零，只余 `no-origin`（远端未建）。
reading-notes 在本地 commit 后 `doctor` 同样显示 canonical files covered by Git。

注意：当前 `doctor` 检查 tracked/ignored/origin 是否存在，不检查 commit 是否已经 push。

## 5. 当前 Git 状态

| 仓库 | 状态 | 本地 commit | 是否 push |
|---|---|---|---|
| `agent-wiki` | `main`，remote 为空所以显示 `[gone]` | `eb6ce62` `5cb2b82` … | 否 |
| `reading-notes` | `main...origin/main [ahead 1]`，干净 | `0084edd` | 否 |
| `ai-workspace` | `main...origin/main [ahead 4]`，三个 archive 目录 untracked | `bd298cf` 等 | 否 |
| `workspace-wiki` | `main`，工作树干净；**尚无 remote** | `d4e0fdf` | 否 |
| `dl-lab/llmwiki` | detached HEAD，指向 `612bd0c` | 无本轮改动 | — |
| `soc/knowledge` | detached HEAD，指向 `c58b199` | 无本轮改动 | — |

本交接文件每次更新都会让 `agent-wiki` 出现新改动；若形成 commit，以实际 `git log` 为准。

## 6. 下一步，按顺序

### 6.1 根 Wiki 归属，已完成

用户否决了"纳入现有 `ai-workspace` 仓"的推荐，选择新建独立数据仓。已落地：

```text
/home/rf_s/ai-workspace/workspace-wiki
  d4e0fdf init: 工作区级 Wiki 独立成仓
```

- `wiki/` 与 `raw/` 原样迁入，内容一个字未改；`raw/assets/` 是空目录，Git 不跟踪。
- `.agent-wiki.json`：`required_frontmatter` 不含 `status`，`source_required_frontmatter`
  留空 —— 4 个历史页用 `sources:` 而非 `raw:`/`ingested:`。**没有**为了绿灯批量补
  status；状态迁移仍是待办的、需单独审查的一步。
- `wiki/review.base` 从 reading-notes 复制。
- `wiki/graph/` 的 `sqlite`/`graphml` 继续按 `graph/.gitignore` 视作可重建投影，
  `nodes.jsonl`/`edges.jsonl`/`ontology.yaml` 入库。
- 根仓白名单 `.gitignore` 是 `/*` + 少数放行，`workspace-wiki/` 自动被忽略，
  **没有改动 `.gitignore`**。

根仓同批回填了全部指向旧路径的引用（`bd298cf`）——这类引用落空不报错，只是那一步
静默什么都不做：

- `.claude/commands/wiki/{query,lint,ingest,graph,stats,upgrade}.md`
- `.claude/plugins/ai-workspace/skills/workspace/references/wiki.md` 与
  `references/workflows/think.md`
- `CLAUDE.md`（新增项目指引一条）、`README.md`（结构树）

`wiki_search.py` 默认读 `./wiki`，已在文档里补 `--wiki` 显式指定；
`upgrade.md` 里的 `init_wiki.py .` 会在根仓重新长出一个空 `wiki/`，已改为指向
`workspace-wiki`。`init.md` 中描述"新建 wiki 默认布局"的 `wiki/` `raw/` 是通用说明，
保持原样。

剩余一项：`workspace-wiki` 的 GitHub 远端尚未创建，`doctor` 会持续报 `no-origin`
警告。建远端属对外动作，需用户明确指示。

### 6.2 完成其余 Wiki 的兼容接入

1. dl-lab：添加 `.agent-wiki.json` 和可选 `review.base`，不批量改 8 个 legacy 页。
2. soc：先补最小 `SCHEMA.md`，再加配置；它当前只有 index/log，没有内容页。
3. 两个文档仓现在都是 detached HEAD/submodule。修改前先确认正确分支和双仓提交顺序，
   不要直接在 detached HEAD 上留下无人引用的 commit。

### 6.3 接回工作区入口

让根 `bin/ws wiki` 成为薄包装，调用：

```bash
agent-wiki discover /home/rf_s/ai-workspace
agent-wiki search ... /home/rf_s/ai-workspace --recursive
agent-wiki lint /home/rf_s/ai-workspace --recursive
agent-wiki status /home/rf_s/ai-workspace --recursive
agent-wiki doctor /home/rf_s/ai-workspace --recursive
```

不要在 `bin/ws` 复制搜索或 lint 逻辑。

### 6.4 旧 llm-wiki 退役

旧实现仍在：

```text
/home/rf_s/ai-workspace/.claude/skills/llm-wiki
```

Hermes 也自带一个名为 `llm-wiki` 的 builtin skill。新项目使用独立名称
`agent-wiki`，目前不冲突。

在以下条件同时满足前，不要删除旧项目级 llm-wiki：

- 四套 Wiki 完成兼容接入。
- `bin/ws wiki` 切换并验证。
- 新旧 lint/search 的代表性结果完成对比。
- 用户确认旧入口可以退役。

### 6.5 Push

硬约束：用户尚未明确要求 push。不要自行 push。

需要 push 时至少包括：

- `agent-wiki` 当前全部本地 commit；remote 现在仍是空仓。
- `reading-notes` 的 `0084edd`。
- `ai-workspace` 的 `bd298cf` 等 4 个本地 commit。
- `workspace-wiki` 的 `d4e0fdf`；该仓**远端还没建**，push 前需先由用户确认仓名与
  可见性（建议 `git@github.com:rf-s-ca-us/workspace-wiki.git`，私有）。
- 后续用户批准的子模块 commit。

## 7. 已知限制，不要误报成完成

- Obsidian `.base` 语法按 2026-09-05 官方 Bases syntax 编写，但尚未在真实
  Obsidian GUI 中打开做视觉验收。
- Claude/Codex 新会话尚未实跑 Skill 触发；Hermes 已验证。
- `propose` 只新建页面并拒绝覆盖；现有页更新仍由 Agent 做 surgical edit + Git diff。
- 多 Agent 同时编辑同一旧页面仍依赖 Git 发现冲突；当前只有新建和状态变更使用原子写入。
- frontmatter parser 有意只解释顶层稳定子集；嵌套 graph YAML 作为原文保留。
- wheel 主要交付 CLI；Skill 安装当前以源码 checkout 的 `scripts/install_skill.py` 为准。
- 尚未实现持久 BM25 cache、MCP、vector、graph compiler 或 atomicstrata backend；
  它们都是后续可选投影，不阻塞核心使用。

## 8. 操作约束

- 不 push、不 amend、不 force push、不 `git reset --hard`，除非用户明确要求。
- 不使用 `git add .` 或 `git add -A`；列出准确文件。
- 工作区可能同时有 Claude 和 Codex 写入；提交前重新看 `git status` 和 `git log -3`。
- 不删除或覆盖用户已有 Wiki 内容。
- 不批量补 status，除非用户审过迁移规则。
- raw source 只追加/保留，不因 synthesis 改写。
- 不让数据库、Obsidian 配置或某个第三方 compiler 成为真源。
- reading-notes 的 `[B]` 规则不可协商。
- 根仓三个 archive 目录属于已有用户工作，不要清理。

## 9. 常用验证命令

```bash
cd /home/rf_s/ai-workspace/agent-wiki
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m py_compile src/agent_wiki/*.py scripts/*.py tests/*.py
git diff --check
agent-wiki --version
agent-wiki discover /home/rf_s/ai-workspace
agent-wiki lint /home/rf_s/ai-workspace --recursive
agent-wiki status /home/rf_s/ai-workspace --recursive
agent-wiki doctor /home/rf_s/ai-workspace --recursive
python3 scripts/install_skill.py
```

`doctor` 在根 Wiki 修复前应返回非零；这是预期的真实失败，不要为了绿灯降低规则。

## 10. 本轮写入过的用户级位置

```text
~/.local/bin/agent-wiki                         # editable CLI entry point
~/.local/lib/python3.10/site-packages/...       # editable install metadata
~/.agents/skills/agent-wiki                     # symlink
~/.claude/skills/agent-wiki                     # symlink
~/.hermes/skills/agent-wiki                     # symlink
~/.hermes/skills/.hub                           # Hermes list 命令初始化的缓存目录
```

不要把这些位置误认为知识真源；canonical code 在 `agent-wiki` Git 仓，canonical
knowledge 在各数据仓。

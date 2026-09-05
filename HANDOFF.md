# agent-wiki 交接

> 给接手的 Agent。最后更新：2026-09-05，时区 Asia/Singapore。
> 从本文件继续，不要重新讨论已经确定的架构。

## 0. 一句话状态

`agent-wiki` 的第一个可执行版本、`reading-notes` 人类审核试点，以及根 Wiki 的
Git 归属问题，都已完成并形成本地 commit；CLI 与三套 Agent Skill 已安装。

用户已拍板：根 `wiki/` 与 `raw/` **不进现有 `ai-workspace` 仓**，改为独立数据仓
`workspace-notes`（按 `dl-lab` 的既有约定：嵌套在工作区目录下、独立远端、被根仓
白名单 `.gitignore` 自动忽略）。迁移已完成，`doctor` 的 9 条 `ignored-canonical`
已清零。

四套 Wiki 现在**全部**是 `configured`，`lint --recursive` 全绿，`doctor --recursive`
只余 `workspace-notes` 的 `no-origin`。

当前下一步是第 6.3 节，但它的前提要先核实：`bin/ws` **在根仓里并不存在**，
它是上一轮 workflow-rebuild-v2 计划过、从未建出来的文件。

此后又做了两轮:**命名统一**与**知识层收敛**(旧 llm-wiki 已退役,agent-wiki 成为
唯一实现)。**这两轮的 commit 全部尚未 push。**

Wiki 从 4 套变成 **8 套** —— 准入条件已改为"每个活的仓都建",判据作废。
`lint --recursive` 与 `doctor --recursive` 八套全绿(仅 reading-notes 1 条
等人写的 human-action notice)。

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
dl-lab/docs/wiki       8 pages   configured
reading-notes/wiki       33 pages   configured
soc/docs/wiki             0 pages   configured
workspace-notes/wiki       4 pages   configured
```

（此表是 6.1 / 6.2 完成后的状态。最初四套里只有 reading-notes 是 configured，
根 Wiki 那行原为 `ai-workspace/wiki … compatibility`。）

代表性搜索：

- `反向传播 梯度` 命中 micrograd / backpropagation 相关页。
- `Hermes 飞书` 命中根 Wiki 的排障资料。
- `行为 知识` 命中 reading-notes 的 `behavior-over-knowledge`。

四套结构 lint：

- dl-lab：0 error / 0 warning / 0 notice。
- reading-notes：0 error / 0 warning / 1 expected human-action notice。
- soc：0 error / 0 warning / 0 notice（`missing-schema` 已随 6.2 消掉）。
- workspace-notes：0 error / 0 warning / 0 notice。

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
现已随 `workspace-notes` 独立成仓解决：`agent-wiki doctor workspace-notes` 的 9 条
`ignored-canonical` 全部清零，只余 `no-origin`（远端未建）。
reading-notes 在本地 commit 后 `doctor` 同样显示 canonical files covered by Git。

注意：当前 `doctor` 检查 tracked/ignored/origin 是否存在，不检查 commit 是否已经 push。

## 5. 当前 Git 状态

第一轮(agent-wiki 接入)已 push。**第二轮(命名统一)与第三轮(知识层收敛)的
commit 全部未 push。**

| 仓库 | 挂载点 | Wiki | 未 push |
|---|---|---|---|
| `ai-workspace` | — | — | `6b618fd` `4a4c077` `2340333` `dd686e5` |
| `agent-wiki` | — | 不建(要分发) | `9ef97a9` `c7107e0` `5623e2e` + 本文件 |
| `workspace-notes` | 顶层 | ✦ 4 页 | `585e179` |
| `reading-notes` | 顶层 | ✦ 33 页 | `78d8d23` |
| `life-plan` | 顶层 | ✦ 新建 | `e4c904e` |
| `dl-lab` | — | — | 3 个指针 commit |
| `dl-lab/docs` | `docs/` | ✦ 8 页 | `a43ce44` 等 |
| `soc` | — | — | `5944bb2` |
| `soc/docs` | `docs/` | ✦ 0 页 | `778fea6` `a0e43f8` |
| `ros-learning` | — | — | `e16324c` 等 |
| `ros-learning/docs` | `docs/` | ✦ 新建 | `ef49124` 等 |
| `yocto-rk3566` | — | — | `ec74166` |
| `yocto-rk3566/docs` | `docs/` | ✦ 新建 | `e4e3709` |
| `hello-agents` | — | — | `234def8`(分支 **`my-learning`**) | 
| `hello-agents/notes` | `notes/` | ✦ 新建 | `033e9e4` 等 |
| `ai-workspace-archive` | — | 不建(退役空壳) | 无 |

push 顺序是硬的:文档仓先,父仓的 gitlink 才有得指。

注意:`gh repo create --source=. --push` 会把 remote 设成 HTTPS 并在那上面推失败。
本工作区统一 SSH,建完仓要 `git remote set-url` 再 push。

`doctor` 检查 tracked/ignored/origin 是否存在,**不检查 commit 是否已经 push**。

## 6. 下一步，按顺序

### 6.1 根 Wiki 归属，已完成

用户否决了"纳入现有 `ai-workspace` 仓"的推荐，选择新建独立数据仓。已落地：

```text
/home/rf_s/ai-workspace/workspace-notes
  d4e0fdf init: 工作区级 Wiki 独立成仓
```

- `wiki/` 与 `raw/` 原样迁入，内容一个字未改；`raw/assets/` 是空目录，Git 不跟踪。
- `.agent-wiki.json`：`required_frontmatter` 不含 `status`，`source_required_frontmatter`
  留空 —— 4 个历史页用 `sources:` 而非 `raw:`/`ingested:`。**没有**为了绿灯批量补
  status；状态迁移仍是待办的、需单独审查的一步。
- `wiki/review.base` 从 reading-notes 复制。
- `wiki/graph/` 的 `sqlite`/`graphml` 继续按 `graph/.gitignore` 视作可重建投影，
  `nodes.jsonl`/`edges.jsonl`/`ontology.yaml` 入库。
- 根仓白名单 `.gitignore` 是 `/*` + 少数放行，`workspace-notes/` 自动被忽略，
  **没有改动 `.gitignore`**。

根仓同批回填了全部指向旧路径的引用（`bd298cf`）——这类引用落空不报错，只是那一步
静默什么都不做：

- `.claude/commands/wiki/{query,lint,ingest,graph,stats,upgrade}.md`
- `.claude/plugins/ai-workspace/skills/workspace/references/wiki.md` 与
  `references/workflows/think.md`
- `CLAUDE.md`（新增项目指引一条）、`README.md`（结构树）

`wiki_search.py` 默认读 `./wiki`，已在文档里补 `--wiki` 显式指定；
`upgrade.md` 里的 `init_wiki.py .` 会在根仓重新长出一个空 `wiki/`，已改为指向
`workspace-notes`。`init.md` 中描述"新建 wiki 默认布局"的 `wiki/` `raw/` 是通用说明，
保持原样。

剩余一项：`workspace-notes` 的 GitHub 远端尚未创建，`doctor` 会持续报 `no-origin`
警告。建远端属对外动作，需用户明确指示。

### 6.2 其余 Wiki 的兼容接入，已完成

两个文档仓原先都是 detached HEAD，且 HEAD 与本地 `main`、`origin/main` **同点**，
所以直接 `git checkout main` 即可，没有游离 commit 丢失。提交顺序按 soc-docs
README 的既有约定：文档仓先 commit，再回代码仓 `git add <挂载点>` 同步 gitlink。

**dl-lab-docs**（`dl-lab/docs`，commit `250c96e`；父仓 `f7060e2`）

- `.agent-wiki.json` 完全按该仓 `wiki/SCHEMA.md` 已有的约定填，不引入新规则。
- `source_required_frontmatter` 只写 `authors` + `ingested`：SCHEMA.md 的 raw 源
  策略是「`raw` 或 `url`+`retrieved` 二选一」，而 agent-wiki 这个字段是**平铺
  必填表、不支持二选一**；写死 `raw` 会让将来的纯 URL 源页误报缺字段。
  `raw` 存在时的实体校验由 lint 的 `missing-raw-source` 单独兜。
- 8 个历史页保持 `(legacy)`，**没有**批量补 status。SCHEMA.md 补了一节写明这点。

**soc-docs**（`soc/knowledge`，commit `db9e157` `ede6494`；父仓 `ce8e19d`）

这个仓不是「补个最小 SCHEMA.md」就完事，实际动了两处结构：

1. **schema 归位**。该仓的 schema 一直住在仓根 `CLAUDE.md`（标题就叫
   「RK3566 驱动开发知识库 - Schema」），内容完整。新写一份最小 `wiki/SCHEMA.md`
   会造出第二份 schema 跟着漂移，所以改为整体 `git mv` 到 `wiki/SCHEMA.md`，
   `CLAUDE.md` 变成指向它的软链 —— Agent 进仓照旧读得到，内容只有一份。
   方向不能反：真文件留在 `wiki/` 内，Obsidian 打开 vault 才看得到。
   与本仓 `CLAUDE.md → AGENTS.md` 的做法一致。
2. **布局从扁平改为子目录**。原 schema 定的是 `wiki/source-*.md`、
   `wiki/<entity>.md` 全摆在 `wiki/` 根下、靠文件名前后缀区分类型。但
   `propose` 的 `_safe_destination` 写死「目标首段必须落在 `content_directories`
   之内」，扁平布局下该命令**永远不可用**。用户拍板改子目录：
   `sources/ entities/ concepts/ synthesis/ workflows/`。该仓当时 0 个内容页，
   迁移成本为零，顺带跟另外三套对齐。`workflows` 是该仓特有类型，
   `TYPE_DIRECTORIES` 里没有它 —— 不影响，`propose` 对未知 type 只跳过目录匹配、
   仍要求落在 `content_directories` 内。

   已在 scratch fixture 上按该仓 `.agent-wiki.json` 实跑验证：
   `workflows/…` 与 `concepts/…` 均 Staged for review 且被强制写入
   `status: review`；扁平目标 `rk3566.md` 被拒；`entities/device-tree.md`
   载 `type: concept` 被拒（belongs in `concepts/`）。

- `required_frontmatter` 只有 `type/title/tags`，`source_required_frontmatter`
  是 `source`/`date` —— 该仓资料页用 `source/author/date/url` 记来源，不是通用的
  `raw`/`ingested`。都照抄仓内已有模板，没有发明规则。
- 实体页/概念页模板补了 `sources` 字段：lint 对 `type` 非 `source` 的页面**硬编码**
  要求该字段（`lint.py` 里 `required.append("sources")`，不可配置），原模板没有，
  不补的话将来每个新页都会报 `missing-field`。
- 补齐 `raw/` 与 `raw/assets/` —— schema 一直这么写，目录此前并不存在。
- `wiki/log.md` 记了一条 `schema` 操作；`README.md` 的 schema 指针改到新位置。

### 6.2b 仓库与挂载点命名统一,已完成

用户反馈"从名字看不出哪个仓装 wiki"。核实后结论是**改仓名解决不了**:5 个文档仓
里只有 2 个有 wiki,`soc-docs` 里 `wiki/` 还只占三分之一(另有 `learning/`
`bringup/` `reference/`),另外 2 套 wiki 压根不在文档仓里。「有没有 wiki」跟仓的
身份正交,编进仓名必然说谎。

真正乱的是**挂载点**:仓名早已统一成 `<repo>-docs`,挂载点却是 `llmwiki` /
`knowledge` / `study` / `lessons` / `docs` 五花八门。定两条规则,无例外:

- 我自己的代码仓 → 文档挂 `docs/`,仓名 `<repo>-docs`
- fork 的仓(上游占了 `docs/`)或纯笔记型 → 挂 `notes/`,仓名 `<repo>-notes`

改动:`dl-lab/llmwiki`→`docs`、`soc/knowledge`→`docs`、`ros-learning/lessons`→
`docs`、`hello-agents/study`→`notes`(仓 `hello-agents-docs`→`hello-agents-notes`)、
`workspace-wiki`→`workspace-notes`(仓名 + 目录 + 远端)。

三个必须记住的坑:

1. **`git mv` 只改 `.gitmodules` 的 `path`,不改 section 名**,会留下
   `[submodule "llmwiki"] path = docs` 这种半截状态。要连 section 名、
   `.git/config` 段名、`.git/modules/<name>/` 目录、子仓 `.git` 文件里的
   `gitdir:` 一起改。脚本见本条最后。
2. **改名前必须先确认目标名没被占用**。`hello-agents` 已有一个被跟踪的 `docs/`
   (上游教材),`git mv study docs` 变成了「移进去」而非「改名」,还连带把
   `.git/modules/study` 改错、写了个假的 `docs/.git`。已完整回退,该仓改用
   `notes/`。
3. **`hello-agents` 的默认分支是 `my-learning`,不是 `main`**。

`agent-wiki discover` 是「哪些仓有 wiki」的权威查法,一行输出、永不漂移。

### 6.2c 知识层收敛,已完成

用户对着散报的 9 个问题给了句"总是解决不完,收敛不掉"。重新诊断后结论是:**它们
不是 9 件事,是同一个主要矛盾的次生症状** —— 新旧两套 wiki 实现并存,切换做了一半。

而且挖出两条**用户早就拍板、从没执行**的决议(上一轮交接第 3 节):

- 决议 ⑥「wiki 按仓拆,根 wiki 收窄成无主的」→「跨仓」准入条件当场作废
- 决议 ③「不用 `.claude/commands/`」→ `/wiki:*` 7 个命令本就在删除清单里

我此前**两次**回填 `/wiki:*` 的路径 —— 给一个已经决定要拆掉的东西打补丁。
**教训:动手前先查交接的"已决议"节。**

四个阶段全部执行完:

**P1 补能力**(agent-wiki `9ef97a9`)。graph×3 + stats 共 1369 行照抄再做外科手术,
不重写 —— 重写必然引入静默漂移。graph 做成 optional extra(需 PyYAML,而不变式是
"核心零第三方依赖")。验收红线是 `graph extract` 与基线**逐行比对**。

**P2 退役**(agent-wiki `c7107e0` + 根仓 `4a4c077`)。删除前列了张 13 项资产去处表,
逐项核对才动手 —— 核对中差点丢两样:`architecture.md` 的设计论证一节、`assets/`
的 graph 种子模板(`agent-wiki init` 完全没有种 graph 层的能力)。都已补。

**P3 文档**(同 `4a4c077`)。`references/wiki.md` 整篇重写。

**P4 收尾**(agent-wiki `5623e2e` + 8 个仓)。四个仓建 wiki 结构;44 页标 published;
三个工具缺口。

本轮修掉的 bug 里有 6 个是我自己引入或漏掉的,其中**两次是"假绿"**:
验收脚本没查退出码,`graph extract` 其实报了 argparse 错、文件没重建,diff 比的是
没动过的原文件;以及 `findings.get("errors")` 永远为空,等于 graph lint 从不报错。
**教训:验收脚本必须先删产物、再查退出码。**

### 6.3 接回工作区入口

**先核实前提**：`bin/ws` 在根仓里**并不存在**。它是上一轮 workflow-rebuild-v2
的 P3.5 计划过、从未建出来的文件（见该轮 HANDOFF 第 171、178 行）。所以这一步
要么是「新建 `bin/ws`」而非「改造」，要么该重新问用户是否还需要这个入口 ——
`agent-wiki` 已经是用户级 CLI，`bin/ws wiki` 是否还有存在价值需要用户判断。

若确认要建，让 `bin/ws wiki` 成为薄包装，调用：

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

### 6.5 Push，已完成

本轮 8 个仓全部 push 完毕，清单见第 5 节。`workspace-notes` 的私有远端
`git@github.com:rf-s-ca-us/workspace-notes.git` 是本轮新建的。

往后仍是硬约束：**用户没明确说 push 就不要 push**，也不 amend / force push /
`git reset --hard`。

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

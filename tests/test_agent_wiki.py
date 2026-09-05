from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_wiki.config import CONFIG_NAME, discover, load_config, resolve_target
from agent_wiki.doctor import doctor
from agent_wiki.frontmatter import parse, set_scalar
from agent_wiki.initializer import initialize
from agent_wiki.lint import lint, suggest_pages, summary
from agent_wiki.search import backlinks, search, top_linked
from agent_wiki.status import wiki_status
from agent_wiki.stats import stats
from agent_wiki.workflow import propose, publish, review
from scripts.install_skill import install


SOURCE_PAGE = """---
type: source
title: "证据"
status: published
tags: [test]
raw: raw/evidence.md
ingested: 2026-09-05
created: 2026-09-05
updated: 2026-09-05
---

# 证据

反向传播需要沿计算图反向应用链式法则。
"""

CONCEPT_PAGE = """---
type: concept
title: "反向传播"
status: review
tags: [deep-learning]
sources: [evidence]
created: 2026-09-05
updated: 2026-09-05
---

# 反向传播

梯度沿着计算图反向传播。参见 [[evidence]]。
"""


GRAPH_ONTOLOGY = """node_types:
  concept:
    description: An idea or method.
  source:
    description: One ingested source.
predicates:
  depends_on:
    subject_types: [concept]
    object_types: [concept]
"""

GRAPH_CONCEPT_PAGE = """---
type: concept
title: "\u94fe\u5f0f\u6cd5\u5219"
status: published
tags: [deep-learning]
sources: [evidence]
created: 2026-09-05
updated: 2026-09-05
graph:
  relationships:
    - predicate: depends_on
      object: concept:backpropagation
      source: evidence
      evidence: "\u94fe\u5f0f\u6cd5\u5219\u662f\u53cd\u5411\u4f20\u64ad\u7684\u524d\u63d0"
      confidence: high
      status: current
---

# \u94fe\u5f0f\u6cd5\u5219

\u53c2\u89c1 [[backpropagation]] \u4e0e [[evidence]]\u3002
"""


class AgentWikiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        initialize(self.root, obsidian=True)
        (self.root / "raw" / "evidence.md").write_text("raw evidence\n", encoding="utf-8")
        (self.root / "wiki" / "sources" / "evidence.md").write_text(SOURCE_PAGE, encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_initialization_and_discovery(self) -> None:
        self.assertTrue((self.root / CONFIG_NAME).is_file())
        self.assertTrue((self.root / "wiki" / "review.base").is_file())
        configs = discover(self.root)
        self.assertEqual([config.wiki_root for config in configs], [(self.root / "wiki").resolve()])
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            initialize(self.root)

    def test_initialization_refuses_existing_unconfigured_wiki(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wiki = root / "wiki"
            wiki.mkdir()
            (wiki / "index.md").write_text("# Existing\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "existing wiki"):
                initialize(root)
            self.assertFalse((root / CONFIG_NAME).exists())

    def test_configuration_paths_cannot_escape_project(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(ValueError, "relative path"):
                initialize(root, raw_dir="../outside")

            root.mkdir(exist_ok=True)
            config_path = root / CONFIG_NAME
            config_path.write_text(
                json.dumps({"schema_version": 1, "wiki_dir": "wiki", "raw_dir": "/"}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "relative path"):
                load_config(config_path)

    def test_frontmatter_parser_and_scalar_update(self) -> None:
        parsed = parse(CONCEPT_PAGE)
        self.assertEqual(parsed.values["tags"], ["deep-learning"])
        updated = set_scalar(CONCEPT_PAGE, "status", "published")
        self.assertEqual(parse(updated).values["status"], "published")
        self.assertIn("# 反向传播", updated)

    def test_lint_valid_pages_and_detects_broken_link(self) -> None:
        concept = self.root / "wiki" / "concepts" / "backpropagation.md"
        concept.write_text(CONCEPT_PAGE, encoding="utf-8")
        config = resolve_target(self.root)
        counts = summary(lint(config))
        self.assertEqual(counts["errors"], 0)

        concept.write_text(CONCEPT_PAGE.replace("[[evidence]]", "[[missing]]"), encoding="utf-8")
        findings = lint(config)
        self.assertIn("broken-wikilink", {finding.code for finding in findings})

    def test_cjk_search_and_status(self) -> None:
        concept = self.root / "wiki" / "concepts" / "backpropagation.md"
        concept.write_text(CONCEPT_PAGE, encoding="utf-8")
        config = load_config(self.root / CONFIG_NAME)
        results = search([config], "梯度 计算图")
        self.assertEqual(results[0].page.slug, "backpropagation")

        status = wiki_status(config)
        self.assertEqual(len(status["review_queue"]), 1)

    def test_propose_forces_review_and_publish_validates(self) -> None:
        draft = self.root / "draft.md"
        draft.write_text(CONCEPT_PAGE.replace("status: review", "status: inbox"), encoding="utf-8")
        config = resolve_target(self.root)
        transition = propose(config, draft, "concepts/backpropagation.md")
        self.assertEqual(transition.status, "review")
        self.assertEqual(parse(transition.path.read_text(encoding="utf-8")).values["status"], "review")

        published = publish(config, "concepts/backpropagation.md")
        self.assertEqual(published.status, "published")
        self.assertEqual(parse(published.path.read_text(encoding="utf-8")).values["status"], "published")

    def test_human_placeholder_blocks_publish(self) -> None:
        config_path = self.root / CONFIG_NAME
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        payload["human_owned_sections"] = [
            {"heading": "## [B] 你的总结", "placeholder": "（待你 generate）"}
        ]
        config_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        config = load_config(config_path)

        draft = self.root / "human-draft.md"
        draft.write_text(
            CONCEPT_PAGE + "\n## [B] 你的总结\n\n（待你 generate）\n",
            encoding="utf-8",
        )
        propose(config, draft, "concepts/human-note.md")
        with self.assertRaisesRegex(ValueError, "human-action-required"):
            publish(config, "concepts/human-note.md")
        text = (self.root / "wiki" / "concepts" / "human-note.md").read_text(encoding="utf-8")
        self.assertEqual(parse(text).values["status"], "review")


    def test_stats_agrees_with_lint_about_what_counts_as_a_page(self) -> None:
        concept = self.root / "wiki" / "concepts" / "backpropagation.md"
        concept.write_text(CONCEPT_PAGE, encoding="utf-8")
        config = resolve_target(self.root)

        result = stats(config)
        # index.md / log.md / SCHEMA.md 不是内容页,stats 与 lint 必须口径一致。
        self.assertEqual(result.pages, 2)
        self.assertEqual(dict(result.by_type)["concept"], 1)
        self.assertEqual(dict(result.by_directory)["concepts"], 1)
        self.assertGreater(result.links, 0)
        self.assertEqual(result.index_lines, (config.wiki_root / "index.md").read_text(
            encoding="utf-8").count("\n") + 1)

    def test_graph_extract_is_reproducible_and_lint_reads_the_same_edges(self) -> None:
        try:
            from agent_wiki.graph import compile_graph, finding_count, graph_lint
        except Exception as exc:  # pragma: no cover - only without the graph extra
            self.skipTest(f"graph extra unavailable: {exc}")

        wiki = self.root / "wiki"
        (wiki / "concepts").mkdir(parents=True, exist_ok=True)
        (wiki / "concepts" / "backpropagation.md").write_text(CONCEPT_PAGE, encoding="utf-8")
        (wiki / "concepts" / "chain-rule.md").write_text(GRAPH_CONCEPT_PAGE, encoding="utf-8")
        (wiki / "graph").mkdir(exist_ok=True)
        (wiki / "graph" / "ontology.yaml").write_text(GRAPH_ONTOLOGY, encoding="utf-8")

        first = compile_graph(wiki)
        nodes_text = (wiki / "graph" / "nodes.jsonl").read_text(encoding="utf-8")
        edges_text = (wiki / "graph" / "edges.jsonl").read_text(encoding="utf-8")
        self.assertEqual(first["nodes"], 3)
        self.assertIn("depends_on", first["by_predicate"])

        # 图是可删除重建的投影:删掉再跑,产物必须逐字节一致。
        for name in ("nodes.jsonl", "edges.jsonl", "graph.sqlite", "graph.graphml"):
            (wiki / "graph" / name).unlink()
        second = compile_graph(wiki)
        self.assertEqual(first, second)
        self.assertEqual(nodes_text, (wiki / "graph" / "nodes.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(edges_text, (wiki / "graph" / "edges.jsonl").read_text(encoding="utf-8"))

        findings = graph_lint(wiki)
        self.assertEqual(finding_count(findings), 0)
        self.assertEqual(findings["summary"]["nodes"], 3)

    def test_graph_lint_refuses_a_pre_graph_wiki_instead_of_inventing_an_ontology(self) -> None:
        try:
            from agent_wiki.graph import graph_lint
        except Exception as exc:  # pragma: no cover - only without the graph extra
            self.skipTest(f"graph extra unavailable: {exc}")

        with self.assertRaisesRegex(FileNotFoundError, "pre-graph"):
            graph_lint(self.root / "wiki")

    def test_source_one_of_groups_accept_either_shape(self) -> None:
        config_path = self.root / CONFIG_NAME
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        payload["source_required_frontmatter"] = ["ingested"]
        payload["source_one_of_frontmatter"] = [["raw"], ["url", "retrieved"]]
        config_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        page = self.root / "wiki" / "sources" / "url-only.md"
        base = ('---\ntype: source\ntitle: "URL"\nstatus: published\ntags: [t]\n'
                "ingested: 2026-09-05\ncreated: 2026-09-05\nupdated: 2026-09-05\n{extra}---\n\n"
                "# URL\n\n参见 [[evidence]]。\n")

        # url + retrieved 齐全 → 通过;两组都不齐 → 报 missing-alternative。
        page.write_text(base.format(extra="url: https://example.com\nretrieved: 2026-09-05\n"),
                        encoding="utf-8")
        codes = {item.code for item in lint(resolve_target(self.root))}
        self.assertNotIn("missing-alternative", codes)

        page.write_text(base.format(extra="url: https://example.com\n"), encoding="utf-8")
        codes = {item.code for item in lint(resolve_target(self.root))}
        self.assertIn("missing-alternative", codes)

    def test_review_moves_status_without_touching_the_body(self) -> None:
        page = self.root / "wiki" / "concepts" / "backpropagation.md"
        page.write_text(CONCEPT_PAGE.replace("status: review", "status: published"), encoding="utf-8")
        config = resolve_target(self.root)

        before_body = parse(page.read_text(encoding="utf-8")).body
        result = review(config, "concepts/backpropagation.md")
        self.assertEqual((result.previous_status, result.status), ("published", "review"))
        after = parse(page.read_text(encoding="utf-8"))
        self.assertEqual(after.values["status"], "review")
        self.assertEqual(after.body, before_body)

        # 已在 review 的页面拒绝重复转移;不存在的页面不创建。
        with self.assertRaisesRegex(ValueError, "already in review"):
            review(config, "concepts/backpropagation.md")
        with self.assertRaisesRegex(ValueError, "does not exist"):
            review(config, "concepts/nothing-here.md")

    def test_init_can_seed_the_graph_layer_and_it_lints_clean(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            initialize(root, graph=True)
            graph_root = root / "wiki" / "graph"
            # ontology 是 canonical;sqlite/graphml 是可重建投影,种子里就该被 ignore。
            self.assertTrue((graph_root / "ontology.yaml").is_file())
            self.assertTrue((graph_root / "README.md").is_file())
            self.assertIn("graph.sqlite", (graph_root / ".gitignore").read_text(encoding="utf-8"))

            try:
                from agent_wiki.graph import finding_count, graph_lint
            except Exception as exc:  # pragma: no cover - only without the graph extra
                self.skipTest(f"graph extra unavailable: {exc}")
            self.assertEqual(finding_count(graph_lint(root / "wiki")), 0)

        # 不带 --graph 时不种,graph 始终是可选层。
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            initialize(root)
            self.assertFalse((root / "wiki" / "graph").exists())

    def test_backlinks_and_hubs_use_resolved_wikilinks(self) -> None:
        concept = self.root / "wiki" / "concepts" / "backpropagation.md"
        concept.write_text(CONCEPT_PAGE, encoding="utf-8")
        config = resolve_target(self.root)

        inbound = backlinks([config], "evidence")
        self.assertEqual([str(item.page.relative_path) for item in inbound],
                         ["concepts/backpropagation.md"])
        self.assertEqual(backlinks([config], "nonexistent"), [])
        self.assertEqual(top_linked([config], 5), [("evidence", 1)])

    def test_suggest_pages_only_proposes_and_respects_the_minimum(self) -> None:
        config = resolve_target(self.root)
        wiki = self.root / "wiki" / "concepts"
        wiki.mkdir(parents=True, exist_ok=True)
        for index in range(3):
            (wiki / f"page-{index}.md").write_text(
                "---\ntype: concept\ntitle: \"P\"\ntags: [t]\nsources: [evidence]\n"
                "created: 2026-09-05\nupdated: 2026-09-05\n---\n\n"
                "Gradient Descent shows up here. See [[evidence]].\n",
                encoding="utf-8",
            )
        phrases = [item["phrase"] for item in suggest_pages(config, minimum=3)]
        self.assertIn("Gradient Descent", phrases)
        # 阈值以下不提议;它只提建议,永远不创建页面。
        self.assertEqual(suggest_pages(config, minimum=4), [])
        self.assertFalse((wiki / "gradient-descent.md").exists())

    def test_doctor_requires_canonical_files_to_be_tracked(self) -> None:
        config = resolve_target(self.root)
        initial_codes = {finding.code for finding in doctor(config)}
        self.assertIn("no-git-repository", initial_codes)

        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        findings = doctor(config)
        self.assertNotIn(
            "untracked-canonical",
            {finding.code for finding in findings},
        )
        self.assertEqual(sum(finding.severity == "error" for finding in findings), 0)

    def test_skill_installer_uses_one_source_and_refuses_overwrite(self) -> None:
        source = self.root / "skill-source"
        source.mkdir()
        (source / "SKILL.md").write_text("---\nname: agent-wiki\n---\n", encoding="utf-8")
        home = self.root / "home"
        results = install(["codex", "claude", "hermes"], home=home, source=source)
        self.assertEqual({result.action for result in results}, {"symlink"})
        self.assertTrue((home / ".agents" / "skills" / "agent-wiki").is_symlink())
        repeated = install(["codex"], home=home, source=source)
        self.assertEqual(repeated[0].action, "unchanged")

        other = self.root / "other-skill"
        other.mkdir()
        (other / "SKILL.md").write_text("other\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
            install(["codex"], home=home, source=other)


if __name__ == "__main__":
    unittest.main()

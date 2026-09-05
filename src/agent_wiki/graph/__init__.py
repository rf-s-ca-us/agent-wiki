"""Optional typed-graph layer.

Markdown stays canonical. Everything under `wiki/graph/` is a regenerable
projection and may be deleted at any time. Needs the `graph` extra (PyYAML).

The submodule `extract` and the function it exports share a name, so the
function is re-exported as `compile_graph` — importing it as `extract` would
shadow the module and break `lint`'s use of `build_edges`.
"""

from .extract import MissingGraphDependency
from .extract import extract as compile_graph
from .lint import finding_count, graph_lint
from .query import render as render_query, run_query

__all__ = ["MissingGraphDependency", "compile_graph", "graph_lint", "finding_count", "run_query", "render_query"]

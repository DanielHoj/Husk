"""Tests for the GraphView widget."""

import pytest
from textual.app import App, ComposeResult

from ideaflow.core.models import Idea
from ideaflow.tui.widgets.graph import GraphView


class GraphApp(App):
    def compose(self) -> ComposeResult:
        yield GraphView()


@pytest.mark.asyncio
async def test_graph_view_shows_links():
    idea = Idea(title="Main idea")
    linked = [Idea(title="Linked one"), Idea(title="Linked two")]
    similar = [{"idea": Idea(title="Similar"), "score": 0.85}]

    app = GraphApp()
    async with app.run_test() as pilot:
        graph = app.query_one(GraphView)
        graph.show_graph(idea, linked, similar)
        content = graph.render_content()
        assert "Main idea" in content
        assert "Linked one" in content
        assert "Similar" in content
        assert "0.85" in content


@pytest.mark.asyncio
async def test_graph_view_empty():
    idea = Idea(title="Lonely idea")

    app = GraphApp()
    async with app.run_test() as pilot:
        graph = app.query_one(GraphView)
        graph.show_graph(idea, [], [])
        content = graph.render_content()
        assert "No connections" in content

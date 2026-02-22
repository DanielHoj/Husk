"""End-to-end test exercising the full workflow."""
import json

from typer.testing import CliRunner

from ideaflow.cli.app import app

runner = CliRunner()


def test_full_workflow(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEAFLOW_DB", str(tmp_path / "test.db"))

    # Add ideas
    runner.invoke(app, ["add", "Build a RAG pipeline", "--tag", "ai", "--tag", "project"])
    runner.invoke(app, ["add", "Vector search with sqlite-vec", "--tag", "ai"])
    runner.invoke(app, ["add", "Buy groceries", "--tag", "personal"])

    # List all
    result = runner.invoke(app, ["list", "--json"])
    ideas = json.loads(result.stdout)
    assert len(ideas) == 3

    # Filter by tag
    result = runner.invoke(app, ["list", "--tag", "ai", "--json"])
    ai_ideas = json.loads(result.stdout)
    assert len(ai_ideas) == 2

    # Search
    result = runner.invoke(app, ["search", "embedding database"])
    assert result.exit_code == 0

    # Todo workflow
    idea_id = ideas[0]["id"]
    runner.invoke(app, ["todo", idea_id[:8]])
    runner.invoke(app, ["wip", idea_id[:8]])
    runner.invoke(app, ["done", idea_id[:8]])

    result = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(result.stdout)["status"] == "done"

    # Link two ideas
    id_a = ideas[0]["id"]
    id_b = ideas[1]["id"]
    runner.invoke(app, ["link", id_a[:8], id_b[:8]])

    result = runner.invoke(app, ["graph", id_a[:8], "--json"])
    graph = json.loads(result.stdout)
    assert len(graph["linked"]) == 1

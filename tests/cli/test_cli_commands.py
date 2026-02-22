# tests/cli/test_cli_commands.py
import json

import pytest
from typer.testing import CliRunner

from ideaflow.cli.app import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def use_tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEAFLOW_DB", str(tmp_path / "test.db"))


def _add_and_get_id(title: str) -> str:
    runner.invoke(app, ["add", title])
    result = runner.invoke(app, ["list", "--json"])
    ideas = json.loads(result.stdout)
    return next(i["id"] for i in ideas if i["title"] == title)


def test_tag_add():
    idea_id = _add_and_get_id("Tag target")
    result = runner.invoke(app, ["tag", idea_id[:8], "add", "newtag"])
    assert result.exit_code == 0
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    data = json.loads(show.stdout)
    assert "newtag" in data["tags"]


def test_tag_rm():
    runner.invoke(app, ["add", "Tag rm test", "--tag", "old"])
    result = runner.invoke(app, ["list", "--json"])
    idea_id = json.loads(result.stdout)[0]["id"]
    runner.invoke(app, ["tag", idea_id[:8], "rm", "old"])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    data = json.loads(show.stdout)
    assert "old" not in data["tags"]


def test_link_and_graph():
    id_a = _add_and_get_id("Link A")
    id_b = _add_and_get_id("Link B")
    result = runner.invoke(app, ["link", id_a[:8], id_b[:8]])
    assert result.exit_code == 0

    result = runner.invoke(app, ["graph", id_a[:8]])
    assert result.exit_code == 0
    assert "Link B" in result.stdout


def test_unlink():
    id_a = _add_and_get_id("Unlink A")
    id_b = _add_and_get_id("Unlink B")
    runner.invoke(app, ["link", id_a[:8], id_b[:8]])
    runner.invoke(app, ["unlink", id_a[:8], id_b[:8]])
    result = runner.invoke(app, ["graph", id_a[:8]])
    assert "Unlink B" not in result.stdout


def test_todo_workflow():
    idea_id = _add_and_get_id("Todo item")
    runner.invoke(app, ["todo", idea_id[:8]])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(show.stdout)["status"] == "pending"

    runner.invoke(app, ["wip", idea_id[:8]])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(show.stdout)["status"] == "in_progress"

    runner.invoke(app, ["done", idea_id[:8]])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(show.stdout)["status"] == "done"


def test_list_todo_filter():
    _add_and_get_id("Not a todo")
    todo_id = _add_and_get_id("Is a todo")
    runner.invoke(app, ["todo", todo_id[:8]])
    result = runner.invoke(app, ["list", "--todo"])
    assert "Is a todo" in result.stdout
    assert "Not a todo" not in result.stdout

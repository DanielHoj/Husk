"""Tests for the IdeaEditor widget."""

import pytest
from textual.app import App, ComposeResult

from ideaflow.core.models import Idea
from ideaflow.tui.widgets.editor import IdeaEditor


class EditorApp(App):
    def compose(self) -> ComposeResult:
        yield IdeaEditor()


@pytest.mark.asyncio
async def test_editor_loads_idea():
    idea = Idea(title="Edit me", body="Body text", tags=["tag1", "tag2"])

    app = EditorApp()
    async with app.run_test() as pilot:
        editor = app.query_one(IdeaEditor)
        editor.load_idea(idea)
        assert editor.title_input.value == "Edit me"
        assert editor.body_input.text == "Body text"
        assert editor.tags_input.value == "tag1, tag2"


@pytest.mark.asyncio
async def test_editor_get_values():
    app = EditorApp()
    async with app.run_test() as pilot:
        editor = app.query_one(IdeaEditor)
        editor.load_idea(Idea(title="Test", body="Body", tags=["a"]))
        values = editor.get_values()
        assert values["title"] == "Test"
        assert values["body"] == "Body"
        assert values["tags"] == ["a"]


@pytest.mark.asyncio
async def test_editor_clear():
    app = EditorApp()
    async with app.run_test() as pilot:
        editor = app.query_one(IdeaEditor)
        editor.load_idea(Idea(title="Test", body="Body"))
        editor.clear()
        assert editor.title_input.value == ""
        assert editor.body_input.text == ""
        assert editor.tags_input.value == ""

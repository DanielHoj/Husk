"""Inline idea editor widget."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Input, Label, TextArea

from ideaflow.core.models import Idea


class IdeaEditor(Widget):
    """Inline editor for creating or editing ideas."""

    DEFAULT_CSS = """
    IdeaEditor {
        height: 1fr;
        padding: 1 2;
    }
    IdeaEditor Input {
        margin-bottom: 1;
    }
    IdeaEditor TextArea {
        height: 1fr;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label("Title:")
            yield Input(id="editor-title", placeholder="Idea title")
            yield Label("Body:")
            yield TextArea(id="editor-body")
            yield Label("Tags (comma-separated):")
            yield Input(id="editor-tags", placeholder="tag1, tag2")

    @property
    def title_input(self) -> Input:
        return self.query_one("#editor-title", Input)

    @property
    def body_input(self) -> TextArea:
        return self.query_one("#editor-body", TextArea)

    @property
    def tags_input(self) -> Input:
        return self.query_one("#editor-tags", Input)

    def load_idea(self, idea: Idea) -> None:
        self.title_input.value = idea.title
        self.body_input.text = idea.body
        self.tags_input.value = ", ".join(idea.tags)

    def clear(self) -> None:
        self.title_input.value = ""
        self.body_input.text = ""
        self.tags_input.value = ""

    def get_values(self) -> dict:
        tags_raw = self.tags_input.value.strip()
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()] if tags_raw else []
        return {
            "title": self.title_input.value,
            "body": self.body_input.text,
            "tags": tags,
        }

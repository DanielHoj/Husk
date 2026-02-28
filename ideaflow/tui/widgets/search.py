"""Search input widget with message on submit."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input


class SearchInput(Widget):
    """Search bar that emits Submitted message on enter."""

    DEFAULT_CSS = """
    SearchInput {
        height: 3;
        dock: bottom;
    }
    """

    class Submitted(Message):
        """Posted when the user submits a search query."""

        def __init__(self, query: str) -> None:
            self.query = query
            super().__init__()

    def compose(self) -> ComposeResult:
        yield Input(id="search-input", placeholder="/ search...")

    @property
    def input(self) -> Input:
        return self.query_one("#search-input", Input)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        query = event.value.strip()
        if query:
            self.post_message(self.Submitted(query))

    def clear(self) -> None:
        self.input.value = ""

    def focus_input(self) -> None:
        self.input.focus()

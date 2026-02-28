"""Scrollable idea list widget."""

from __future__ import annotations

from typing import TYPE_CHECKING

from textual.widgets import OptionList
from textual.widgets.option_list import Option

if TYPE_CHECKING:
    from ideaflow.core.store import IdeaStore


class IdeaList(OptionList):
    """Displays ideas as a scrollable list."""

    DEFAULT_CSS = """
    IdeaList {
        height: 1fr;
    }
    """

    def __init__(self, store: IdeaStore, **kwargs) -> None:
        super().__init__(**kwargs)
        self.store = store
        self._idea_ids: list[str] = []

    def on_mount(self) -> None:
        self.refresh_ideas()

    def refresh_ideas(self, tag: str | None = None, todo_only: bool = False) -> None:
        """Reload ideas from the store and repopulate the list."""
        ideas = self.store.list_ideas(tag=tag, todo_only=todo_only)
        self._idea_ids = [idea.id for idea in ideas]
        self.clear_options()
        for idea in ideas:
            tags_str = f" [{', '.join(idea.tags)}]" if idea.tags else ""
            status_str = f" [{idea.status}]" if idea.status else ""
            label = f"{idea.id[:8]} | {idea.title}{tags_str}{status_str}"
            self.add_option(Option(label, id=idea.id))

    @property
    def selected_idea_id(self) -> str | None:
        """Return the idea ID of the currently highlighted item."""
        if self.highlighted is not None and self.highlighted < len(self._idea_ids):
            return self._idea_ids[self.highlighted]
        return None

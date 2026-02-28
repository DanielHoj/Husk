"""Read-only detail view for an idea."""

from __future__ import annotations

from textual.reactive import reactive
from textual.widget import Widget

from ideaflow.core.models import Idea


class DetailView(Widget):
    """Displays full details of a selected idea."""

    DEFAULT_CSS = """
    DetailView {
        height: 1fr;
        padding: 1 2;
    }
    """

    idea: reactive[Idea | None] = reactive(None)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._linked: list[Idea] = []
        self._similar: list[dict] = []

    def show_idea(
        self,
        idea: Idea,
        linked: list[Idea] | None = None,
        similar: list[dict] | None = None,
    ) -> None:
        self._linked = linked or []
        self._similar = similar or []
        self.idea = idea

    def clear_idea(self) -> None:
        self._linked = []
        self._similar = []
        self.idea = None

    def render_content(self) -> str:
        if self.idea is None:
            return "Select an idea to view details."

        idea = self.idea
        lines = [
            f"# {idea.title}",
            f"ID: {idea.id}",
            "",
        ]
        if idea.body:
            lines.append(idea.body)
            lines.append("")
        if idea.tags:
            lines.append(f"Tags: {', '.join(idea.tags)}")
        if idea.status:
            lines.append(f"Status: {idea.status}")
        lines.append(f"Created: {idea.created_at}")
        lines.append(f"Updated: {idea.updated_at}")

        if self._linked:
            lines.append("")
            lines.append("Links:")
            for l in self._linked:
                lines.append(f"  {l.id[:8]}  {l.title}")

        if self._similar:
            lines.append("")
            lines.append("Similar:")
            for s in self._similar:
                lines.append(f"  {s['idea'].id[:8]}  {s['idea'].title} ({s['score']:.2f})")

        return "\n".join(lines)

    def render(self) -> str:
        return self.render_content()

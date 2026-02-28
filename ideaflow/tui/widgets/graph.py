"""Graph/links view widget."""

from __future__ import annotations

from textual.widget import Widget

from ideaflow.core.models import Idea


class GraphView(Widget):
    """Shows linked and similar ideas for a given idea."""

    DEFAULT_CSS = """
    GraphView {
        height: 1fr;
        padding: 1 2;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._idea: Idea | None = None
        self._linked: list[Idea] = []
        self._similar: list[dict] = []

    def show_graph(self, idea: Idea, linked: list[Idea], similar: list[dict]) -> None:
        self._idea = idea
        self._linked = linked
        self._similar = similar
        self.refresh()

    def render_content(self) -> str:
        if self._idea is None:
            return ""

        lines = [f"Graph: {self._idea.title} [{self._idea.id[:8]}]"]

        if self._linked:
            lines.append("")
            lines.append("Linked:")
            for l in self._linked:
                lines.append(f"  {l.id[:8]}  {l.title}")

        if self._similar:
            lines.append("")
            lines.append("Similar:")
            for s in self._similar:
                lines.append(f"  {s['idea'].id[:8]}  {s['idea'].title} ({s['score']:.2f})")

        if not self._linked and not self._similar:
            lines.append("")
            lines.append("No connections yet.")

        return "\n".join(lines)

    def render(self) -> str:
        return self.render_content()

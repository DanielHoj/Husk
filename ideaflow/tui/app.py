"""Main Textual TUI application for ideaflow."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from textual import events
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Static

from ideaflow.core.db import get_connection, init_db
from ideaflow.tui.vim import VimMode, VimState
from ideaflow.tui.widgets.detail import DetailView
from ideaflow.tui.widgets.editor import IdeaEditor
from ideaflow.tui.widgets.graph import GraphView
from ideaflow.tui.widgets.idea_list import IdeaList
from ideaflow.tui.widgets.search import SearchInput

if TYPE_CHECKING:
    from ideaflow.core.store import IdeaStore

VIEW_DETAIL = "detail"
VIEW_EDITOR = "editor"
VIEW_GRAPH = "graph"


class IdeaflowApp(App):
    """Ideaflow TUI — full-screen idea dashboard."""

    CSS_PATH = "theme.tcss"

    def __init__(self, store: IdeaStore | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        if store is not None:
            self.store = store
        else:
            db_path = os.environ.get("IDEAFLOW_DB")
            conn = get_connection(db_path)
            init_db(conn)
            from ideaflow.core.store import IdeaStore as _IdeaStore
            self.store = _IdeaStore(conn)
        self.vim = VimState()
        self._current_view = VIEW_DETAIL
        self._editing_idea_id: str | None = None
        self._in_search = False

    def compose(self) -> ComposeResult:
        with Horizontal():
            with Vertical(id="left-panel"):
                yield Static("", id="filter-label")
                yield IdeaList(self.store, id="idea-list")
                yield SearchInput(id="search")
            with Vertical(id="right-panel"):
                yield DetailView(id="detail")
                yield IdeaEditor(id="editor")
                yield GraphView(id="graph-view")
        yield Static("-- NORMAL --", id="mode-indicator")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#editor", IdeaEditor).display = False
        self.query_one("#graph-view", GraphView).display = False
        idea_list = self.query_one("#idea-list", IdeaList)
        idea_list.focus()
        if idea_list.option_count > 0:
            idea_list.highlighted = 0

    def _show_view(self, view: str) -> None:
        self.query_one("#detail", DetailView).display = view == VIEW_DETAIL
        self.query_one("#editor", IdeaEditor).display = view == VIEW_EDITOR
        self.query_one("#graph-view", GraphView).display = view == VIEW_GRAPH
        self._current_view = view

    def _update_mode_indicator(self) -> None:
        mode_label = self.query_one("#mode-indicator", Static)
        if self.vim.mode == VimMode.NORMAL:
            mode_label.update("-- NORMAL --")
        elif self.vim.mode == VimMode.INSERT:
            mode_label.update("-- INSERT --")
        elif self.vim.mode == VimMode.COMMAND:
            mode_label.update(f":{self.vim.command_buffer}")

    def _selected_idea(self):
        idea_list = self.query_one("#idea-list", IdeaList)
        idea_id = idea_list.selected_idea_id
        if idea_id:
            return self.store.get(idea_id)
        return None

    def _show_detail_for_selected(self) -> None:
        idea = self._selected_idea()
        if idea:
            graph = self.store.get_graph(idea.id)
            detail = self.query_one("#detail", DetailView)
            detail.show_idea(idea, linked=graph["linked"], similar=graph["similar"])

    def on_option_list_highlighted(self, event) -> None:
        if self._current_view == VIEW_DETAIL:
            self._show_detail_for_selected()

    def on_key(self, event: events.Key) -> None:
        # In insert mode, let all keys pass through to the focused widget
        if self.vim.mode == VimMode.INSERT and event.key != "escape":
            return

        key_name = event.key if len(event.key) > 1 else event.character or event.key

        if self.vim.mode == VimMode.COMMAND:
            event.prevent_default()
            event.stop()
            action = self.vim.handle_key(key_name)
            self._update_mode_indicator()
            if action == "command_exec":
                self._execute_command(self.vim.last_command)
            return

        event.prevent_default()
        event.stop()
        action = self.vim.handle_key(key_name)
        self._update_mode_indicator()

        if action is not None:
            self._handle_vim_action(action)

    def _handle_vim_action(self, action: str) -> None:
        idea_list = self.query_one("#idea-list", IdeaList)

        if action == "cursor_down":
            idea_list.action_cursor_down()
        elif action == "cursor_up":
            idea_list.action_cursor_up()
        elif action == "jump_top":
            idea_list.highlighted = 0
        elif action == "jump_bottom":
            if idea_list.option_count > 0:
                idea_list.highlighted = idea_list.option_count - 1
        elif action == "half_page_down":
            idea_list.scroll_down(animate=False)
        elif action == "half_page_up":
            idea_list.scroll_up(animate=False)
        elif action == "focus_detail":
            self._show_detail_for_selected()
        elif action == "search":
            self._in_search = True
            self.vim.mode = VimMode.INSERT
            self._update_mode_indicator()
            self.query_one("#search", SearchInput).focus_input()
        elif action in ("enter_insert", "edit"):
            self._start_editing()
        elif action == "add":
            self._start_adding()
        elif action == "exit_insert":
            if self._in_search:
                self._exit_search()
            else:
                self._finish_editing()
        elif action == "delete":
            self._delete_selected()
        elif action == "cycle_todo":
            self._cycle_todo()
        elif action == "graph":
            self._show_graph()
        elif action == "enter_command":
            self._update_mode_indicator()

    def _start_editing(self) -> None:
        idea = self._selected_idea()
        if not idea:
            return
        self._editing_idea_id = idea.id
        editor = self.query_one("#editor", IdeaEditor)
        editor.load_idea(idea)
        self._show_view(VIEW_EDITOR)
        editor.title_input.focus()

    def _start_adding(self) -> None:
        self._editing_idea_id = None
        editor = self.query_one("#editor", IdeaEditor)
        editor.clear()
        self._show_view(VIEW_EDITOR)
        editor.title_input.focus()

    def _exit_search(self) -> None:
        """Exit search mode: clear filter, restore full list, refocus."""
        self._in_search = False
        self.query_one("#search", SearchInput).clear()
        self.query_one("#filter-label", Static).update("")
        idea_list = self.query_one("#idea-list", IdeaList)
        idea_list.refresh_ideas()
        idea_list.focus()

    def _finish_editing(self) -> None:
        editor = self.query_one("#editor", IdeaEditor)
        values = editor.get_values()

        if not values["title"]:
            self._show_view(VIEW_DETAIL)
            self.query_one("#idea-list", IdeaList).focus()
            return

        if self._editing_idea_id:
            self.store.update(self._editing_idea_id, title=values["title"], body=values["body"])
            idea = self.store.get(self._editing_idea_id)
            for t in list(idea.tags):
                self.store.remove_tag(idea.id, t)
            for t in values["tags"]:
                self.store.add_tag(idea.id, t)
        else:
            self.store.add(title=values["title"], body=values["body"], tags=values["tags"])

        self._editing_idea_id = None
        idea_list = self.query_one("#idea-list", IdeaList)
        idea_list.refresh_ideas()
        self._show_view(VIEW_DETAIL)
        idea_list.focus()
        self._show_detail_for_selected()

    def _delete_selected(self) -> None:
        idea = self._selected_idea()
        if not idea:
            return
        self.store.delete(idea.id)
        idea_list = self.query_one("#idea-list", IdeaList)
        idea_list.refresh_ideas()
        self.query_one("#detail", DetailView).clear_idea()

    def _cycle_todo(self) -> None:
        idea = self._selected_idea()
        if not idea:
            return
        cycle = [None, "pending", "in_progress", "done"]
        current_idx = cycle.index(idea.status) if idea.status in cycle else 0
        next_status = cycle[(current_idx + 1) % len(cycle)]
        self.store.set_status(idea.id, next_status)
        self.query_one("#idea-list", IdeaList).refresh_ideas()
        self._show_detail_for_selected()

    def _show_graph(self) -> None:
        idea = self._selected_idea()
        if not idea:
            return
        graph_data = self.store.get_graph(idea.id)
        self.query_one("#graph-view", GraphView).show_graph(
            idea, graph_data["linked"], graph_data["similar"]
        )
        self._show_view(VIEW_GRAPH)

    def _execute_command(self, cmd: str) -> None:
        parts = cmd.strip().split()
        if not parts:
            return

        if parts[0] == "q":
            self.exit()
        elif parts[0] == "w" and self._current_view == VIEW_EDITOR:
            self._finish_editing()
        elif parts[0] == "tag" and len(parts) >= 3:
            idea = self._selected_idea()
            if not idea:
                return
            if parts[1] == "add":
                self.store.add_tag(idea.id, parts[2])
            elif parts[1] == "rm":
                self.store.remove_tag(idea.id, parts[2])
            self.query_one("#idea-list", IdeaList).refresh_ideas()
            self._show_detail_for_selected()
        elif parts[0] == "link" and len(parts) >= 2:
            idea = self._selected_idea()
            if not idea:
                return
            target = self.store.get_by_prefix(parts[1])
            if target:
                self.store.link(idea.id, target.id)
                self._show_detail_for_selected()

    def on_search_input_submitted(self, event: SearchInput.Submitted) -> None:
        self._in_search = False
        self.vim.mode = VimMode.NORMAL
        query = event.query
        self.query_one("#filter-label", Static).update(f'[search: "{query}"]')

        # Try semantic search first, fall back to title substring match
        results = self.store.search(query)
        if not results:
            all_ideas = self.store.list_ideas()
            query_lower = query.lower()
            results = [i for i in all_ideas if query_lower in i.title.lower()
                       or query_lower in i.body.lower()]

        idea_list = self.query_one("#idea-list", IdeaList)
        idea_list.clear_options()
        idea_list._idea_ids = []
        from textual.widgets.option_list import Option
        for idea in results:
            tags_str = f" [{', '.join(idea.tags)}]" if idea.tags else ""
            status_str = f" [{idea.status}]" if idea.status else ""
            label = f"{idea.id[:8]} | {idea.title}{tags_str}{status_str}"
            idea_list.add_option(Option(label, id=idea.id))
            idea_list._idea_ids.append(idea.id)
        idea_list.focus()
        self._update_mode_indicator()

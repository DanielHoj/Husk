# Ideaflow TUI Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a full-screen Textual TUI for ideaflow with vim keybindings, launched by bare `idea` command.

**Architecture:** Textual App with three-panel layout (idea list + search on left, detail/edit/graph on right). Vim mode state machine in a standalone module translates key events into actions. Reuses existing `IdeaStore` for all data operations.

**Tech Stack:** Textual (TUI framework), existing ideaflow core (SQLite + sqlite-vec + sentence-transformers)

---

### Task 1: Add textual dependency

**Files:**
- Modify: `pyproject.toml:6-12`

**Step 1: Add textual to dependencies**

In `pyproject.toml`, add `"textual>=1.0.0"` to the `dependencies` list:

```toml
dependencies = [
    "typer>=0.15.0",
    "sqlite-vec>=0.1.6",
    "sentence-transformers>=3.0.0",
    "mcp>=1.9.0",
    "python-ulid>=3.0.0",
    "textual>=1.0.0",
]
```

**Step 2: Install**

Run: `uv tool install -e .`
Expected: installs successfully with textual

**Step 3: Verify import**

Run: `python -c "import textual; print(textual.__version__)"`
Expected: prints version >= 1.0.0

**Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "deps: add textual for TUI"
```

---

### Task 2: Vim mode state machine

**Files:**
- Create: `ideaflow/tui/__init__.py`
- Create: `ideaflow/tui/vim.py`
- Create: `tests/tui/__init__.py`
- Create: `tests/tui/test_vim.py`

The vim module is a standalone state machine with no Textual dependency. It tracks mode (Normal/Insert/Command), buffers multi-key sequences (`gg`, `dd`, `Ctrl-d`), and emits semantic action strings.

**Step 1: Write failing tests**

Create `tests/tui/__init__.py` (empty) and `tests/tui/test_vim.py`:

```python
"""Tests for the vim mode state machine."""

import pytest

from ideaflow.tui.vim import VimMode, VimState


class TestVimState:
    def setup_method(self):
        self.vim = VimState()

    def test_initial_mode_is_normal(self):
        assert self.vim.mode == VimMode.NORMAL

    def test_i_enters_insert_mode(self):
        action = self.vim.handle_key("i")
        assert self.vim.mode == VimMode.INSERT
        assert action == "enter_insert"

    def test_e_enters_insert_mode(self):
        action = self.vim.handle_key("e")
        assert self.vim.mode == VimMode.INSERT
        assert action == "edit"

    def test_escape_from_insert_returns_to_normal(self):
        self.vim.handle_key("i")
        action = self.vim.handle_key("escape")
        assert self.vim.mode == VimMode.NORMAL
        assert action == "exit_insert"

    def test_colon_enters_command_mode(self):
        action = self.vim.handle_key("colon")
        assert self.vim.mode == VimMode.COMMAND
        assert action == "enter_command"

    def test_escape_from_command_returns_to_normal(self):
        self.vim.handle_key("colon")
        action = self.vim.handle_key("escape")
        assert self.vim.mode == VimMode.NORMAL
        assert action == "exit_command"

    def test_j_in_normal_mode(self):
        action = self.vim.handle_key("j")
        assert action == "cursor_down"

    def test_k_in_normal_mode(self):
        action = self.vim.handle_key("k")
        assert action == "cursor_up"

    def test_gg_jumps_to_top(self):
        action = self.vim.handle_key("g")
        assert action is None  # buffered
        action = self.vim.handle_key("g")
        assert action == "jump_top"

    def test_g_timeout_clears_buffer(self):
        action = self.vim.handle_key("g")
        assert action is None
        # A non-g key after g should clear buffer and process normally
        action = self.vim.handle_key("j")
        assert action == "cursor_down"

    def test_G_jumps_to_bottom(self):
        action = self.vim.handle_key("G")
        assert action == "jump_bottom"

    def test_dd_deletes(self):
        action = self.vim.handle_key("d")
        assert action is None
        action = self.vim.handle_key("d")
        assert action == "delete"

    def test_d_then_other_clears_buffer(self):
        self.vim.handle_key("d")
        action = self.vim.handle_key("j")
        assert action == "cursor_down"

    def test_slash_starts_search(self):
        action = self.vim.handle_key("slash")
        assert action == "search"

    def test_a_adds_idea(self):
        action = self.vim.handle_key("a")
        assert self.vim.mode == VimMode.INSERT
        assert action == "add"

    def test_t_cycles_todo(self):
        action = self.vim.handle_key("t")
        assert action == "cycle_todo"

    def test_enter_focuses_detail(self):
        action = self.vim.handle_key("enter")
        assert action == "focus_detail"

    def test_gl_shows_graph(self):
        action = self.vim.handle_key("g")
        assert action is None
        action = self.vim.handle_key("l")
        assert action == "graph"

    def test_gf_follows_link(self):
        self.vim.handle_key("g")
        action = self.vim.handle_key("f")
        assert action == "follow_link"

    def test_ctrl_d_half_page_down(self):
        action = self.vim.handle_key("ctrl+d")
        assert action == "half_page_down"

    def test_ctrl_u_half_page_up(self):
        action = self.vim.handle_key("ctrl+u")
        assert action == "half_page_up"

    def test_n_next_search_result(self):
        action = self.vim.handle_key("n")
        assert action == "next_result"

    def test_N_prev_search_result(self):
        action = self.vim.handle_key("N")
        assert action == "prev_result"

    def test_question_mark_shows_help(self):
        action = self.vim.handle_key("question_mark")
        assert action == "help"

    def test_keys_in_insert_mode_are_passthrough(self):
        self.vim.handle_key("i")
        action = self.vim.handle_key("j")
        assert action is None  # passthrough to widget

    def test_command_input_accumulates(self):
        self.vim.handle_key("colon")
        self.vim.handle_key("q")
        assert self.vim.command_buffer == "q"

    def test_command_enter_executes(self):
        self.vim.handle_key("colon")
        self.vim.handle_key("q")
        action = self.vim.handle_key("enter")
        assert action == "command_exec"
        assert self.vim.last_command == "q"
        assert self.vim.mode == VimMode.NORMAL
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_vim.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'ideaflow.tui'`

**Step 3: Write the vim module**

Create `ideaflow/tui/__init__.py` (empty).

Create `ideaflow/tui/vim.py`:

```python
"""Vim mode state machine for the TUI.

Tracks Normal/Insert/Command mode, buffers multi-key sequences,
and translates key events into semantic action strings.
"""

from enum import Enum


class VimMode(Enum):
    NORMAL = "NORMAL"
    INSERT = "INSERT"
    COMMAND = "COMMAND"


# Single-key actions in normal mode
_NORMAL_ACTIONS: dict[str, str] = {
    "j": "cursor_down",
    "k": "cursor_up",
    "G": "jump_bottom",
    "t": "cycle_todo",
    "enter": "focus_detail",
    "n": "next_result",
    "N": "prev_result",
    "question_mark": "help",
    "ctrl+d": "half_page_down",
    "ctrl+u": "half_page_up",
}

# Keys that enter insert mode
_INSERT_TRIGGERS: dict[str, str] = {
    "i": "enter_insert",
    "e": "edit",
    "a": "add",
}

# Two-key sequences starting with 'g'
_G_SEQUENCES: dict[str, str] = {
    "g": "jump_top",
    "l": "graph",
    "f": "follow_link",
}


class VimState:
    """Vim keybinding state machine."""

    def __init__(self) -> None:
        self.mode = VimMode.NORMAL
        self._pending: str | None = None
        self.command_buffer: str = ""
        self.last_command: str = ""

    def handle_key(self, key: str) -> str | None:
        """Process a key event and return an action string, or None.

        Args:
            key: Key name as a string (e.g. "j", "escape", "ctrl+d", "colon").

        Returns:
            Action string if the key triggers an action, None otherwise.
        """
        if self.mode == VimMode.INSERT:
            return self._handle_insert(key)
        if self.mode == VimMode.COMMAND:
            return self._handle_command(key)
        return self._handle_normal(key)

    def _handle_normal(self, key: str) -> str | None:
        # Check pending multi-key sequences
        if self._pending == "g":
            self._pending = None
            if key in _G_SEQUENCES:
                return _G_SEQUENCES[key]
            # Fallthrough: process key as if no pending
            return self._process_normal_key(key)

        if self._pending == "d":
            self._pending = None
            if key == "d":
                return "delete"
            return self._process_normal_key(key)

        return self._process_normal_key(key)

    def _process_normal_key(self, key: str) -> str | None:
        # Multi-key sequence starters
        if key == "g":
            self._pending = "g"
            return None
        if key == "d":
            self._pending = "d"
            return None

        # Mode transitions
        if key in _INSERT_TRIGGERS:
            self.mode = VimMode.INSERT
            return _INSERT_TRIGGERS[key]
        if key == "colon":
            self.mode = VimMode.COMMAND
            self.command_buffer = ""
            return "enter_command"
        if key == "slash":
            return "search"

        return _NORMAL_ACTIONS.get(key)

    def _handle_insert(self, key: str) -> str | None:
        if key == "escape":
            self.mode = VimMode.NORMAL
            return "exit_insert"
        return None  # passthrough to widget

    def _handle_command(self, key: str) -> str | None:
        if key == "escape":
            self.mode = VimMode.NORMAL
            self.command_buffer = ""
            return "exit_command"
        if key == "enter":
            self.last_command = self.command_buffer
            self.command_buffer = ""
            self.mode = VimMode.NORMAL
            return "command_exec"
        # Accumulate command input
        if len(key) == 1:
            self.command_buffer += key
        return None
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_vim.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/__init__.py ideaflow/tui/vim.py tests/tui/__init__.py tests/tui/test_vim.py
git commit -m "feat(tui): add vim mode state machine"
```

---

### Task 3: Idea list widget

**Files:**
- Create: `ideaflow/tui/widgets/__init__.py`
- Create: `ideaflow/tui/widgets/idea_list.py`
- Create: `tests/tui/test_idea_list.py`

A scrollable list of ideas using Textual's `OptionList`. Displays each idea as `ID_PREFIX | title [tags] [status]`.

**Step 1: Write failing test**

Create `tests/tui/test_idea_list.py`:

```python
"""Tests for the IdeaList widget."""

import os
import tempfile
from pathlib import Path

import pytest
from textual.app import App, ComposeResult

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore
from ideaflow.tui.widgets.idea_list import IdeaList


class IdeaListApp(App):
    """Test harness app for IdeaList."""

    def __init__(self, store: IdeaStore) -> None:
        super().__init__()
        self.store = store

    def compose(self) -> ComposeResult:
        yield IdeaList(self.store)


@pytest.fixture
def store():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_connection(str(db_path))
        init_db(conn)
        yield IdeaStore(conn)


@pytest.mark.asyncio
async def test_idea_list_shows_ideas(store):
    store.add(title="First idea")
    store.add(title="Second idea", tags=["python"])

    app = IdeaListApp(store)
    async with app.run_test() as pilot:
        idea_list = app.query_one(IdeaList)
        assert idea_list.option_count == 2


@pytest.mark.asyncio
async def test_idea_list_empty(store):
    app = IdeaListApp(store)
    async with app.run_test() as pilot:
        idea_list = app.query_one(IdeaList)
        assert idea_list.option_count == 0


@pytest.mark.asyncio
async def test_idea_list_refresh(store):
    app = IdeaListApp(store)
    async with app.run_test() as pilot:
        idea_list = app.query_one(IdeaList)
        assert idea_list.option_count == 0

        store.add(title="New idea")
        idea_list.refresh_ideas()
        assert idea_list.option_count == 1
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_idea_list.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'ideaflow.tui.widgets'`

**Step 3: Write the widget**

Create `ideaflow/tui/widgets/__init__.py` (empty).

Create `ideaflow/tui/widgets/idea_list.py`:

```python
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
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_idea_list.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/widgets/__init__.py ideaflow/tui/widgets/idea_list.py tests/tui/test_idea_list.py
git commit -m "feat(tui): add idea list widget"
```

---

### Task 4: Detail view widget

**Files:**
- Create: `ideaflow/tui/widgets/detail.py`
- Create: `tests/tui/test_detail.py`

Read-only detail pane showing title, body, tags, status, links, and similar ideas.

**Step 1: Write failing test**

Create `tests/tui/test_detail.py`:

```python
"""Tests for the DetailView widget."""

import os
import tempfile
from pathlib import Path

import pytest
from textual.app import App, ComposeResult

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.models import Idea
from ideaflow.core.store import IdeaStore
from ideaflow.tui.widgets.detail import DetailView


class DetailApp(App):
    def compose(self) -> ComposeResult:
        yield DetailView()


@pytest.fixture
def store():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_connection(str(db_path))
        init_db(conn)
        yield IdeaStore(conn)


@pytest.mark.asyncio
async def test_detail_shows_idea(store):
    idea = store.add(title="Test idea", body="Some body text", tags=["python"])

    app = DetailApp()
    async with app.run_test() as pilot:
        detail = app.query_one(DetailView)
        detail.show_idea(idea, linked=[], similar=[])
        assert "Test idea" in detail.render_content()
        assert "Some body text" in detail.render_content()
        assert "python" in detail.render_content()


@pytest.mark.asyncio
async def test_detail_empty_state():
    app = DetailApp()
    async with app.run_test() as pilot:
        detail = app.query_one(DetailView)
        content = detail.render_content()
        assert "Select an idea" in content
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_detail.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write the widget**

Create `ideaflow/tui/widgets/detail.py`:

```python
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
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_detail.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/widgets/detail.py tests/tui/test_detail.py
git commit -m "feat(tui): add detail view widget"
```

---

### Task 5: Editor widget

**Files:**
- Create: `ideaflow/tui/widgets/editor.py`
- Create: `tests/tui/test_editor.py`

Inline editing: title Input, body TextArea, tags Input. Used for both new ideas and editing existing ones.

**Step 1: Write failing test**

Create `tests/tui/test_editor.py`:

```python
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
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_editor.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write the widget**

Create `ideaflow/tui/widgets/editor.py`:

```python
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
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_editor.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/widgets/editor.py tests/tui/test_editor.py
git commit -m "feat(tui): add inline idea editor widget"
```

---

### Task 6: Graph view widget

**Files:**
- Create: `ideaflow/tui/widgets/graph.py`
- Create: `tests/tui/test_graph.py`

Text-based view of linked and similar ideas for the selected idea.

**Step 1: Write failing test**

Create `tests/tui/test_graph.py`:

```python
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
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_graph.py -v`
Expected: FAIL

**Step 3: Write the widget**

Create `ideaflow/tui/widgets/graph.py`:

```python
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
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_graph.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/widgets/graph.py tests/tui/test_graph.py
git commit -m "feat(tui): add graph view widget"
```

---

### Task 7: Search widget

**Files:**
- Create: `ideaflow/tui/widgets/search.py`
- Create: `tests/tui/test_search_widget.py`

Search input with debounce that emits a message when the user submits a query.

**Step 1: Write failing test**

Create `tests/tui/test_search_widget.py`:

```python
"""Tests for the SearchInput widget."""

import pytest
from textual.app import App, ComposeResult

from ideaflow.tui.widgets.search import SearchInput


class SearchApp(App):
    def __init__(self) -> None:
        super().__init__()
        self.submitted_query: str | None = None

    def compose(self) -> ComposeResult:
        yield SearchInput()

    def on_search_input_submitted(self, event: SearchInput.Submitted) -> None:
        self.submitted_query = event.query


@pytest.mark.asyncio
async def test_search_submit():
    app = SearchApp()
    async with app.run_test() as pilot:
        search = app.query_one(SearchInput)
        search.input.value = "test query"
        await search.input.action_submit()
        assert app.submitted_query == "test query"


@pytest.mark.asyncio
async def test_search_clear():
    app = SearchApp()
    async with app.run_test() as pilot:
        search = app.query_one(SearchInput)
        search.input.value = "something"
        search.clear()
        assert search.input.value == ""
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_search_widget.py -v`
Expected: FAIL

**Step 3: Write the widget**

Create `ideaflow/tui/widgets/search.py`:

```python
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
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_search_widget.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/widgets/search.py tests/tui/test_search_widget.py
git commit -m "feat(tui): add search input widget"
```

---

### Task 8: CSS theme

**Files:**
- Create: `ideaflow/tui/theme.tcss`

Textual CSS for the three-panel layout and moderate visual style.

**Step 1: Create the CSS file**

Create `ideaflow/tui/theme.tcss`:

```css
Screen {
    layout: horizontal;
}

#left-panel {
    width: 35%;
    height: 100%;
    border-right: solid $accent;
}

#right-panel {
    width: 65%;
    height: 100%;
}

IdeaList {
    height: 1fr;
}

SearchInput {
    height: 3;
    dock: bottom;
}

DetailView {
    height: 1fr;
}

IdeaEditor {
    height: 1fr;
}

GraphView {
    height: 1fr;
}

#filter-label {
    height: 1;
    color: $text-muted;
    background: $surface;
    padding: 0 1;
}

#mode-indicator {
    dock: bottom;
    height: 1;
    color: $text;
    background: $accent;
    padding: 0 1;
}

Footer {
    dock: bottom;
}
```

**Step 2: Commit**

```bash
git add ideaflow/tui/theme.tcss
git commit -m "feat(tui): add CSS theme"
```

---

### Task 9: Main TUI app — compose and wire up

**Files:**
- Create: `ideaflow/tui/app.py`
- Create: `tests/tui/test_app.py`

The main Textual `App` that composes all widgets, wires up the vim state machine, handles key events, and coordinates actions between widgets and the store.

**Step 1: Write failing test**

Create `tests/tui/test_app.py`:

```python
"""Tests for the main TUI app."""

import os
import tempfile
from pathlib import Path

import pytest

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore
from ideaflow.tui.app import IdeaflowApp


@pytest.fixture
def store():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_connection(str(db_path))
        init_db(conn)
        yield IdeaStore(conn)


@pytest.mark.asyncio
async def test_app_starts_with_ideas(store):
    store.add(title="Test idea")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        from ideaflow.tui.widgets.idea_list import IdeaList
        idea_list = app.query_one(IdeaList)
        assert idea_list.option_count == 1


@pytest.mark.asyncio
async def test_app_starts_empty(store):
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        from ideaflow.tui.widgets.idea_list import IdeaList
        idea_list = app.query_one(IdeaList)
        assert idea_list.option_count == 0


@pytest.mark.asyncio
async def test_app_j_moves_down(store):
    store.add(title="First")
    store.add(title="Second")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        from ideaflow.tui.widgets.idea_list import IdeaList
        idea_list = app.query_one(IdeaList)
        await pilot.press("j")
        assert idea_list.highlighted == 1


@pytest.mark.asyncio
async def test_app_quit_with_colon_q(store):
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        await pilot.press("colon", "q", "enter")
        # App should exit — if we get here without error, it worked
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/tui/test_app.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write the app**

Create `ideaflow/tui/app.py`:

```python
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

# Right-panel views
VIEW_DETAIL = "detail"
VIEW_EDITOR = "editor"
VIEW_GRAPH = "graph"


class IdeaflowApp(App):
    """Ideaflow TUI — full-screen idea dashboard."""

    CSS_PATH = "theme.tcss"

    BINDINGS = [
        ("q", "quit", "Quit"),
    ]

    def __init__(self, store: IdeaStore | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        if store is not None:
            self.store = store
        else:
            db_path = os.environ.get("IDEAFLOW_DB")
            conn = get_connection(db_path)
            init_db(conn)
            self.store = IdeaStore(conn)
        self.vim = VimState()
        self._current_view = VIEW_DETAIL
        self._editing_idea_id: str | None = None
        self._search_results: list[str] = []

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
        # In insert mode, only intercept Escape
        if self.vim.mode == VimMode.INSERT and event.key != "escape":
            return

        # In command mode, capture keystrokes
        if self.vim.mode == VimMode.COMMAND:
            event.prevent_default()
            action = self.vim.handle_key(event.key if len(event.key) > 1 else event.character or event.key)
            self._update_mode_indicator()
            if action == "command_exec":
                self._execute_command(self.vim.last_command)
            return

        event.prevent_default()
        key_name = event.key if len(event.key) > 1 else event.character or event.key
        action = self.vim.handle_key(key_name)
        self._update_mode_indicator()

        if action is None:
            return

        self._dispatch_action(action)

    def _dispatch_action(self, action: str) -> None:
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
            idea_list.action_scroll_down()
        elif action == "half_page_up":
            idea_list.action_scroll_up()
        elif action == "focus_detail":
            self._show_detail_for_selected()
        elif action == "search":
            search = self.query_one("#search", SearchInput)
            search.focus_input()
        elif action == "enter_insert" or action == "edit":
            self._start_editing()
        elif action == "add":
            self._start_adding()
        elif action == "exit_insert":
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

    def _finish_editing(self) -> None:
        editor = self.query_one("#editor", IdeaEditor)
        values = editor.get_values()

        if not values["title"]:
            self._show_view(VIEW_DETAIL)
            self.query_one("#idea-list", IdeaList).focus()
            return

        if self._editing_idea_id:
            self.store.update(self._editing_idea_id, title=values["title"], body=values["body"])
            # Update tags: clear and re-add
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
        detail = self.query_one("#detail", DetailView)
        detail.clear_idea()

    def _cycle_todo(self) -> None:
        idea = self._selected_idea()
        if not idea:
            return
        cycle = [None, "pending", "in_progress", "done"]
        current_idx = cycle.index(idea.status) if idea.status in cycle else 0
        next_status = cycle[(current_idx + 1) % len(cycle)]
        self.store.set_status(idea.id, next_status)
        idea_list = self.query_one("#idea-list", IdeaList)
        idea_list.refresh_ideas()
        self._show_detail_for_selected()

    def _show_graph(self) -> None:
        idea = self._selected_idea()
        if not idea:
            return
        graph_data = self.store.get_graph(idea.id)
        graph_view = self.query_one("#graph-view", GraphView)
        graph_view.show_graph(idea, graph_data["linked"], graph_data["similar"])
        self._show_view(VIEW_GRAPH)

    def _execute_command(self, cmd: str) -> None:
        parts = cmd.strip().split()
        if not parts:
            return

        if parts[0] == "q":
            self.exit()
        elif parts[0] == "w":
            if self._current_view == VIEW_EDITOR:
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
        elif parts[0] == "help":
            pass  # future: show help screen

    def on_search_input_submitted(self, event: SearchInput.Submitted) -> None:
        query = event.query
        filter_label = self.query_one("#filter-label", Static)
        filter_label.update(f'[search: "{query}"]')
        # Use store.search if embedder available, otherwise filter by title
        results = self.store.search(query)
        if results:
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
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/tui/test_app.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add ideaflow/tui/app.py tests/tui/test_app.py
git commit -m "feat(tui): add main app with vim keybindings and widget wiring"
```

---

### Task 10: Wire `idea` (no args) to launch TUI

**Files:**
- Modify: `ideaflow/cli/app.py:12`

**Step 1: Write failing test**

Add to `tests/cli/test_cli.py`:

```python
def test_bare_idea_does_not_show_help(temp_db):
    """Bare 'idea' should not show help text (it launches the TUI)."""
    # We can't easily test the TUI launch from CLI runner,
    # but we can verify the callback exists and invoke_without_command is True
    assert app.info.invoke_without_command is True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/cli/test_cli.py::test_bare_idea_does_not_show_help -v`
Expected: FAIL — `invoke_without_command` is not True (currently `no_args_is_help=True`)

**Step 3: Modify the CLI entry point**

In `ideaflow/cli/app.py`, change line 12 from:

```python
app = typer.Typer(name="ideaflow", help="Idea management with semantic search", no_args_is_help=True)
```

To:

```python
app = typer.Typer(name="ideaflow", help="Idea management with semantic search", invoke_without_command=True)
```

Then add a callback after the `_reset_store` function (around line 43):

```python
@app.callback()
def main(ctx: typer.Context) -> None:
    """Idea management with semantic search."""
    if ctx.invoked_subcommand is None:
        from ideaflow.tui.app import IdeaflowApp
        tui_app = IdeaflowApp()
        tui_app.run()
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/cli/test_cli.py::test_bare_idea_does_not_show_help -v`
Expected: PASS

**Step 5: Reinstall and manually verify**

Run: `uv tool install -e .`
Then: `idea` — should launch the TUI.
And: `idea list` — should still work as CLI.

**Step 6: Commit**

```bash
git add ideaflow/cli/app.py tests/cli/test_cli.py
git commit -m "feat: launch TUI when idea is invoked with no arguments"
```

---

### Task 11: Run full test suite and fix issues

**Step 1: Run all tests**

Run: `pytest tests/ -v --tb=short`
Expected: all pass

**Step 2: Fix any failures**

Address test failures from integration issues between tasks.

**Step 3: Manual smoke test**

Run `idea` and verify:
- List panel shows ideas
- `j`/`k` navigates
- `Enter` shows detail
- `e` opens editor, `Escape` saves
- `a` creates new idea
- `t` cycles todo status
- `dd` deletes
- `/` opens search
- `gl` shows graph
- `:q` quits

**Step 4: Commit any fixes**

```bash
git add -A
git commit -m "fix(tui): integration fixes from full test run"
```

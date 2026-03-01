"""Integration tests for TUI app — reproducing smoke test bugs."""

import tempfile
from pathlib import Path

import pytest

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore
from ideaflow.tui.app import IdeaflowApp
from ideaflow.tui.vim import VimMode


@pytest.fixture
def store():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_connection(str(db_path))
        init_db(conn)
        yield IdeaStore(conn)


# --- Bug 1: Can't enter edit mode ---

@pytest.mark.asyncio
async def test_e_opens_editor(store):
    """Pressing 'e' should switch to editor view and enter INSERT mode."""
    store.add(title="Test idea", body="Body text")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        # Verify we start in normal mode with detail view
        assert app.vim.mode == VimMode.NORMAL
        assert app._current_view == "detail"

        # Press 'e' to edit
        await pilot.press("e")

        assert app.vim.mode == VimMode.INSERT, f"Expected INSERT, got {app.vim.mode}"
        assert app._current_view == "editor", f"Expected editor view, got {app._current_view}"


@pytest.mark.asyncio
async def test_i_opens_editor(store):
    """Pressing 'i' should switch to editor view and enter INSERT mode."""
    store.add(title="Test idea")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        await pilot.press("i")

        assert app.vim.mode == VimMode.INSERT, f"Expected INSERT, got {app.vim.mode}"
        assert app._current_view == "editor", f"Expected editor view, got {app._current_view}"


@pytest.mark.asyncio
async def test_a_opens_editor_for_new_idea(store):
    """Pressing 'a' should open a blank editor for adding a new idea."""
    store.add(title="Existing idea")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        await pilot.press("a")

        assert app.vim.mode == VimMode.INSERT, f"Expected INSERT, got {app.vim.mode}"
        assert app._current_view == "editor", f"Expected editor view, got {app._current_view}"
        assert app._editing_idea_id is None, "Should be None for new idea"


@pytest.mark.asyncio
async def test_escape_from_editor_returns_to_normal(store):
    """Pressing Escape in editor should save and return to normal mode."""
    store.add(title="Test idea", body="Body")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        await pilot.press("e")
        assert app.vim.mode == VimMode.INSERT

        await pilot.press("escape")
        assert app.vim.mode == VimMode.NORMAL, f"Expected NORMAL, got {app.vim.mode}"
        assert app._current_view == "detail", f"Expected detail view, got {app._current_view}"


# --- Bug 2: Search doesn't work ---

@pytest.mark.asyncio
async def test_search_without_embedder(store):
    """Search with no embedder should still do something useful."""
    store.add(title="Python machine learning")
    store.add(title="Cooking pasta")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        # Press / to focus search
        await pilot.press("slash")

        # The search input should now be focused
        from ideaflow.tui.widgets.search import SearchInput
        search = app.query_one("#search", SearchInput)
        # Type and submit
        await pilot.press("P", "y", "t", "h", "o", "n")
        await pilot.press("enter")

        # Check: did the list update? With no embedder, store.search returns []
        # This is the bug — we need a fallback
        from ideaflow.tui.widgets.idea_list import IdeaList
        idea_list = app.query_one("#idea-list", IdeaList)
        # If search returns nothing, the list should NOT be cleared (current bug)
        assert idea_list.option_count > 0, "List should not be empty after failed search"


# --- Bug 3: Delete doesn't work ---

@pytest.mark.asyncio
async def test_dd_deletes_idea(store):
    """Pressing 'dd' should delete the selected idea."""
    store.add(title="To delete")
    store.add(title="To keep")
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        from ideaflow.tui.widgets.idea_list import IdeaList
        idea_list = app.query_one("#idea-list", IdeaList)
        assert idea_list.option_count == 2

        # Press dd
        await pilot.press("d")
        await pilot.press("d")

        assert idea_list.option_count == 1, f"Expected 1 idea, got {idea_list.option_count}"

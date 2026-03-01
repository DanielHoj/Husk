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
        await pilot.pause()
        assert idea_list.highlighted == 1


@pytest.mark.asyncio
async def test_app_quit_with_colon_q(store):
    app = IdeaflowApp(store=store)
    async with app.run_test() as pilot:
        await pilot.press("colon", "q", "enter")

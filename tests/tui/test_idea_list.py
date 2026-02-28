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

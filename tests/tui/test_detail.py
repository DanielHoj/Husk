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

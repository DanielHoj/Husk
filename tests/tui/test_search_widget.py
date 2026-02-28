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
        await pilot.pause()
        assert app.submitted_query == "test query"


@pytest.mark.asyncio
async def test_search_clear():
    app = SearchApp()
    async with app.run_test() as pilot:
        search = app.query_one(SearchInput)
        search.input.value = "something"
        search.clear()
        assert search.input.value == ""

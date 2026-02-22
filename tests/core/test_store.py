# tests/core/test_store.py
import pytest

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore


@pytest.fixture
def store(tmp_path):
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    return IdeaStore(conn)


def test_add_and_get(store):
    idea = store.add("Test idea", body="Some details", tags=["ai"])
    assert idea.title == "Test idea"
    assert idea.body == "Some details"
    assert idea.tags == ["ai"]

    fetched = store.get(idea.id)
    assert fetched.id == idea.id
    assert fetched.title == "Test idea"
    assert fetched.tags == ["ai"]


def test_get_not_found(store):
    result = store.get("nonexistent")
    assert result is None


def test_get_by_prefix(store):
    idea = store.add("Prefix test")
    prefix = idea.id[:6]
    fetched = store.get_by_prefix(prefix)
    assert fetched.id == idea.id


def test_get_by_prefix_ambiguous(store):
    store.add("One")
    store.add("Two")
    # Using a 1-char prefix is likely to match multiple
    result = store.get_by_prefix("")
    assert result is None  # ambiguous returns None


def test_list_all(store):
    store.add("First")
    store.add("Second")
    ideas = store.list_ideas()
    assert len(ideas) == 2


def test_list_by_tag(store):
    store.add("Tagged", tags=["ai"])
    store.add("Not tagged", tags=["other"])
    ideas = store.list_ideas(tag="ai")
    assert len(ideas) == 1
    assert ideas[0].title == "Tagged"


def test_list_todos(store):
    store.add("Not a todo")
    idea = store.add("A todo")
    store.set_status(idea.id, "pending")
    ideas = store.list_ideas(todo_only=True)
    assert len(ideas) == 1
    assert ideas[0].title == "A todo"


def test_update(store):
    idea = store.add("Original")
    store.update(idea.id, title="Updated", body="New body")
    fetched = store.get(idea.id)
    assert fetched.title == "Updated"
    assert fetched.body == "New body"


def test_update_tags(store):
    idea = store.add("Tagged", tags=["a"])
    store.add_tag(idea.id, "b")
    fetched = store.get(idea.id)
    assert set(fetched.tags) == {"a", "b"}

    store.remove_tag(idea.id, "a")
    fetched = store.get(idea.id)
    assert fetched.tags == ["b"]


def test_set_status(store):
    idea = store.add("Todo item")
    store.set_status(idea.id, "pending")
    fetched = store.get(idea.id)
    assert fetched.status == "pending"

    store.set_status(idea.id, "done")
    fetched = store.get(idea.id)
    assert fetched.status == "done"

    store.set_status(idea.id, None)
    fetched = store.get(idea.id)
    assert fetched.status is None


def test_delete(store):
    idea = store.add("To delete")
    store.delete(idea.id)
    assert store.get(idea.id) is None

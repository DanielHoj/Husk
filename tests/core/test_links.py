"""Tests for link management in IdeaStore."""

import pytest

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore


@pytest.fixture
def store(tmp_path):
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    return IdeaStore(conn)


def test_link_and_get_links(store):
    """Test bidirectional linking between ideas."""
    idea1 = store.add("First", body="Body 1")
    idea2 = store.add("Second", body="Body 2")

    store.link(idea1.id, idea2.id)

    links1 = store.get_links(idea1.id)
    links2 = store.get_links(idea2.id)

    assert len(links1) == 1
    assert links1[0].id == idea2.id
    assert len(links2) == 1
    assert links2[0].id == idea1.id


def test_unlink(store):
    """Test removing links between ideas."""
    idea1 = store.add("First", body="Body 1")
    idea2 = store.add("Second", body="Body 2")

    store.link(idea1.id, idea2.id)
    store.unlink(idea1.id, idea2.id)

    assert len(store.get_links(idea1.id)) == 0
    assert len(store.get_links(idea2.id)) == 0


def test_link_idempotent(store):
    """Test that linking twice doesn't create duplicates."""
    idea1 = store.add("First", body="Body 1")
    idea2 = store.add("Second", body="Body 2")

    store.link(idea1.id, idea2.id)
    store.link(idea1.id, idea2.id)

    assert len(store.get_links(idea1.id)) == 1
    assert len(store.get_links(idea2.id)) == 1


def test_sync_wiki_links(store):
    """Test parsing [[wiki links]] from body and creating links."""
    target = store.add("Target Idea", body="Target content")
    source = store.add("Source", body="This links to [[Target Idea]] here")

    store.sync_wiki_links(source)

    links = store.get_links(source.id)
    assert len(links) == 1
    assert links[0].id == target.id


def test_graph_returns_linked(store):
    """Test that get_graph returns linked ideas."""
    idea1 = store.add("First", body="Body 1")
    idea2 = store.add("Second", body="Body 2")

    store.link(idea1.id, idea2.id)

    graph = store.get_graph(idea1.id)

    assert "linked" in graph
    assert "similar" in graph
    assert len(graph["linked"]) == 1
    assert graph["linked"][0].id == idea2.id

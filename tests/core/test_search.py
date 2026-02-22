"""Tests for semantic search and similarity in IdeaStore."""

from ideaflow.core.store import IdeaStore
from ideaflow.core.db import get_connection, init_db
from ideaflow.core.embedder import Embedder


def test_add_with_embedding(tmp_path):
    """Verify embedding stored in vec_ideas table."""
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    embedder = Embedder()
    store = IdeaStore(conn, embedder=embedder)

    idea = store.add("Machine learning basics", "Introduction to neural networks")

    # Check that vec_ideas has an entry
    cursor = conn.execute("SELECT COUNT(*) FROM vec_ideas WHERE id = ?", (idea.id,))
    count = cursor.fetchone()[0]
    assert count == 1, "Expected embedding to be stored in vec_ideas"


def test_search_finds_similar(tmp_path):
    """Semantic search ranks relevant results higher."""
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    embedder = Embedder()
    store = IdeaStore(conn, embedder=embedder)

    # Add ideas with varying relevance to "machine learning"
    ml_idea = store.add("Deep learning tutorial", "Guide to neural networks and backprop")
    cooking_idea = store.add("Pasta recipe", "How to make carbonara")
    ai_idea = store.add("AI overview", "Machine learning and deep learning intro")

    # Search for machine learning related content
    results = store.search("machine learning neural networks", limit=3)

    # Results should be ordered by relevance
    assert len(results) == 3
    # ML and AI ideas should rank higher than cooking
    result_ids = [r.id for r in results]
    assert cooking_idea.id == result_ids[-1], "Cooking should be least relevant"
    assert ml_idea.id in result_ids[:2], "ML idea should be in top 2"
    assert ai_idea.id in result_ids[:2], "AI idea should be in top 2"


def test_search_empty_db(tmp_path):
    """Search on empty DB returns []."""
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    embedder = Embedder()
    store = IdeaStore(conn, embedder=embedder)

    results = store.search("anything", limit=10)
    assert results == [], "Expected empty results from empty database"


def test_similarity_cache_populated(tmp_path):
    """Similar ideas appear in similarity cache."""
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    embedder = Embedder()
    store = IdeaStore(conn, embedder=embedder)

    # Add very related ideas with similar content
    idea1 = store.add("Python programming tutorial", "Complete guide to Python programming language")
    idea2 = store.add("Python coding guide", "Learn Python programming step by step")
    idea3 = store.add("Python development basics", "Introduction to Python programming")

    # Check similarity cache for idea3 (the last one added, which should have similarities)
    # Note: idea1's cache is empty because when it was added, there were no other ideas yet
    cursor = conn.execute("""
        SELECT similar_id, score FROM similar
        WHERE idea_id = ?
        ORDER BY score DESC
    """, (idea3.id,))
    similar = cursor.fetchall()

    # Should find similar ideas (idea1 and idea2 which are also Python-related)
    assert len(similar) > 0, "Expected similarity cache to be populated"
    similar_ids = [row[0] for row in similar]
    # At least one of the other Python ideas should be similar
    assert idea1.id in similar_ids or idea2.id in similar_ids, "Expected similar Python ideas to be found"

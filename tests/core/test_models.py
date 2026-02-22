import json
from datetime import datetime, timezone

from ideaflow.core.models import Idea


def test_idea_creation():
    idea = Idea(title="Test idea", body="Some body text")
    assert idea.title == "Test idea"
    assert idea.body == "Some body text"
    assert idea.id is not None
    assert len(idea.id) == 26  # ULID length
    assert idea.status is None
    assert idea.tags == []
    assert idea.created_at is not None
    assert idea.updated_at is not None


def test_idea_tags_serialization():
    idea = Idea(title="Tagged", tags=["ai", "project"])
    serialized = idea.tags_json
    assert json.loads(serialized) == ["ai", "project"]


def test_idea_from_row():
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "id": "01JEXAMPLE000000000000000",
        "title": "From DB",
        "body": "body text",
        "status": "pending",
        "tags": '["ai"]',
        "created_at": now,
        "updated_at": now,
    }
    idea = Idea.from_row(row)
    assert idea.id == "01JEXAMPLE000000000000000"
    assert idea.title == "From DB"
    assert idea.status == "pending"
    assert idea.tags == ["ai"]


def test_idea_to_dict():
    idea = Idea(title="Dict test", body="body", tags=["x"])
    d = idea.to_dict()
    assert d["title"] == "Dict test"
    assert d["tags"] == ["x"]
    assert "id" in d
    assert "created_at" in d


def test_idea_extract_wiki_links():
    idea = Idea(title="Linked", body="See [[some idea]] and [[another one]]")
    links = idea.extract_wiki_links()
    assert links == ["some idea", "another one"]


def test_idea_extract_wiki_links_empty():
    idea = Idea(title="No links", body="Just plain text")
    links = idea.extract_wiki_links()
    assert links == []

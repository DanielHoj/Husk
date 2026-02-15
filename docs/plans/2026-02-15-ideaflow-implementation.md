# Ideaflow Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a CLI-first ideation tool with knowledge graph, semantic search, and MCP server.

**Architecture:** Monolith Python package — `ideaflow/core/` for data layer, `ideaflow/cli/` for typer commands, `ideaflow/mcp/` for MCP server. SQLite + sqlite-vec for storage. Local embeddings via sentence-transformers.

**Tech Stack:** Python 3.11+, typer, sqlite-vec, sentence-transformers, mcp (Anthropic Python SDK), python-ulid

---

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `ideaflow/__init__.py`
- Create: `ideaflow/__main__.py`
- Create: `ideaflow/core/__init__.py`
- Create: `ideaflow/cli/__init__.py`
- Create: `ideaflow/mcp/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/core/__init__.py`
- Create: `tests/cli/__init__.py`
- Create: `tests/mcp/__init__.py`

**Step 1: Create pyproject.toml**

```toml
[project]
name = "ideaflow"
version = "0.1.0"
description = "CLI-first ideation tool with knowledge graph and semantic search"
requires-python = ">=3.11"
dependencies = [
    "typer>=0.15.0",
    "sqlite-vec>=0.1.6",
    "sentence-transformers>=3.0.0",
    "mcp>=1.9.0",
    "python-ulid>=3.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
]

[project.scripts]
idea = "ideaflow.cli.app:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

**Step 2: Create package structure**

Create all `__init__.py` files (empty). Create `ideaflow/__main__.py`:

```python
from ideaflow.cli.app import app

app()
```

**Step 3: Install in dev mode**

Run: `cd /home/danielh/Projects/claude && uv venv && uv pip install -e ".[dev]"`
Expected: Package installs successfully. `idea --help` prints help text (will error until CLI exists, that's fine).

**Step 4: Commit**

```bash
git add pyproject.toml ideaflow/ tests/
git commit -m "feat: scaffold ideaflow project structure"
```

---

### Task 2: Data Model

**Files:**
- Create: `ideaflow/core/models.py`
- Create: `tests/core/test_models.py`

**Step 1: Write the failing test**

```python
# tests/core/test_models.py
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
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError` or `ImportError`

**Step 3: Write minimal implementation**

```python
# ideaflow/core/models.py
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ulid import ULID

WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(ULID())


@dataclass
class Idea:
    title: str
    body: str = ""
    id: str = field(default_factory=_new_id)
    status: str | None = None
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    @property
    def tags_json(self) -> str:
        return json.dumps(self.tags)

    @classmethod
    def from_row(cls, row: dict) -> Idea:
        tags = json.loads(row.get("tags") or "[]")
        return cls(
            id=row["id"],
            title=row["title"],
            body=row.get("body", ""),
            status=row.get("status"),
            tags=tags,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "status": self.status,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def extract_wiki_links(self) -> list[str]:
        return WIKI_LINK_RE.findall(self.body)
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_models.py -v`
Expected: All 6 tests PASS

**Step 5: Commit**

```bash
git add ideaflow/core/models.py tests/core/test_models.py
git commit -m "feat: add Idea data model with serialization and wiki-link extraction"
```

---

### Task 3: Database Setup

**Files:**
- Create: `ideaflow/core/db.py`
- Create: `tests/core/test_db.py`

**Step 1: Write the failing test**

```python
# tests/core/test_db.py
import sqlite3

from ideaflow.core.db import get_connection, init_db


def test_init_db_creates_tables(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(str(db_path))
    init_db(conn)

    # Check ideas table exists
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = [t[0] for t in tables]
    assert "ideas" in table_names
    assert "links" in table_names

    # Check ideas columns
    cols = conn.execute("PRAGMA table_info(ideas)").fetchall()
    col_names = [c[1] for c in cols]
    assert "id" in col_names
    assert "title" in col_names
    assert "body" in col_names
    assert "status" in col_names
    assert "tags" in col_names
    assert "created_at" in col_names
    assert "updated_at" in col_names

    conn.close()


def test_init_db_creates_vec_table(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(str(db_path))
    init_db(conn)

    # vec0 virtual tables show up in sqlite_master
    vtables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='vec_ideas'"
    ).fetchall()
    assert len(vtables) == 1

    conn.close()


def test_init_db_idempotent(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(str(db_path))
    init_db(conn)
    init_db(conn)  # Should not raise
    conn.close()
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_db.py -v`
Expected: FAIL with `ImportError`

**Step 3: Write minimal implementation**

```python
# ideaflow/core/db.py
from __future__ import annotations

import sqlite3
from pathlib import Path

import sqlite_vec

DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "ideaflow" / "ideas.db"


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or str(DEFAULT_DB_PATH)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS ideas (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL DEFAULT '',
            status TEXT,
            tags TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS links (
            source_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            target_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            PRIMARY KEY (source_id, target_id)
        );

        CREATE TABLE IF NOT EXISTS similar (
            idea_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            similar_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            score REAL NOT NULL,
            PRIMARY KEY (idea_id, similar_id)
        );
    """)
    # vec0 virtual table — CREATE VIRTUAL TABLE doesn't support IF NOT EXISTS,
    # so we check first
    existing = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='vec_ideas'"
    ).fetchone()
    if not existing:
        conn.execute(
            "CREATE VIRTUAL TABLE vec_ideas USING vec0(id TEXT PRIMARY KEY, embedding float[384])"
        )
    conn.commit()
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_db.py -v`
Expected: All 3 tests PASS

**Step 5: Commit**

```bash
git add ideaflow/core/db.py tests/core/test_db.py
git commit -m "feat: add database setup with SQLite, sqlite-vec, and schema"
```

---

### Task 4: Store — CRUD Operations

**Files:**
- Create: `ideaflow/core/store.py`
- Create: `tests/core/test_store.py`

**Step 1: Write the failing test**

```python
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
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_store.py -v`
Expected: FAIL with `ImportError`

**Step 3: Write minimal implementation**

```python
# ideaflow/core/store.py
from __future__ import annotations

import json
from datetime import datetime, timezone

from ideaflow.core.models import Idea

import sqlite3


class IdeaStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def add(self, title: str, body: str = "", tags: list[str] | None = None) -> Idea:
        idea = Idea(title=title, body=body, tags=tags or [])
        self.conn.execute(
            """INSERT INTO ideas (id, title, body, status, tags, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (idea.id, idea.title, idea.body, idea.status, idea.tags_json,
             idea.created_at, idea.updated_at),
        )
        self.conn.commit()
        return idea

    def get(self, idea_id: str) -> Idea | None:
        row = self.conn.execute(
            "SELECT * FROM ideas WHERE id = ?", (idea_id,)
        ).fetchone()
        if row is None:
            return None
        return Idea.from_row(dict(row))

    def get_by_prefix(self, prefix: str) -> Idea | None:
        if not prefix:
            return None
        rows = self.conn.execute(
            "SELECT * FROM ideas WHERE id LIKE ? LIMIT 2", (prefix + "%",)
        ).fetchall()
        if len(rows) != 1:
            return None
        return Idea.from_row(dict(rows[0]))

    def list_ideas(
        self,
        tag: str | None = None,
        todo_only: bool = False,
        limit: int = 50,
    ) -> list[Idea]:
        query = "SELECT * FROM ideas WHERE 1=1"
        params: list = []
        if tag:
            query += " AND json_each.value = ?"
            query = query.replace(
                "FROM ideas",
                "FROM ideas, json_each(ideas.tags)",
            )
            params.append(tag)
        if todo_only:
            query += " AND status IS NOT NULL"
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(query, params).fetchall()
        return [Idea.from_row(dict(r)) for r in rows]

    def update(self, idea_id: str, title: str | None = None, body: str | None = None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        if title is not None:
            self.conn.execute(
                "UPDATE ideas SET title = ?, updated_at = ? WHERE id = ?",
                (title, now, idea_id),
            )
        if body is not None:
            self.conn.execute(
                "UPDATE ideas SET body = ?, updated_at = ? WHERE id = ?",
                (body, now, idea_id),
            )
        self.conn.commit()

    def add_tag(self, idea_id: str, tag: str) -> None:
        idea = self.get(idea_id)
        if idea and tag not in idea.tags:
            idea.tags.append(tag)
            now = datetime.now(timezone.utc).isoformat()
            self.conn.execute(
                "UPDATE ideas SET tags = ?, updated_at = ? WHERE id = ?",
                (json.dumps(idea.tags), now, idea_id),
            )
            self.conn.commit()

    def remove_tag(self, idea_id: str, tag: str) -> None:
        idea = self.get(idea_id)
        if idea and tag in idea.tags:
            idea.tags.remove(tag)
            now = datetime.now(timezone.utc).isoformat()
            self.conn.execute(
                "UPDATE ideas SET tags = ?, updated_at = ? WHERE id = ?",
                (json.dumps(idea.tags), now, idea_id),
            )
            self.conn.commit()

    def set_status(self, idea_id: str, status: str | None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "UPDATE ideas SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, idea_id),
        )
        self.conn.commit()

    def delete(self, idea_id: str) -> None:
        self.conn.execute("DELETE FROM ideas WHERE id = ?", (idea_id,))
        self.conn.commit()
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_store.py -v`
Expected: All 12 tests PASS

**Step 5: Commit**

```bash
git add ideaflow/core/store.py tests/core/test_store.py
git commit -m "feat: add IdeaStore with CRUD, tags, and status management"
```

---

### Task 5: Store — Link Management

**Files:**
- Modify: `ideaflow/core/store.py`
- Create: `tests/core/test_links.py`

**Step 1: Write the failing test**

```python
# tests/core/test_links.py
import pytest

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore


@pytest.fixture
def store(tmp_path):
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    return IdeaStore(conn)


def test_link_and_get_links(store):
    a = store.add("Idea A")
    b = store.add("Idea B")
    store.link(a.id, b.id)

    links = store.get_links(a.id)
    assert len(links) == 1
    assert links[0].id == b.id

    # Bidirectional: b should also see a
    links_b = store.get_links(b.id)
    assert len(links_b) == 1
    assert links_b[0].id == a.id


def test_unlink(store):
    a = store.add("Idea A")
    b = store.add("Idea B")
    store.link(a.id, b.id)
    store.unlink(a.id, b.id)

    assert store.get_links(a.id) == []
    assert store.get_links(b.id) == []


def test_link_idempotent(store):
    a = store.add("Idea A")
    b = store.add("Idea B")
    store.link(a.id, b.id)
    store.link(a.id, b.id)  # Should not raise
    assert len(store.get_links(a.id)) == 1


def test_sync_wiki_links(store):
    a = store.add("Idea A")
    b = store.add("Idea B", body=f"See [[{a.title}]]")
    store.sync_wiki_links(b)

    links = store.get_links(b.id)
    assert len(links) == 1
    assert links[0].id == a.id


def test_graph_returns_linked(store):
    a = store.add("Center")
    b = store.add("Linked")
    store.link(a.id, b.id)

    graph = store.get_graph(a.id)
    assert any(i.id == b.id for i in graph["linked"])
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_links.py -v`
Expected: FAIL with `AttributeError: 'IdeaStore' object has no attribute 'link'`

**Step 3: Add link methods to IdeaStore**

Append to `ideaflow/core/store.py`:

```python
    # --- Link management ---

    def link(self, source_id: str, target_id: str) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO links (source_id, target_id) VALUES (?, ?)",
            (source_id, target_id),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO links (source_id, target_id) VALUES (?, ?)",
            (target_id, source_id),
        )
        self.conn.commit()

    def unlink(self, source_id: str, target_id: str) -> None:
        self.conn.execute(
            "DELETE FROM links WHERE (source_id=? AND target_id=?) OR (source_id=? AND target_id=?)",
            (source_id, target_id, target_id, source_id),
        )
        self.conn.commit()

    def get_links(self, idea_id: str) -> list[Idea]:
        rows = self.conn.execute(
            """SELECT i.* FROM ideas i
               JOIN links l ON i.id = l.target_id
               WHERE l.source_id = ?""",
            (idea_id,),
        ).fetchall()
        return [Idea.from_row(dict(r)) for r in rows]

    def sync_wiki_links(self, idea: Idea) -> None:
        """Parse [[wiki links]] from body and create links to matching ideas by title."""
        link_titles = idea.extract_wiki_links()
        for title in link_titles:
            target = self.conn.execute(
                "SELECT id FROM ideas WHERE title = ? AND id != ?",
                (title, idea.id),
            ).fetchone()
            if target:
                self.link(idea.id, target["id"])

    def get_graph(self, idea_id: str) -> dict:
        """Get the 1-hop neighborhood: linked ideas + similar ideas."""
        linked = self.get_links(idea_id)
        similar = self.get_similar(idea_id)
        return {"linked": linked, "similar": similar}

    def get_similar(self, idea_id: str) -> list[dict]:
        """Get similar ideas from the similarity cache."""
        rows = self.conn.execute(
            """SELECT i.*, s.score FROM ideas i
               JOIN similar s ON i.id = s.similar_id
               WHERE s.idea_id = ?
               ORDER BY s.score DESC""",
            (idea_id,),
        ).fetchall()
        return [{"idea": Idea.from_row(dict(r)), "score": r["score"]} for r in rows]
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_links.py -v`
Expected: All 5 tests PASS

**Step 5: Commit**

```bash
git add ideaflow/core/store.py tests/core/test_links.py
git commit -m "feat: add link management with wiki-link sync and graph queries"
```

---

### Task 6: Embedder

**Files:**
- Create: `ideaflow/core/embedder.py`
- Create: `tests/core/test_embedder.py`

**Step 1: Write the failing test**

```python
# tests/core/test_embedder.py
from ideaflow.core.embedder import Embedder


def test_embed_returns_384_floats():
    embedder = Embedder()
    vec = embedder.embed("Hello world")
    assert len(vec) == 384
    assert all(isinstance(x, float) for x in vec)


def test_embed_different_texts_differ():
    embedder = Embedder()
    v1 = embedder.embed("cats are great")
    v2 = embedder.embed("quantum physics equations")
    # Cosine similarity should be low for unrelated texts
    dot = sum(a * b for a, b in zip(v1, v2))
    assert dot < 0.9  # Not identical


def test_embed_similar_texts_close():
    embedder = Embedder()
    v1 = embedder.embed("machine learning algorithms")
    v2 = embedder.embed("deep learning neural networks")
    dot = sum(a * b for a, b in zip(v1, v2))
    assert dot > 0.5  # Reasonably similar
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_embedder.py -v`
Expected: FAIL with `ImportError`

**Step 3: Write minimal implementation**

```python
# ideaflow/core/embedder.py
from __future__ import annotations


class Embedder:
    """Lazy-loading wrapper around sentence-transformers."""

    MODEL_NAME = "all-MiniLM-L6-v2"
    DIMENSIONS = 384

    def __init__(self) -> None:
        self._model = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.MODEL_NAME)

    def embed(self, text: str) -> list[float]:
        self._load()
        vec = self._model.encode(text, normalize_embeddings=True)
        return vec.tolist()
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_embedder.py -v`
Expected: All 3 tests PASS (first run downloads ~80MB model)

**Step 5: Commit**

```bash
git add ideaflow/core/embedder.py tests/core/test_embedder.py
git commit -m "feat: add lazy-loading embedder with sentence-transformers"
```

---

### Task 7: Store — Embedding + Similarity + Search

**Files:**
- Modify: `ideaflow/core/store.py`
- Create: `tests/core/test_search.py`

**Step 1: Write the failing test**

```python
# tests/core/test_search.py
import pytest

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.embedder import Embedder
from ideaflow.core.store import IdeaStore


@pytest.fixture
def store(tmp_path):
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    embedder = Embedder()
    return IdeaStore(conn, embedder=embedder)


def test_add_with_embedding(store):
    idea = store.add("Machine learning project", body="Build a classifier")
    # Verify embedding was stored in vec_ideas
    row = store.conn.execute(
        "SELECT COUNT(*) as c FROM vec_ideas WHERE id = ?", (idea.id,)
    ).fetchone()
    assert row["c"] == 1


def test_search_finds_similar(store):
    store.add("Python web framework", body="Build REST APIs with Flask")
    store.add("Cat pictures", body="Cute fluffy cats sleeping")
    store.add("Django tutorial", body="Build web apps with Python Django")

    results = store.search("web development with Python")
    assert len(results) >= 2
    # Web-related ideas should rank higher than cats
    titles = [r["idea"].title for r in results]
    cat_idx = next((i for i, t in enumerate(titles) if "Cat" in t), len(titles))
    web_idx = next((i for i, t in enumerate(titles) if "Python" in t), len(titles))
    assert web_idx < cat_idx


def test_search_empty_db(store):
    results = store.search("anything")
    assert results == []


def test_similarity_cache_populated(store):
    a = store.add("Neural networks for NLP")
    b = store.add("Deep learning text classification")
    c = store.add("Gardening tips for tomatoes")

    # a and b should be similar to each other, not to c
    similar_a = store.get_similar(a.id)
    similar_titles = [s["idea"].title for s in similar_a]
    assert "Deep learning text classification" in similar_titles
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_search.py -v`
Expected: FAIL — `IdeaStore.__init__()` doesn't accept `embedder` kwarg yet

**Step 3: Modify store to support embeddings**

Update `IdeaStore.__init__` and `add` in `ideaflow/core/store.py`, and add `search` and `_update_embedding` methods:

```python
import struct
from ideaflow.core.embedder import Embedder

# In __init__:
def __init__(self, conn: sqlite3.Connection, embedder: Embedder | None = None) -> None:
    self.conn = conn
    self.embedder = embedder

# Replace the existing add method:
def add(self, title: str, body: str = "", tags: list[str] | None = None) -> Idea:
    idea = Idea(title=title, body=body, tags=tags or [])
    self.conn.execute(
        """INSERT INTO ideas (id, title, body, status, tags, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (idea.id, idea.title, idea.body, idea.status, idea.tags_json,
         idea.created_at, idea.updated_at),
    )
    self.conn.commit()
    if self.embedder:
        self._update_embedding(idea)
        self._update_similarity(idea.id)
    return idea

# Add new methods:
@staticmethod
def _serialize_f32(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)

def _update_embedding(self, idea: Idea) -> None:
    text = f"{idea.title} {idea.body}"
    vec = self.embedder.embed(text)
    # Delete existing then insert (vec0 doesn't support upsert)
    self.conn.execute("DELETE FROM vec_ideas WHERE id = ?", (idea.id,))
    self.conn.execute(
        "INSERT INTO vec_ideas (id, embedding) VALUES (?, ?)",
        (idea.id, self._serialize_f32(vec)),
    )
    self.conn.commit()

def _update_similarity(self, idea_id: str, threshold: float = 0.7, top_k: int = 5) -> None:
    """Recompute similarity pairs for a given idea."""
    # Get the embedding for this idea
    row = self.conn.execute(
        "SELECT embedding FROM vec_ideas WHERE id = ?", (idea_id,)
    ).fetchone()
    if not row:
        return
    embedding = row[0]

    # Find similar ideas
    rows = self.conn.execute(
        """SELECT id, distance FROM vec_ideas
           WHERE embedding MATCH ? AND id != ?
           ORDER BY distance LIMIT ?""",
        (embedding, idea_id, top_k),
    ).fetchall()

    # Clear old similarity entries for this idea
    self.conn.execute("DELETE FROM similar WHERE idea_id = ?", (idea_id,))

    for r in rows:
        # sqlite-vec returns L2 distance; convert to a similarity score
        # For normalized vectors: similarity ≈ 1 - (distance² / 2)
        distance = r["distance"]
        score = 1.0 - (distance ** 2 / 2.0)
        if score >= threshold:
            self.conn.execute(
                "INSERT OR REPLACE INTO similar (idea_id, similar_id, score) VALUES (?, ?, ?)",
                (idea_id, r["id"], score),
            )
    self.conn.commit()

def search(self, query: str, limit: int = 10) -> list[dict]:
    if not self.embedder:
        return []
    vec = self.embedder.embed(query)
    rows = self.conn.execute(
        """SELECT id, distance FROM vec_ideas
           WHERE embedding MATCH ?
           ORDER BY distance LIMIT ?""",
        (self._serialize_f32(vec), limit),
    ).fetchall()
    results = []
    for r in rows:
        idea = self.get(r["id"])
        if idea:
            distance = r["distance"]
            score = 1.0 - (distance ** 2 / 2.0)
            results.append({"idea": idea, "score": score})
    return results
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/test_search.py -v`
Expected: All 4 tests PASS

**Step 5: Also run previous store tests to verify no regressions**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/core/ -v`
Expected: All tests PASS (store tests use embedder=None, so no change)

**Step 6: Commit**

```bash
git add ideaflow/core/store.py tests/core/test_search.py
git commit -m "feat: add vector embedding, similarity cache, and semantic search"
```

---

### Task 8: CLI — Core Commands (add, list, show, search)

**Files:**
- Create: `ideaflow/cli/app.py`
- Create: `tests/cli/test_cli.py`

**Step 1: Write the failing test**

```python
# tests/cli/test_cli.py
import json

import pytest
from typer.testing import CliRunner

from ideaflow.cli.app import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def use_tmp_db(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    monkeypatch.setenv("IDEAFLOW_DB", db_path)


def test_add_idea():
    result = runner.invoke(app, ["add", "My test idea"])
    assert result.exit_code == 0
    assert "My test idea" in result.stdout


def test_add_with_tags():
    result = runner.invoke(app, ["add", "Tagged idea", "--tag", "ai", "--tag", "ml"])
    assert result.exit_code == 0
    assert "Tagged idea" in result.stdout


def test_list_ideas():
    runner.invoke(app, ["add", "First"])
    runner.invoke(app, ["add", "Second"])
    result = runner.invoke(app, ["list"])
    assert result.exit_code == 0
    assert "First" in result.stdout
    assert "Second" in result.stdout


def test_list_with_tag_filter():
    runner.invoke(app, ["add", "Has tag", "--tag", "special"])
    runner.invoke(app, ["add", "No tag"])
    result = runner.invoke(app, ["list", "--tag", "special"])
    assert result.exit_code == 0
    assert "Has tag" in result.stdout
    assert "No tag" not in result.stdout


def test_show_idea():
    result = runner.invoke(app, ["add", "Show me"])
    # Extract ID from output
    lines = result.stdout.strip().split("\n")
    # Find the ID in the output
    add_result = runner.invoke(app, ["add", "Show target"])
    result = runner.invoke(app, ["list", "--json"])
    ideas = json.loads(result.stdout)
    idea_id = ideas[0]["id"]

    result = runner.invoke(app, ["show", idea_id[:8]])
    assert result.exit_code == 0
    assert "Show target" in result.stdout


def test_json_output():
    runner.invoke(app, ["add", "JSON test", "--tag", "x"])
    result = runner.invoke(app, ["list", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)
    assert data[0]["title"] == "JSON test"


def test_search():
    runner.invoke(app, ["add", "Machine learning project"])
    runner.invoke(app, ["add", "Cute cat pictures"])
    result = runner.invoke(app, ["search", "artificial intelligence"])
    assert result.exit_code == 0
    # ML should appear in results
    assert "Machine learning" in result.stdout
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/cli/test_cli.py -v`
Expected: FAIL with `ImportError`

**Step 3: Write the CLI app**

```python
# ideaflow/cli/app.py
from __future__ import annotations

import json
import os
from typing import Optional

import typer

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.embedder import Embedder
from ideaflow.core.store import IdeaStore

app = typer.Typer(name="idea", no_args_is_help=True)

_store: IdeaStore | None = None


def _get_store() -> IdeaStore:
    global _store
    if _store is None:
        db_path = os.environ.get("IDEAFLOW_DB")
        conn = get_connection(db_path)
        init_db(conn)
        embedder = Embedder()
        _store = IdeaStore(conn, embedder=embedder)
    return _store


def _reset_store() -> None:
    """Reset for testing."""
    global _store
    _store = None


@app.command()
def add(
    title: str = typer.Argument(..., help="Idea title"),
    tag: Optional[list[str]] = typer.Option(None, "--tag", help="Tags"),
    json_output: bool = typer.Option(False, "--json", help="JSON output"),
):
    """Add a new idea."""
    _reset_store()
    store = _get_store()
    idea = store.add(title, tags=tag or [])
    if json_output:
        typer.echo(json.dumps(idea.to_dict(), indent=2))
    else:
        typer.echo(f"Added: {idea.title} [{idea.id[:8]}]")


@app.command("list")
def list_ideas(
    tag: Optional[str] = typer.Option(None, "--tag", help="Filter by tag"),
    todo: bool = typer.Option(False, "--todo", help="Show only todos"),
    json_output: bool = typer.Option(False, "--json", help="JSON output"),
):
    """List ideas."""
    _reset_store()
    store = _get_store()
    ideas = store.list_ideas(tag=tag, todo_only=todo)
    if json_output:
        typer.echo(json.dumps([i.to_dict() for i in ideas], indent=2))
    else:
        if not ideas:
            typer.echo("No ideas found.")
            return
        for idea in ideas:
            status = f" [{idea.status}]" if idea.status else ""
            tags = f" ({', '.join(idea.tags)})" if idea.tags else ""
            typer.echo(f"  {idea.id[:8]}  {idea.title}{status}{tags}")


@app.command()
def show(
    id_prefix: str = typer.Argument(..., help="Idea ID or prefix"),
    json_output: bool = typer.Option(False, "--json", help="JSON output"),
):
    """Show idea details."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    if json_output:
        typer.echo(json.dumps(idea.to_dict(), indent=2))
    else:
        typer.echo(f"ID:      {idea.id}")
        typer.echo(f"Title:   {idea.title}")
        if idea.body:
            typer.echo(f"Body:    {idea.body}")
        if idea.tags:
            typer.echo(f"Tags:    {', '.join(idea.tags)}")
        if idea.status:
            typer.echo(f"Status:  {idea.status}")
        typer.echo(f"Created: {idea.created_at}")

        links = store.get_links(idea.id)
        if links:
            typer.echo("\nLinked:")
            for l in links:
                typer.echo(f"  {l.id[:8]}  {l.title}")

        similar = store.get_similar(idea.id)
        if similar:
            typer.echo("\nSimilar:")
            for s in similar:
                typer.echo(f"  {s['idea'].id[:8]}  {s['idea'].title} ({s['score']:.2f})")


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    limit: int = typer.Option(10, "--limit", "-n", help="Max results"),
    json_output: bool = typer.Option(False, "--json", help="JSON output"),
):
    """Semantic search across ideas."""
    _reset_store()
    store = _get_store()
    results = store.search(query, limit=limit)
    if json_output:
        typer.echo(json.dumps(
            [{"idea": r["idea"].to_dict(), "score": r["score"]} for r in results],
            indent=2,
        ))
    else:
        if not results:
            typer.echo("No results found.")
            return
        for r in results:
            idea = r["idea"]
            score = r["score"]
            typer.echo(f"  {idea.id[:8]}  {idea.title} ({score:.2f})")
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/cli/test_cli.py -v`
Expected: All 7 tests PASS

**Step 5: Commit**

```bash
git add ideaflow/cli/app.py tests/cli/test_cli.py ideaflow/__main__.py
git commit -m "feat: add CLI with add, list, show, and search commands"
```

---

### Task 9: CLI — Edit, Tag, Link, Todo Commands

**Files:**
- Modify: `ideaflow/cli/app.py`
- Create: `tests/cli/test_cli_commands.py`

**Step 1: Write the failing test**

```python
# tests/cli/test_cli_commands.py
import json

import pytest
from typer.testing import CliRunner

from ideaflow.cli.app import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def use_tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEAFLOW_DB", str(tmp_path / "test.db"))


def _add_and_get_id(title: str) -> str:
    runner.invoke(app, ["add", title])
    result = runner.invoke(app, ["list", "--json"])
    ideas = json.loads(result.stdout)
    return next(i["id"] for i in ideas if i["title"] == title)


def test_tag_add():
    idea_id = _add_and_get_id("Tag target")
    result = runner.invoke(app, ["tag", idea_id[:8], "add", "newtag"])
    assert result.exit_code == 0
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    data = json.loads(show.stdout)
    assert "newtag" in data["tags"]


def test_tag_rm():
    runner.invoke(app, ["add", "Tag rm test", "--tag", "old"])
    result = runner.invoke(app, ["list", "--json"])
    idea_id = json.loads(result.stdout)[0]["id"]
    runner.invoke(app, ["tag", idea_id[:8], "rm", "old"])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    data = json.loads(show.stdout)
    assert "old" not in data["tags"]


def test_link_and_graph():
    id_a = _add_and_get_id("Link A")
    id_b = _add_and_get_id("Link B")
    result = runner.invoke(app, ["link", id_a[:8], id_b[:8]])
    assert result.exit_code == 0

    result = runner.invoke(app, ["graph", id_a[:8]])
    assert result.exit_code == 0
    assert "Link B" in result.stdout


def test_unlink():
    id_a = _add_and_get_id("Unlink A")
    id_b = _add_and_get_id("Unlink B")
    runner.invoke(app, ["link", id_a[:8], id_b[:8]])
    runner.invoke(app, ["unlink", id_a[:8], id_b[:8]])
    result = runner.invoke(app, ["graph", id_a[:8]])
    assert "Unlink B" not in result.stdout


def test_todo_workflow():
    idea_id = _add_and_get_id("Todo item")
    runner.invoke(app, ["todo", idea_id[:8]])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(show.stdout)["status"] == "pending"

    runner.invoke(app, ["wip", idea_id[:8]])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(show.stdout)["status"] == "in_progress"

    runner.invoke(app, ["done", idea_id[:8]])
    show = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(show.stdout)["status"] == "done"


def test_list_todo_filter():
    _add_and_get_id("Not a todo")
    todo_id = _add_and_get_id("Is a todo")
    runner.invoke(app, ["todo", todo_id[:8]])
    result = runner.invoke(app, ["list", "--todo"])
    assert "Is a todo" in result.stdout
    assert "Not a todo" not in result.stdout
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/cli/test_cli_commands.py -v`
Expected: FAIL — commands don't exist yet

**Step 3: Add commands to CLI app**

Append to `ideaflow/cli/app.py`:

```python
@app.command()
def tag(
    id_prefix: str = typer.Argument(..., help="Idea ID or prefix"),
    action: str = typer.Argument(..., help="'add' or 'rm'"),
    tag_name: str = typer.Argument(..., help="Tag name"),
):
    """Add or remove a tag."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    if action == "add":
        store.add_tag(idea.id, tag_name)
        typer.echo(f"Tag '{tag_name}' added to [{idea.id[:8]}]")
    elif action == "rm":
        store.remove_tag(idea.id, tag_name)
        typer.echo(f"Tag '{tag_name}' removed from [{idea.id[:8]}]")
    else:
        typer.echo(f"Unknown action '{action}'. Use 'add' or 'rm'.", err=True)
        raise typer.Exit(1)


@app.command()
def link(
    id_a: str = typer.Argument(..., help="First idea ID or prefix"),
    id_b: str = typer.Argument(..., help="Second idea ID or prefix"),
):
    """Link two ideas."""
    _reset_store()
    store = _get_store()
    a = store.get(id_a) or store.get_by_prefix(id_a)
    b = store.get(id_b) or store.get_by_prefix(id_b)
    if not a or not b:
        typer.echo("Could not find one or both ideas.", err=True)
        raise typer.Exit(1)
    store.link(a.id, b.id)
    typer.echo(f"Linked [{a.id[:8]}] <-> [{b.id[:8]}]")


@app.command()
def unlink(
    id_a: str = typer.Argument(..., help="First idea ID or prefix"),
    id_b: str = typer.Argument(..., help="Second idea ID or prefix"),
):
    """Unlink two ideas."""
    _reset_store()
    store = _get_store()
    a = store.get(id_a) or store.get_by_prefix(id_a)
    b = store.get(id_b) or store.get_by_prefix(id_b)
    if not a or not b:
        typer.echo("Could not find one or both ideas.", err=True)
        raise typer.Exit(1)
    store.unlink(a.id, b.id)
    typer.echo(f"Unlinked [{a.id[:8]}] <-> [{b.id[:8]}]")


@app.command()
def graph(
    id_prefix: str = typer.Argument(..., help="Idea ID or prefix"),
    json_output: bool = typer.Option(False, "--json", help="JSON output"),
):
    """Show linked and similar ideas."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    g = store.get_graph(idea.id)
    if json_output:
        typer.echo(json.dumps({
            "idea": idea.to_dict(),
            "linked": [i.to_dict() for i in g["linked"]],
            "similar": [{"idea": s["idea"].to_dict(), "score": s["score"]} for s in g["similar"]],
        }, indent=2))
    else:
        typer.echo(f"Graph for: {idea.title} [{idea.id[:8]}]")
        if g["linked"]:
            typer.echo("\nLinked:")
            for l in g["linked"]:
                typer.echo(f"  {l.id[:8]}  {l.title}")
        if g["similar"]:
            typer.echo("\nSimilar:")
            for s in g["similar"]:
                typer.echo(f"  {s['idea'].id[:8]}  {s['idea'].title} ({s['score']:.2f})")
        if not g["linked"] and not g["similar"]:
            typer.echo("  No connections yet.")


@app.command()
def edit(
    id_prefix: str = typer.Argument(..., help="Idea ID or prefix"),
):
    """Edit idea in $EDITOR."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    # Build markdown content for editing
    content = f"# {idea.title}\n\n{idea.body}"
    edited = typer.edit(content)
    if edited is None:
        typer.echo("No changes made.")
        return
    # Parse: first line starting with # is title, rest is body
    lines = edited.strip().split("\n")
    new_title = lines[0].lstrip("# ").strip() if lines else idea.title
    new_body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
    store.update(idea.id, title=new_title, body=new_body)
    if store.embedder:
        updated = store.get(idea.id)
        store._update_embedding(updated)
        store._update_similarity(idea.id)
    store.sync_wiki_links(store.get(idea.id))
    typer.echo(f"Updated [{idea.id[:8]}]")


@app.command()
def todo(id_prefix: str = typer.Argument(..., help="Idea ID or prefix")):
    """Mark idea as pending todo."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    store.set_status(idea.id, "pending")
    typer.echo(f"[{idea.id[:8]}] marked as pending")


@app.command()
def wip(id_prefix: str = typer.Argument(..., help="Idea ID or prefix")):
    """Mark idea as in progress."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    store.set_status(idea.id, "in_progress")
    typer.echo(f"[{idea.id[:8]}] marked as in progress")


@app.command()
def done(id_prefix: str = typer.Argument(..., help="Idea ID or prefix")):
    """Mark idea as done."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    store.set_status(idea.id, "done")
    typer.echo(f"[{idea.id[:8]}] marked as done")
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/cli/test_cli_commands.py -v`
Expected: All 6 tests PASS

**Step 5: Run all tests**

Run: `cd /home/danielh/Projects/claude && uv run pytest -v`
Expected: All tests PASS

**Step 6: Commit**

```bash
git add ideaflow/cli/app.py tests/cli/test_cli_commands.py
git commit -m "feat: add tag, link, graph, edit, and todo CLI commands"
```

---

### Task 10: MCP Server

**Files:**
- Create: `ideaflow/mcp/server.py`
- Create: `tests/mcp/test_mcp.py`

**Step 1: Write the failing test**

```python
# tests/mcp/test_mcp.py
import json

import pytest
import pytest_asyncio

from mcp import ClientSession, types
from mcp.client.stdio import stdio_client, StdioServerParameters


# These tests are integration tests that spin up the MCP server as a subprocess.
# They're slower but test the real stdio transport.


@pytest.fixture
def server_params():
    return StdioServerParameters(
        command="uv",
        args=["run", "idea", "mcp"],
        env={"IDEAFLOW_DB": "/tmp/test_mcp_ideaflow.db"},
    )


@pytest.mark.asyncio
async def test_mcp_list_tools(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]
            assert "idea_add" in tool_names
            assert "idea_search" in tool_names
            assert "idea_list" in tool_names
            assert "idea_show" in tool_names
            assert "idea_edit" in tool_names
            assert "idea_link" in tool_names
            assert "idea_todo" in tool_names
            assert "idea_graph" in tool_names


@pytest.mark.asyncio
async def test_mcp_add_and_list(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Add an idea
            result = await session.call_tool("idea_add", {
                "title": "MCP test idea",
                "tags": ["test"],
            })
            content = result.content[0]
            assert isinstance(content, types.TextContent)
            data = json.loads(content.text)
            assert data["title"] == "MCP test idea"
            idea_id = data["id"]

            # List ideas
            result = await session.call_tool("idea_list", {})
            content = result.content[0]
            data = json.loads(content.text)
            assert any(i["title"] == "MCP test idea" for i in data)

            # Show idea
            result = await session.call_tool("idea_show", {"id": idea_id})
            content = result.content[0]
            data = json.loads(content.text)
            assert data["title"] == "MCP test idea"


@pytest.mark.asyncio
async def test_mcp_todo_workflow(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool("idea_add", {"title": "Todo via MCP"})
            idea_id = json.loads(result.content[0].text)["id"]

            await session.call_tool("idea_todo", {"id": idea_id, "status": "pending"})
            result = await session.call_tool("idea_show", {"id": idea_id})
            assert json.loads(result.content[0].text)["status"] == "pending"


@pytest.mark.asyncio
async def test_mcp_list_resources(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            resources = await session.list_resources()
            uris = [str(r.uri) for r in resources.resources]
            assert "idea://recent" in uris
            assert "idea://todos" in uris
```

**Step 2: Run test to verify it fails**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/mcp/test_mcp.py -v`
Expected: FAIL — `idea mcp` command doesn't exist yet

**Step 3: Write the MCP server**

```python
# ideaflow/mcp/server.py
from __future__ import annotations

import json
import os

from mcp.server import MCPServer

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.embedder import Embedder
from ideaflow.core.store import IdeaStore


def create_server() -> MCPServer:
    mcp = MCPServer("ideaflow")

    db_path = os.environ.get("IDEAFLOW_DB")
    conn = get_connection(db_path)
    init_db(conn)
    embedder = Embedder()
    store = IdeaStore(conn, embedder=embedder)

    @mcp.tool()
    def idea_add(title: str, body: str = "", tags: list[str] | None = None) -> str:
        """Add a new idea. Returns the created idea as JSON."""
        idea = store.add(title, body=body, tags=tags or [])
        store.sync_wiki_links(idea)
        return json.dumps(idea.to_dict())

    @mcp.tool()
    def idea_search(query: str, limit: int = 10) -> str:
        """Semantic search across all ideas. Returns ranked results as JSON."""
        results = store.search(query, limit=limit)
        return json.dumps([
            {"idea": r["idea"].to_dict(), "score": r["score"]}
            for r in results
        ])

    @mcp.tool()
    def idea_list(tag: str | None = None, status: str | None = None, limit: int = 50) -> str:
        """List ideas with optional filters. Returns JSON array."""
        todo_only = status is not None
        ideas = store.list_ideas(tag=tag, todo_only=todo_only, limit=limit)
        if status:
            ideas = [i for i in ideas if i.status == status]
        return json.dumps([i.to_dict() for i in ideas])

    @mcp.tool()
    def idea_show(id: str) -> str:
        """Get full details of an idea by ID or prefix. Returns JSON."""
        idea = store.get(id) or store.get_by_prefix(id)
        if not idea:
            return json.dumps({"error": f"No idea found matching '{id}'"})
        return json.dumps(idea.to_dict())

    @mcp.tool()
    def idea_edit(id: str, title: str | None = None, body: str | None = None, tags: list[str] | None = None) -> str:
        """Update an existing idea. Returns updated idea as JSON."""
        idea = store.get(id) or store.get_by_prefix(id)
        if not idea:
            return json.dumps({"error": f"No idea found matching '{id}'"})
        if title is not None or body is not None:
            store.update(idea.id, title=title, body=body)
        if tags is not None:
            # Replace all tags
            for t in idea.tags:
                store.remove_tag(idea.id, t)
            for t in tags:
                store.add_tag(idea.id, t)
        updated = store.get(idea.id)
        if store.embedder:
            store._update_embedding(updated)
            store._update_similarity(idea.id)
        store.sync_wiki_links(updated)
        return json.dumps(updated.to_dict())

    @mcp.tool()
    def idea_link(id_a: str, id_b: str) -> str:
        """Create a bidirectional link between two ideas."""
        a = store.get(id_a) or store.get_by_prefix(id_a)
        b = store.get(id_b) or store.get_by_prefix(id_b)
        if not a or not b:
            return json.dumps({"error": "Could not find one or both ideas"})
        store.link(a.id, b.id)
        return json.dumps({"linked": [a.id, b.id]})

    @mcp.tool()
    def idea_todo(id: str, status: str = "pending") -> str:
        """Set todo status on an idea. Status: pending, in_progress, done, or clear."""
        idea = store.get(id) or store.get_by_prefix(id)
        if not idea:
            return json.dumps({"error": f"No idea found matching '{id}'"})
        new_status = None if status == "clear" else status
        store.set_status(idea.id, new_status)
        updated = store.get(idea.id)
        return json.dumps(updated.to_dict())

    @mcp.tool()
    def idea_graph(id: str) -> str:
        """Get the link neighborhood of an idea (linked + similar). Returns JSON."""
        idea = store.get(id) or store.get_by_prefix(id)
        if not idea:
            return json.dumps({"error": f"No idea found matching '{id}'"})
        g = store.get_graph(idea.id)
        return json.dumps({
            "idea": idea.to_dict(),
            "linked": [i.to_dict() for i in g["linked"]],
            "similar": [{"idea": s["idea"].to_dict(), "score": s["score"]} for s in g["similar"]],
        })

    @mcp.resource("idea://recent")
    def recent_ideas() -> str:
        """Last 20 ideas as context."""
        ideas = store.list_ideas(limit=20)
        return json.dumps([i.to_dict() for i in ideas])

    @mcp.resource("idea://todos")
    def todo_ideas() -> str:
        """All open todos."""
        ideas = store.list_ideas(todo_only=True, limit=100)
        return json.dumps([i.to_dict() for i in ideas])

    return mcp
```

Add the `mcp` command to `ideaflow/cli/app.py`:

```python
@app.command()
def mcp():
    """Start the MCP server over stdio."""
    from ideaflow.mcp.server import create_server
    server = create_server()
    server.run(transport="stdio")
```

**Step 4: Run test to verify it passes**

Run: `cd /home/danielh/Projects/claude && uv run pytest tests/mcp/test_mcp.py -v --timeout=30`
Expected: All 4 tests PASS

**Step 5: Run full test suite**

Run: `cd /home/danielh/Projects/claude && uv run pytest -v`
Expected: All tests PASS

**Step 6: Commit**

```bash
git add ideaflow/mcp/server.py ideaflow/cli/app.py tests/mcp/test_mcp.py
git commit -m "feat: add MCP server with tools and resources"
```

---

### Task 11: Final Integration Test + Cleanup

**Files:**
- Create: `tests/test_integration.py`

**Step 1: Write integration test**

```python
# tests/test_integration.py
"""End-to-end test exercising the full workflow."""
import json

from typer.testing import CliRunner

from ideaflow.cli.app import app

runner = CliRunner()


def test_full_workflow(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEAFLOW_DB", str(tmp_path / "test.db"))

    # Add ideas
    runner.invoke(app, ["add", "Build a RAG pipeline", "--tag", "ai", "--tag", "project"])
    runner.invoke(app, ["add", "Vector search with sqlite-vec", "--tag", "ai"])
    runner.invoke(app, ["add", "Buy groceries", "--tag", "personal"])

    # List all
    result = runner.invoke(app, ["list", "--json"])
    ideas = json.loads(result.stdout)
    assert len(ideas) == 3

    # Filter by tag
    result = runner.invoke(app, ["list", "--tag", "ai", "--json"])
    ai_ideas = json.loads(result.stdout)
    assert len(ai_ideas) == 2

    # Search
    result = runner.invoke(app, ["search", "embedding database"])
    assert result.exit_code == 0

    # Todo workflow
    idea_id = ideas[0]["id"]
    runner.invoke(app, ["todo", idea_id[:8]])
    runner.invoke(app, ["wip", idea_id[:8]])
    runner.invoke(app, ["done", idea_id[:8]])

    result = runner.invoke(app, ["show", idea_id[:8], "--json"])
    assert json.loads(result.stdout)["status"] == "done"

    # Link two ideas
    id_a = ideas[0]["id"]
    id_b = ideas[1]["id"]
    runner.invoke(app, ["link", id_a[:8], id_b[:8]])

    result = runner.invoke(app, ["graph", id_a[:8], "--json"])
    graph = json.loads(result.stdout)
    assert len(graph["linked"]) == 1
```

**Step 2: Run full test suite**

Run: `cd /home/danielh/Projects/claude && uv run pytest -v`
Expected: All tests PASS

**Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: add end-to-end integration test"
```

# ideaflow/core/store.py
from __future__ import annotations

import json
import sqlite3
import struct
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from ideaflow.core.models import Idea

if TYPE_CHECKING:
    from ideaflow.core.embedder import Embedder


class IdeaStore:
    def __init__(self, conn: sqlite3.Connection, embedder: Embedder | None = None) -> None:
        self.conn = conn
        self.embedder = embedder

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

    # --- Embedding and similarity methods ---

    @staticmethod
    def _serialize_f32(vec: list[float]) -> bytes:
        """Serialize a list of floats to bytes using struct."""
        return struct.pack(f"{len(vec)}f", *vec)

    def _update_embedding(self, idea: Idea) -> None:
        """Compute and store embedding for an idea."""
        text = f"{idea.title}\n{idea.body}"
        embedding = self.embedder.embed(text)
        serialized = self._serialize_f32(embedding)
        # vec0 virtual tables don't support INSERT OR REPLACE, so delete then insert
        self.conn.execute("DELETE FROM vec_ideas WHERE id = ?", (idea.id,))
        self.conn.execute(
            "INSERT INTO vec_ideas (id, embedding) VALUES (?, ?)",
            (idea.id, serialized),
        )
        self.conn.commit()

    def _update_similarity(self, idea_id: str, threshold: float = 0.5, top_k: int = 5) -> None:
        """Find similar ideas and populate similarity cache."""
        # Delete existing similarity entries for this idea
        self.conn.execute("DELETE FROM similar WHERE idea_id = ?", (idea_id,))

        # Find similar ideas using vector search
        rows = self.conn.execute(
            """SELECT id, distance FROM vec_ideas
               WHERE embedding MATCH (SELECT embedding FROM vec_ideas WHERE id = ?)
               AND k = ?
               AND id != ?
               ORDER BY distance""",
            (idea_id, top_k, idea_id),
        ).fetchall()

        # Insert into similar table (convert distance to similarity score)
        for row in rows:
            similar_id = row["id"]
            distance = row["distance"]
            # Convert distance to similarity (closer = higher score)
            # Using 1 / (1 + distance) as a simple conversion
            similarity = 1 / (1 + distance)
            if similarity >= threshold:
                self.conn.execute(
                    "INSERT INTO similar (idea_id, similar_id, score) VALUES (?, ?, ?)",
                    (idea_id, similar_id, similarity),
                )

        self.conn.commit()

    def search(self, query: str, limit: int = 10) -> list[Idea]:
        """Semantic search for ideas matching the query."""
        if not self.embedder:
            return []

        # Embed the query
        query_embedding = self.embedder.embed(query)
        serialized = self._serialize_f32(query_embedding)

        # Search using vector similarity
        rows = self.conn.execute(
            """SELECT i.* FROM ideas i
               JOIN vec_ideas v ON i.id = v.id
               WHERE v.embedding MATCH ?
               AND k = ?
               ORDER BY distance""",
            (serialized, limit),
        ).fetchall()

        return [Idea.from_row(dict(r)) for r in rows]

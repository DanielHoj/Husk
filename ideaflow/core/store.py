# ideaflow/core/store.py
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from ideaflow.core.models import Idea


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

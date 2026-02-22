# ideaflow/mcp/server.py
from __future__ import annotations

import json
import os

from mcp.server import FastMCP

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.embedder import Embedder
from ideaflow.core.store import IdeaStore


def create_server() -> FastMCP:
    mcp = FastMCP("ideaflow")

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

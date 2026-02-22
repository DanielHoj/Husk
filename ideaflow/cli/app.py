"""Typer-based CLI for ideaflow."""

import json
import os
from typing import Optional

import typer

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.embedder import Embedder
from ideaflow.core.store import IdeaStore

app = typer.Typer(name="ideaflow", help="Idea management with semantic search")

# Global store instance
_store_instance: Optional[IdeaStore] = None


def _get_store() -> IdeaStore:
    """Get or create the IdeaStore singleton."""
    global _store_instance
    if _store_instance is None:
        db_path = os.environ.get("IDEAFLOW_DB")
        conn = get_connection(db_path)
        init_db(conn)
        embedder = Embedder()
        _store_instance = IdeaStore(conn, embedder=embedder)
    return _store_instance


def _reset_store() -> None:
    """Reset the store singleton (for testing)."""
    global _store_instance
    _store_instance = None


@app.command("add")
def add(
    title: str,
    tag: Optional[list[str]] = typer.Option(None, "--tag", "-t", help="Tag(s) to add"),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Add a new idea."""
    store = _get_store()
    idea = store.add(title=title, tags=tag or [])

    if json_output:
        typer.echo(json.dumps(idea.to_dict()))
    else:
        typer.echo(f"Added: {idea.title}")
        if idea.tags:
            typer.echo(f"Tags: {', '.join(idea.tags)}")
        typer.echo(f"ID: {idea.id}")


@app.command("list")
def list_ideas(
    tag: Optional[str] = typer.Option(None, "--tag", "-t", help="Filter by tag"),
    todo: bool = typer.Option(False, "--todo", help="Show only TODOs"),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """List all ideas."""
    store = _get_store()
    ideas = store.list_ideas(tag=tag, todo_only=todo)

    if json_output:
        typer.echo(json.dumps([idea.to_dict() for idea in ideas]))
    else:
        if not ideas:
            typer.echo("No ideas found.")
            return

        for idea in ideas:
            tags_str = f" [{', '.join(idea.tags)}]" if idea.tags else ""
            status_str = f" [{idea.status}]" if idea.status else ""
            typer.echo(f"{idea.id[:8]} | {idea.title}{tags_str}{status_str}")


@app.command("show")
def show(
    id_prefix: str,
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Show idea details by ID prefix."""
    store = _get_store()
    idea = store.get_by_prefix(id_prefix)

    if not idea:
        typer.echo(f"Error: No idea found with prefix '{id_prefix}'", err=True)
        raise typer.Exit(code=1)

    if json_output:
        typer.echo(json.dumps(idea.to_dict()))
    else:
        typer.echo(f"ID: {idea.id}")
        typer.echo(f"Title: {idea.title}")
        if idea.body:
            typer.echo(f"Body: {idea.body}")
        if idea.tags:
            typer.echo(f"Tags: {', '.join(idea.tags)}")
        if idea.status:
            typer.echo(f"Status: {idea.status}")
        typer.echo(f"Created: {idea.created_at}")
        typer.echo(f"Updated: {idea.updated_at}")


@app.command("search")
def search(
    query: str,
    limit: int = typer.Option(10, "--limit", "-n", help="Max results to return"),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Semantic search for ideas."""
    store = _get_store()
    results = store.search(query, limit=limit)

    if json_output:
        typer.echo(json.dumps([idea.to_dict() for idea in results]))
    else:
        if not results:
            typer.echo("No results found.")
            return

        for idea in results:
            tags_str = f" [{', '.join(idea.tags)}]" if idea.tags else ""
            typer.echo(f"{idea.id[:8]} | {idea.title}{tags_str}")

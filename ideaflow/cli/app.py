"""Typer-based CLI for ideaflow."""

import json
import os
from typing import Optional

import typer

from ideaflow.core.db import get_connection, init_db
from ideaflow.core.store import IdeaStore

app = typer.Typer(name="ideaflow", help="Idea management with semantic search", invoke_without_command=True)

# Global store instance
_store_instance: Optional[IdeaStore] = None


def _get_store(with_embedder: bool = False) -> IdeaStore:
    """Get or create the IdeaStore singleton.

    Args:
        with_embedder: If True, initialize with embedder for AI features (slower startup).
                      Only needed for add, edit, and search commands.
    """
    global _store_instance
    if _store_instance is None:
        db_path = os.environ.get("IDEAFLOW_DB")
        conn = get_connection(db_path)
        init_db(conn)
        embedder = None
        if with_embedder:
            # Lazy import to avoid loading torch/transformers for non-AI commands
            from ideaflow.core.embedder import Embedder
            embedder = Embedder()
        _store_instance = IdeaStore(conn, embedder=embedder)
    return _store_instance


def _reset_store() -> None:
    """Reset the store singleton (for testing)."""
    global _store_instance
    _store_instance = None


@app.callback()
def main(ctx: typer.Context) -> None:
    """Idea management with semantic search."""
    if ctx.invoked_subcommand is None:
        from ideaflow.tui.app import IdeaflowApp
        tui_app = IdeaflowApp()
        tui_app.run()


@app.command("add")
def add(
    title: str,
    tag: Optional[list[str]] = typer.Option(None, "--tag", "-t", help="Tag(s) to add"),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Add a new idea."""
    _reset_store()
    store = _get_store(with_embedder=True)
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
    _reset_store()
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
    _reset_store()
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
    _reset_store()
    store = _get_store(with_embedder=True)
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


@app.command()
def tag(
    id_prefix: str = typer.Argument(..., help="Idea ID or prefix"),
    action: str = typer.Argument(..., help="'add' or 'rm'"),
    tag_name: str = typer.Argument(..., help="Tag name"),
) -> None:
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
) -> None:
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
) -> None:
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
) -> None:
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
) -> None:
    """Edit idea in $EDITOR."""
    _reset_store()
    store = _get_store(with_embedder=True)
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
def todo(id_prefix: str = typer.Argument(..., help="Idea ID or prefix")) -> None:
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
def wip(id_prefix: str = typer.Argument(..., help="Idea ID or prefix")) -> None:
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
def done(id_prefix: str = typer.Argument(..., help="Idea ID or prefix")) -> None:
    """Mark idea as done."""
    _reset_store()
    store = _get_store()
    idea = store.get(id_prefix) or store.get_by_prefix(id_prefix)
    if not idea:
        typer.echo(f"No idea found matching '{id_prefix}'", err=True)
        raise typer.Exit(1)
    store.set_status(idea.id, "done")
    typer.echo(f"[{idea.id[:8]}] marked as done")


@app.command()
def mcp():
    """Start the MCP server over stdio."""
    from ideaflow.mcp.server import create_server
    server = create_server()
    server.run(transport="stdio")

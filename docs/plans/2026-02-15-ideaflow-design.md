# Ideaflow Design

CLI-first ideation tool with a knowledge graph, semantic search, and LLM integration via MCP.

## Approach

Monolith Python package — single codebase serves both the `idea` CLI and the MCP server. SQLite + sqlite-vec for storage and vector search. Local embeddings via sentence-transformers (no API keys).

## Data Model

Single SQLite database at `~/.local/share/ideaflow/ideas.db`.

### ideas

| Column     | Type         | Notes                                              |
|------------|--------------|----------------------------------------------------|
| id         | TEXT (ULID)  | Sortable, unique                                   |
| title      | TEXT         | Short summary                                      |
| body       | TEXT         | Markdown, may contain `[[wiki-links]]`             |
| status     | TEXT         | `null` (not a todo), `pending`, `in_progress`, `done` |
| tags       | TEXT         | JSON array of strings                              |
| embedding  | FLOAT[384]   | sqlite-vec, from all-MiniLM-L6-v2                  |
| created_at | TEXT         | ISO 8601                                           |
| updated_at | TEXT         | ISO 8601                                           |

### links

| Column    | Type    | Notes                                |
|-----------|---------|--------------------------------------|
| source_id | TEXT FK | The idea containing the `[[reference]]` |
| target_id | TEXT FK | The referenced idea                  |

### similar

| Column     | Type    | Notes            |
|------------|---------|------------------|
| idea_id    | TEXT FK |                  |
| similar_id | TEXT FK |                  |
| score      | REAL    | Cosine similarity |

Links extracted from `[[wiki-style]]` references on save. Similarity pairs computed on embedding (top-5 above 0.7 threshold).

## CLI Interface

Package: `ideaflow`. Command: `idea`.

```
# Capture
idea add "Use vector DB for search" --tag ai --tag project-x
idea add "Quick thought"

# Browse & search
idea list
idea list --tag ai
idea list --todo
idea search "semantic search query"
idea show <id-or-prefix>

# Edit
idea edit <id>                    # opens $EDITOR
idea tag <id> add "new-tag"
idea tag <id> rm "old-tag"

# Linking
idea link <id-a> <id-b>
idea unlink <id-a> <id-b>
idea graph <id>

# Todos
idea todo <id>
idea done <id>
idea wip <id>

# MCP
idea mcp
```

All commands accept ULID prefix for brevity. All commands support `--json` for scripting.

## MCP Server

Started via `idea mcp` over stdio.

### Tools

| Tool          | Description                                          |
|---------------|------------------------------------------------------|
| idea_add      | Create idea (title, body, tags). Returns new idea.   |
| idea_search   | Semantic search by query. Returns top-N results.     |
| idea_list     | List/filter by tag, status, recency.                 |
| idea_show     | Full detail including links and similar ideas.       |
| idea_edit     | Update title, body, or tags.                         |
| idea_link     | Create explicit link between two ideas.              |
| idea_todo     | Set todo status (pending/wip/done/clear).            |
| idea_graph    | Get link neighborhood (linked + similar).            |

### Resources

| Resource         | Description              |
|------------------|--------------------------|
| idea://recent    | Last 20 ideas as context |
| idea://todos     | All open todos           |

## Architecture

```
ideaflow/
├── core/
│   ├── db.py           # SQLite + sqlite-vec setup, migrations
│   ├── models.py       # Idea dataclass, serialization
│   ├── store.py        # CRUD, link extraction, queries
│   └── embedder.py     # sentence-transformers wrapper, lazy loading
├── cli/
│   └── app.py          # typer app, all commands
├── mcp/
│   └── server.py       # MCP server, wraps core/store
└── __main__.py         # entry point
```

### Embedding strategy

- Model: `all-MiniLM-L6-v2` (384 dims, ~80MB, fast on CPU)
- Lazy loaded on first call (~2s), cached in-process
- Computed inline on `idea add` and `idea edit`
- MCP server keeps model warm for session lifetime

### Data locations (XDG)

- Database: `~/.local/share/ideaflow/ideas.db`
- Config (future): `~/.config/ideaflow/config.toml`
- Model cache: `~/.cache/` (managed by sentence-transformers)

### Dependencies

- typer — CLI framework
- sqlite-vec — vector search extension
- sentence-transformers — local embeddings
- mcp — Anthropic MCP Python SDK
- python-ulid — sortable unique IDs

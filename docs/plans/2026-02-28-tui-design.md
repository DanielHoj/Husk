# Ideaflow TUI Design

Full-screen terminal dashboard for ideaflow, replacing the bare `idea` command. Built with Textual, vim keybindings throughout.

## Entry Point

Bare `idea` (no arguments) launches the TUI. All existing subcommands (`idea add`, `idea list`, etc.) continue to work unchanged.

## Layout

```
+---------------------+----------------------------------+
|  Ideas List         |  Detail / Edit                   |
|                     |                                  |
|  > Idea title 1     |  # Idea title 1                  |
|    Idea title 2     |                                  |
|    Idea title 3     |  Body text here...               |
|    ...              |                                  |
|                     |  Tags: [ai] [project-x]          |
|                     |  Status: pending                 |
|                     |  Links: Idea 4, Idea 7           |
|                     |  Similar: Idea 2 (0.85)          |
|                     |                                  |
+---------------------+                                  |
|  Search / Filter    |                                  |
|  > search query_    |                                  |
+---------------------+----------------------------------+
                     [Footer: keybindings / mode]
```

- Left column (~35%): idea list on top, search/filter input at bottom
- Right column (~65%): detail view, switches to edit mode or graph view
- Footer: context-sensitive keybinding hints, vim mode indicator

List rows: `ID_PREFIX | title [tags] [status]` — same format as CLI output.

## Vim Keybindings

Three modes: Normal, Insert, Command.

### Normal Mode (list focused)

| Key | Action |
|-----|--------|
| `j/k` | Move up/down |
| `gg/G` | Jump to top/bottom |
| `Ctrl-d/Ctrl-u` | Half-page down/up |
| `/` | Semantic search |
| `n/N` | Next/prev search result |
| `Enter` | Focus detail pane |

### Normal Mode (detail focused)

| Key | Action |
|-----|--------|
| `j/k` | Scroll body |
| `gg/G` | Top/bottom of body |
| `Escape` | Back to list |

### Actions (normal mode, either pane)

| Key | Action |
|-----|--------|
| `a` | Add new idea (enters insert mode) |
| `e` or `i` | Edit current idea inline (enters insert mode) |
| `dd` | Delete idea (with confirmation) |
| `t` | Cycle todo status (null -> pending -> in_progress -> done -> null) |
| `gf` | Follow link under cursor |
| `gl` | Show graph/links view |

### Insert Mode

| Key | Action |
|-----|--------|
| `Escape` | Save and return to normal mode |
| Standard text input | Within TextArea / Input widgets |

### Command Mode

| Key | Action |
|-----|--------|
| `:q` | Quit |
| `:w` | Save current edit |
| `:tag add <name>` | Add tag |
| `:tag rm <name>` | Remove tag |
| `:link <id>` | Link to another idea |
| `:help` | Show help |

Mode indicator in footer: `-- NORMAL --`, `-- INSERT --`, or `:` command input.

## Edit Flow

1. Press `e` or `i` on a selected idea
2. Detail pane switches to edit mode: title becomes Input widget, body becomes TextArea, tags become editable chip row
3. Footer shows `-- INSERT --`
4. `Escape` saves changes and returns to normal mode
5. Embeddings re-computed in the background after save

Adding (`a`): same edit pane but blank, cursor in title field.

## Search & Filter

- `/` enters search mode with debounced semantic search updating the list
- `:tag <name>` filters list by tag
- `Escape` clears filter, returns to full list
- Active filter shown above list: `[search: "vector db"]` or `[tag: ai]`
- First search triggers embedder load (~2s warmup), subsequent searches fast

## Graph View

`gl` replaces detail pane with graph:

```
Graph: Idea title [01KJ3JA6]

Linked:
  01KJ3J4T  Define git repo structure
  01KJ3J4R  Set up FluxCD

Similar:
  01KJ3J4P  Bootstrap Talos OS (0.85)
  01KJ3J4M  Provision Hetzner servers (0.72)
```

- `j/k` to navigate entries
- `Enter` to jump to that idea
- `Escape` to return to detail view

## Architecture

```
ideaflow/
  core/          # unchanged
  cli/
    app.py       # bare `idea` launches TUI, subcommands still work
  tui/
    app.py       # Textual App, screen composition
    widgets/
      idea_list.py    # scrollable list with vim nav
      detail.py       # read-only detail view
      editor.py       # edit mode (Input + TextArea + tags)
      graph.py        # graph/links view
      search.py       # search input with debounce
    vim.py       # vim mode state machine + keybinding logic
    theme.css    # Textual CSS theme
  mcp/           # unchanged
  __main__.py
```

### Vim Module

`vim.py` is a standalone state machine:
- Tracks current mode (Normal/Insert/Command)
- Buffers multi-key sequences (`gg`, `dd`)
- Translates key events into semantic actions
- Testable independently of widget code

### New Dependency

`textual` added to pyproject.toml dependencies.

## Visual Style

Moderate polish: clean borders, some color for tags/status/mode indicator, not heavy on decorative widgets. Textual CSS for theming, keeping it readable in both dark and light terminals.

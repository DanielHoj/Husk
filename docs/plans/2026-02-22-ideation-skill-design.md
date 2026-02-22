# Ideation Skill Design

## Overview

A Claude Code skill that takes an idea from ideaflow and runs a structured unfolding session — expanding it into a richer body, linking it to related ideas, and breaking it into actionable sub-ideas with todos.

## Location

`~/.claude/skills/ideation/SKILL.md` — user-level skill, available across all projects.

## Entry

User invokes with an idea ID prefix or search term (e.g., `/ideation 01KJ3G` or `/ideation "distributed caching"`).

## Flow

### Phase 1: Fetch & Orient

- If ID prefix: `idea_show` to fetch the idea
- If search term: `idea_search` to find matches, present top results, let user pick
- `idea_graph` to pull the idea's neighborhood (existing links + similar ideas)
- Present the idea and its context

### Phase 2: Socratic (2-3 questions)

- Ask probing questions one at a time, tailored to the idea
- Question types: "What problem does this solve?", "What would success look like?", "What's the part you're most uncertain about?"
- Use `AskUserQuestion` with multiple choice where possible
- Transition to generative when direction is clear

### Phase 3: Generative

Three sub-steps, each saved immediately via MCP:

1. **Expand body** — Rewrite the idea body with what was learned. `idea_edit` to update.
2. **Link related ideas** — Propose connections from graph search + conversation. `idea_link` for existing ideas, `idea_add` + `idea_link` for new related concepts.
3. **Break into sub-ideas** — 2-5 actionable pieces. `idea_add` each, `idea_link` to parent, `idea_todo` to mark as pending.

### Summary

Present what was created/modified at the end of the session.

## Structure

Single file: `SKILL.md`. No supporting files.

## MCP Tools Used

- `idea_show`, `idea_search`, `idea_graph` (read)
- `idea_edit` (update body)
- `idea_add`, `idea_link`, `idea_todo` (create sub-ideas)

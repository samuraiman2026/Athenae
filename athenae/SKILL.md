---
name: athenae
description: Interface with the Athenae multi-agent coding pipeline. Use for high-level tasks like building features, fixing complex bugs, or resuming coding sessions using the Athenae MCP server.
---

# Athenae Skill

This skill streamlines interaction with the Athenae MCP server, a multi-agent pipeline (Complexity → Research → Scope → Plan → Build → QA → Retro).

## Core Workflows

### 1. The "Build & Apply" Loop
When a user asks to "build", "create", or "fix" something using Athenae:
1. **Run**: Call `athenae.run_symposium(task=..., dir=...)`.
2. **Review**: Present the `session_id` and the generated files/retro summary to the user.
3. **Apply**: Ask if the user wants to apply the files to the project. If yes, call `athenae.apply_files(session_id=..., dir=...)`.

### 2. Resuming a Session
If a previous session failed during Build or QA, or if the user wants to iterate:
1. Call `athenae.resume(session_id=...)`. This skips the early stages and jumps to Build.

### 3. Safety & Rollback
Before applying files, remind the user that they can rollback if things go wrong:
- `athenae.rollback(session_id=...)` (Requires a git repository).

## Shorthand Commands (Mental Mappings)
- "athenae build [task]" -> `run_symposium(task="[task]", dir=os.getcwd())`
- "athenae apply [id]" -> `apply_files(session_id="[id]", dir=os.getcwd())`
- "athenae list" -> `get_sessions()`
- "athenae undo [id]" -> `rollback(session_id="[id]")`

## Best Practices
- **Context is King**: Always include the current directory (`dir=os.getcwd()`) in `run_symposium` so Athenae can "see" the existing code.
- **Incremental Progress**: Use `apply_files` into the project directory only after the user confirms they've seen the `retro` summary.
- **Git Hygiene**: Encourage the user to commit before applying large changes.

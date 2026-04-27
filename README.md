# Athenae: The Vibe Coder's War Room

A multi-agent SDLC orchestration system. Describe a task in plain English — a Symposium of seven AI philosophers works through it in sequence and ships code.

---

## Getting Started

### Step 1 — Run setup
```bash
python3 setup_athenae.py
```
Registers Athenae as an MCP server in Claude Code, Claude Desktop, and Gemini CLI automatically.

### Step 2 — Start a task
**Via Claude Code (recommended):**
```
Use Athenae to build a login page with email and password fields.
```

**Via terminal:**
```bash
python3 ath.py build "A to-do app with add, remove, and list commands"
```

The live view (`athenae_live.py`) starts automatically when a task begins. No manual launch needed.

---

## The Agent Symposium

Seven specialists run in sequence. Each one hands off to the next with full context.

| Agent | Stage | Role |
|---|---|---|
| **Aristotle** | Complexity | Sizes the task — routes simple vs complex to appropriate models |
| **Heraclitus** | Research | Reads the codebase, maps the current state |
| **Euclid** | Scope | Defines exact boundaries — what changes, what stays |
| **Plato** | Plan | Writes the architectural blueprint before any code is touched |
| **Pythagoras** | Build | Constructs the code |
| **Diogenes** | QA | Adversarial gatekeeper — approves or blocks with specific critique |
| **Epicurus** | Retro | Evaluates the final outcome, signs off on delivery |

If Diogenes blocks, the pipeline loops back to Pythagoras automatically (max 3 attempts). If Plato's plan needs redirecting, the **Agora** pivot routes through Plato before resuming Build.

---

## Live View

`athenae_live.py` is a desktop overlay that shows the Symposium working in real time.

**What it shows:**
- **Active philosopher** — portrait, name, role, and guiding quote on the left panel
- **Live output stream** — the active agent's output streams character by character
- **Symposium Log** — completed philosophers' work appears as signed cards at the bottom, building up as the pipeline advances. Each card shows the philosopher's accent color, their role, a cleaned excerpt of their output, and a ✓ DONE badge.
- **Pipeline tracker** — all 7 stages, with the active one highlighted in the philosopher's unique color
- **Stage counter** — `3 of 7` so you know where things stand

**Visual effects:**
- Starfield background drifting slowly behind the right panel
- CRT scanlines + corner vignette overlay
- Glitch flash on each stage transition
- Blinking cursor after stream completes

The window fades in when a session starts and withdraws when it ends. It is always on top.

---

## Using from Claude Code or Claude Desktop

After setup, Claude has access to these tools:

| Tool | What it does |
|---|---|
| `run_symposium` | Run the full pipeline on a task |
| `apply_files` | Copy generated files into your project directory |
| `get_sessions` | List past sessions |
| `rollback` | Restore a session to a previous hash (requires git repo) |
| `resume` | Retry a session from the Build stage |

**Example prompts:**
```
Athenae, build a REST API with GET /users and POST /users.
Apply the output from the last session to ./my-project.
Show me my recent Athenae sessions.
Resume session abc12345 — QA failed last time.
Roll back session abc12345 in ~/Documents/MyApp.
```

---

## Terminal CLI

```bash
python3 ath.py build "Add dark mode to this app" --dir ./my-app
python3 ath.py build "Fix the auth bug" --file ./api/auth.py
python3 ath.py list
```

**New Advanced Flags (athenae.py):**
- `--pause`: Enables Human-in-the-loop mode. The symposium will pause after each philosopher finishes, allowing you to inject feedback before the next one begins.
- `--model [auto|fast|pro]`: Override model routing. Use `fast` to force Gemini Flash for all stages (cheaper/faster), or `pro` for maximum reasoning quality.
- `--resume [session_id]`: Resume a crashed or interrupted session from the last checkpoint.

---

## New Features (v2.1)

- **Interactive Symposium**: Pause and redirect agents mid-flight.
- **Token Tracking**: Real-time token usage and cost estimation displayed in the Live View footer.
- **Lean Context**: Pythagoras now passes only file paths to subsequent agents, who use a `bash` tool to read code only as needed, saving ~90% of input tokens for long sessions.
- **Reliable Checkpointing**: Sessions are persisted via LangGraph Memory (with SQLite support ready for prod), enabling seamless resumption.
- **macOS Notifications**: Get a native alert when the Symposium completes.

---

## Architecture

```
athenae.py / mcp_server.py / main.py
        │
        └── FastAPI (port 8765)
                │
                └── LangGraph state machine
                        │
                        ├── Complexity (Aristotle)
                        ├── Research   (Heraclitus)
                        ├── Scope      (Euclid)
                        ├── Plan       (Plato)
                        ├── Build      (Pythagoras)
                        ├── QA         (Diogenes) ──[block]──► Build (max 3x)
                        ├── Retro      (Epicurus)
                        └── Agora      (Plato, pivot) ──► Build
                                │
                                ├── Codex: append-only JSONL per session
                                │   SHA256-hashed entries, enables rollback
                                │
                                └── .athenae_state.json ──► athenae_live.py
```

**State** (`AthenaeState`): Pydantic model. Single source of truth through the pipeline.

**Codex**: Per-session JSONL at `logs/{session_id}/codex.jsonl`. Every transition is SHA256-committed before the next stage runs. `/symposium/rollback` restores to any hash.

**API surface:**
```
POST /symposium/stream           SSE stream of stage events
POST /symposium/rollback         Restore state to a codex hash
GET  /symposium/codex/{id}       Full hashed stage history
GET  /symposium/sessions         All sessions, newest first
```

---

## Troubleshooting

**Claude doesn't see Athenae tools after setup.**
Fully quit and restart Claude Desktop (not just close the window). Then ask: "What tools do you have?"

**The live view isn't appearing.**
It auto-starts when a task runs via `main.py` or `mcp_server.py`. If running manually, `python3 athenae_live.py &` and then start a task.

**Rollback says "not a git repo".**
Run `git init` in your project folder first.

**A build failed mid-way.**
Use `resume` — it replays the Research/Scope/Plan context and retries from Build.

# Athenae

**Tell it what to build. A team of AI specialists thinks it through, writes the code, and puts it in your project.**

You describe the task. Five agents handle it — one researches the approach, one maps the architecture, one plans it, one writes the code, one tries to break it. If the QA agent finds problems, the builder gets it back automatically. When it passes, you say yes and the files land in your project.

---

## Two ways to use it

| | Python CLI | MCP Server |
|---|---|---|
| **How you run it** | Terminal command | Inside Claude Code or Gemini CLI |
| **Who drives it** | You, step by step | The AI assistant you're already talking to |
| **Best for** | Running Athenae directly | Asking Claude/Gemini to use Athenae as a tool |

---

## Option 1 — Python CLI

### Setup (once)

```bash
git clone https://github.com/samuraiman2026/Athenae.git
cd Athenae
python athenae.py
```

On first run it installs dependencies, asks for your Gemini API key (free — [get one here](https://aistudio.google.com/app/apikey)), saves it, and starts. You're never asked again.

---

### Run a task

**No existing code — build something new:**
```bash
python athenae.py "build a REST API for a todo app with user auth"
```

**With your existing project:**
```bash
python athenae.py "add rate limiting" --dir ./my-app
```

**With a single file:**
```bash
python athenae.py "add input validation" --file ./api/routes.py
```

**With extra instructions:**
```bash
python athenae.py "add dark mode" --dir ./my-app --context "use CSS variables, no JS"
```

**Interactive (no flags — it asks you everything):**
```bash
python athenae.py
```

---

### What you see

```
  session: a3f9c12b

  ┌─ ARISTOTLE   Research ──────────────────────────────┐
  │  First principles: this is a CRUD API with JWT      │
  │  auth. Core risk is the token refresh cycle.        │
  └──────────────────────────────────────────────────────┘

  ┌─ EUCLID      Scope ─────────────────────────────────┐
  │  Three modules: auth, todos, users. Clean           │
  │  dependency graph. PostgreSQL via SQLAlchemy.       │
  └──────────────────────────────────────────────────────┘

  ┌─ PLATO       Plan ──────────────────────────────────┐
  │  Phase 1: JWT middleware. Phase 2: user model.      │
  │  Phase 3: todo CRUD with ownership checks.          │
  └──────────────────────────────────────────────────────┘

  ┌─ ARCHIMEDES  Build ─────────────────────────────────┐
  │  ... writes the code ...                            │
  └──────────────────────────────────────────────────────┘

  ┌─ ARCHIMEDES  Files ─────────────────────────────────┐
  │  output/a3f9c12b/auth/jwt.py                        │
  │  output/a3f9c12b/routes/todos.py                    │
  │  output/a3f9c12b/models/user.py                     │
  └──────────────────────────────────────────────────────┘

  ┌─ DIOGENES    QA ────────────────────────────────────┐
  │  ✓  approved                                        │
  └──────────────────────────────────────────────────────┘
```

---

### Apply the generated files

After the pipeline finishes, if you passed `--dir`, Athenae asks:

```
  Apply 3 generated file(s) to ./my-app/? [y/N]
    auth/jwt.py
    routes/todos.py
    models/user.py

  > y

  Applied 3 file(s):
    ✓  ./my-app/auth/jwt.py
    ✓  ./my-app/routes/todos.py
    ✓  ./my-app/models/user.py

  Commit and push? [y/N]

  > y

  Committed and pushed.
```

Say `N` at either prompt to stop there — the files stay in `output/<session_id>/` for you to review first.

---

### Undo changes

If you applied files and want to roll them back:

```bash
python athenae.py --rollback a3f9c12b --dir ./my-app
```

This runs `git restore` on the exact files that were written. Your project returns to how it was before.

---

### Resume a previous session

If QA blocked and you want Archimedes to try again using the same Research/Scope/Plan context:

```bash
python athenae.py --resume a3f9c12b
```

It reuses all the thinking from the previous session and rebuilds from scratch.

---

### All flags

```
python athenae.py "task"          Run a task directly
  --dir    PATH                   Existing project directory (reads all code files)
  --file   PATH                   Single existing file
  --context TEXT                  Extra instructions or constraints
  --output PATH                   Where to write generated files (default: output/<session_id>/)
  --resume SESSION_ID             Resume a previous session from the Build stage
  --rollback SESSION_ID           Undo files from a session using git restore
  --debug                         Verbose logging — shows retries, stage transitions, hashes
```

---

## Option 2 — MCP Server

This lets Claude Code or Gemini CLI call Athenae as a tool. Instead of running commands yourself, you just talk to your AI assistant and it drives Athenae for you.

### Setup

**Install the dependency (once):**
```bash
pip install mcp
```

**Register with Claude Code (once):**
```bash
claude mcp add athenae python3 /absolute/path/to/athenae/mcp_server.py
```

**Register with Gemini CLI** — add to `~/.gemini/settings.json`:
```json
{
  "mcpServers": {
    "athenae": {
      "command": "python3",
      "args": ["/absolute/path/to/athenae/mcp_server.py"]
    }
  }
}
```

That's the only setup. No server to start, no port to remember.

---

### How to use it

Once registered, just talk naturally inside Claude Code or Gemini CLI:

**Run a task:**
```
> use athenae to add OAuth to my app at ./my-app
```

**Apply the generated files:**
```
> apply the athenae output from that session to ./my-app
```

**Check past sessions:**
```
> show me recent athenae sessions
```

**Roll back:**
```
> roll back the last athenae session in ./my-app
```

**Resume:**
```
> resume athenae session a3f9c12b — QA blocked last time, try again
```

The assistant calls the tools, shows you what happened, and asks before applying anything to your project.

---

### What tools are available

| Tool | What it does |
|---|---|
| `run_symposium` | Runs the full pipeline (Complexity → Research → Scope → Plan → Build → QA → Retro) |
| `apply_files` | Copies generated files into your project directory |
| `get_sessions` | Lists recent sessions with their task and status |
| `rollback` | Runs `git restore` on files from a session |
| `resume` | Re-runs from Build using a previous session's context |

---

## The agents

| Agent | Role | Inspired by |
|---|---|---|
| **Plato** | Complexity assessment, planning, retrospective | Napoleon — clear strategy |
| **Aristotle** | Feasibility research | Feynman — first principles |
| **Euclid** | Architecture and scope mapping | Torvalds — hostile to bad structure |
| **Archimedes** | Code generation | Carmack — ship working code |
| **Diogenes** | Adversarial QA | Holmes — finds the improbable bug |

If Diogenes blocks the build, Archimedes gets it back automatically. After 3 failed QA cycles it advances to Retro regardless — the pipeline never hangs.

---

## The codex

Every session writes a hashed, append-only log to `logs/<session_id>/codex.jsonl`. Each stage gets a SHA256 hash. You can replay any session, restore any state, or audit every decision the agents made.

```bash
# See all past sessions
curl http://localhost:8765/symposium/sessions

# See the full history for a session (every agent, every output)
curl http://localhost:8765/symposium/codex/a3f9c12b

# Restore state to a specific point
curl -X POST http://localhost:8765/symposium/rollback \
     -H "Content-Type: application/json" \
     -d '{"session_id": "a3f9c12b", "target_hash": "the_hash_here"}'
```

---

## Model configuration

Athenae uses Gemini by default, with automatic model routing:
- **Fast model** (Flash) — Complexity, Research, Scope
- **Pro model** — Plan, Build, QA

Override in `.env`:
```env
ATHENAE_FLASH_MODEL=gemini-2.0-flash-exp
ATHENAE_PRO_MODEL=gemini-1.5-pro-latest
```

To switch to Claude (Anthropic API) instead of Gemini, see [`docs/switch-to-claude.md`](./docs/switch-to-claude.md).

---

## Project structure

```
athenae.py       CLI entry point — run this
mcp_server.py    MCP server — registered with Claude Code / Gemini CLI
main.py          FastAPI server + SSE streaming
graph.py         LangGraph state machine
agents.py        The five agent personas
state.py         Pydantic state schema
codex_handler.py Hashed append-only session log
logs/            Created at runtime — one folder per session
output/          Generated files — one folder per session
```

---

## Running tests

```bash
pytest tests/ -v
```

53 tests. No API key required — all LLM calls are mocked.

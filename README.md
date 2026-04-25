# Athenae

**Tell it what to build. Watch a team of AI specialists think it through.**

Athenae runs your idea through five AI agents before writing a single line of code. One researches whether your approach makes sense. One maps the architecture. One plans it. One builds it. One tries to break it — and sends it back to the builder if it succeeds.

You describe the task. The Symposium handles the rest.

---

## Get started

```bash
git clone https://github.com/samuraiman2026/Athenae.git
cd Athenae
python athenae.py
```

That's it. On first run it will:
- Install all dependencies automatically
- Ask for your Gemini API key (free, takes 30 seconds — [get one here](https://aistudio.google.com/app/apikey))
- Save it to `.env` so you're never asked again
- Start the server and run your task

After the first run, just do:

```bash
python athenae.py
```

---

## What it looks like

```
  ┌──────────────────────────────────────┐
  │   A T H E N A E                      │
  │   The Vibe Coder's Symposium          │
  └──────────────────────────────────────┘

  What do you want to build?
  > build a REST API for a todo app with user auth

  Any extra context? (press enter to skip)
  > use FastAPI and PostgreSQL

  Starting the Symposium...
  session: a3f9c12b

  ┌─ ARISTOTLE   Research ──────────────────┐
  │  First principles: this is a CRUD API   │
  │  with JWT auth. Core complexity is the  │
  │  token refresh cycle and session mgmt.  │
  └──────────────────────────────────────────┘

  ┌─ EUCLID      Scope ─────────────────────┐
  │  Three modules: auth, todos, users.     │
  │  Clean dependency graph. No circular    │
  │  imports. PostgreSQL via SQLAlchemy.    │
  └──────────────────────────────────────────┘

  ┌─ PLATO       Plan ──────────────────────┐
  │  Phase 1: JWT middleware. Phase 2:      │
  │  user model + auth routes. Phase 3:     │
  │  todo CRUD with ownership checks.       │
  └──────────────────────────────────────────┘

  ... and so on through Build, QA, Retro.
```

---

## Redirecting mid-run

Changed your mind halfway through? Pass a pivot as the third argument:

```bash
python athenae.py "build a REST API" "use FastAPI" "actually make it GraphQL"
```

Or just type it in the interactive prompt. The agent team reorients and continues from the Build stage with the new direction.

---

## Why not just use ChatGPT or Claude directly?

A single AI skips steps it doesn't know to take — it guesses at the architecture, misses edge cases, and has no one checking its work. You end up going back and forth 15 times.

Athenae forces structure before it builds:

| Agent | Job | Personality |
|---|---|---|
| **Aristotle** | Feasibility research | Feynman — questions everything |
| **Euclid** | Architecture mapping | Torvalds — hostile to bad structure |
| **Plato** | Execution planning | Napoleon — grand alignment |
| **Archimedes** | Code generation | Carmack — pure performance |
| **Diogenes** | Adversarial QA | Holmes — finds the improbable bug |

If Diogenes rejects the build, Archimedes gets it back automatically. After 3 failed cycles, the pipeline forces through to the Retro summary anyway — it never hangs forever.

---

## API reference

| Endpoint | Method | What it does |
|---|---|---|
| `/symposium/stream` | POST | Run a task, streams events as SSE |
| `/symposium/sessions` | GET | List all past sessions, newest first |
| `/symposium/codex/{session_id}` | GET | Full hashed stage history with agent output |
| `/symposium/rollback` | POST | Restore state to a specific hash |

---

## Rolling back to a previous state

Every stage is logged with a SHA256 hash. If a direction went wrong:

```bash
# See all your past sessions
curl http://localhost:8765/symposium/sessions

# See the full history for a session
curl http://localhost:8765/symposium/codex/{session_id}

# Restore a specific state
curl -X POST http://localhost:8765/symposium/rollback \
     -H "Content-Type: application/json" \
     -d '{"session_id": "abc123", "target_hash": "the_hash_here"}'
```

---

## Files

```
athenae.py       — start here (handles everything on first run)
main.py          — FastAPI server + SSE streaming
graph.py         — the state machine (LangGraph)
agents.py        — the five agent personas
state.py         — Pydantic state schema
codex_handler.py — hashed append-only log per session
logs/            — created at runtime, one folder per session
```

---

## Running tests

```bash
pytest tests/ -v
```

39 tests covering: pipeline routing, retry logic, structured handoffs, context trimming, and the full codex session lifecycle. No API key required — all LLM calls are mocked.

---

## Roadmap

- **Now** — CLI + streaming API
- **Next** — Rich terminal UI with live agent panels
- **Later** — Web GUI "War Room" with real-time agent feed, codex timeline, and one-click rollback

Full product plan: [VISION.md](./VISION.md)

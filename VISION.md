# VISION: Athenae — The Vibe Coder's War Room

**Single source of truth for product direction, architecture decisions, and roadmap.**

---

## 1. What Athenae Is

Athenae is a multi-agent SDLC orchestration system built for **vibe coders** — people who move fast, trust AI, and want to describe a task in plain English and watch it get built. The system runs a "**Symposium**" of agents through a structured pipeline (Complexity → Research → Scope → Plan → Build → QA → Retro), with cryptographic state tracking and the ability to pivot or roll back at any point.

**The core UX promise:** Type a task. Watch the agents think. Interrupt when needed. Ship.

---

## 2. The Agent Symposium

The Symposium is the heart of Athenae. When you start a task, you're not just talking to a chatbot; you're convening a council of experts.

| Agent | Role | Tradition | Stage |
|---|---|---|---|
| **ARISTOTLE** | Complexity Analyzer | — | Complexity |
| **HERACLITUS** | Researcher | Thales | Research |
| **EUCLID** | Scope Expert | Archimedes | Scope |
| **PLATO** | Orchestrator | Pericles | Plan, Retro, Agora |
| **PYTHAGORAS** | Builder | Ictinus | Build |
| **DIOGENES** | QA Gatekeeper | Cynic school | QA |
| **EPICURUS** | Retro Evaluator | — | Retro |

---

## 3. Current Architecture

```
FastAPI ──► LangGraph State Machine ──► Agent Nodes ──► Codex (JSONL)
              │                                           │
              ├── Complexity (Aristotle)                  └──► .athenae_state.json
              ├── Research   (Heraclitus)                        │
              ├── Scope      (Euclid)                            └──► Athenae Live (GUI)
              ├── Plan       (Plato)
              ├── Build      (Pythagoras)
              ├── QA         (Diogenes) ──[fail]──► Build (retry, max 3x)
              ├── Retro      (Plato)
              └── Agora      (Plato, pivot) ──► Build
```

**State (`AthenaeState`)**: Single source of truth. Pydantic model carrying messages, stage, QA flags, session ID, and hashed log chain.

**Codex**: Append-only JSONL per session. SHA256-hashed entries. Every state transition is committed before the next stage runs. Enables time-travel rollback.

**Live Broadcast**: Every stage update is mirrored to `.athenae_state.json`, including the **Real-time Output stream** from the active agent, which powers the `athenae_live.py` visualization.

---

## 4. Critical Bugs Fixed in Phase 1

These were all broken in the original scaffold:

1. **Graph routing was dead** (`graph.py:100`) — `Next_Stage` always wired back to `Research`, making Scope/Plan/Build/QA/Retro unreachable. Fixed by routing directly from `Codex_Commit` to the correct agent node via `transition_gate`.

2. **Pivot loop was infinite** — `pivot_requested` was never reset after the Agora node ran. Fixed by having `get_agora_pivot()` explicitly set `pivot_requested=False` in its return.

3. **Blocking async endpoint** (`main.py:37`) — `app_graph.invoke()` inside an `async def` blocked the event loop for the full pipeline duration (~30–60s). Fixed with `app_graph.astream()`.

4. **QA retry had no exit** — `is_approved=False` would loop Build→QA forever. Fixed with `qa_attempts` counter and `MAX_QA_ATTEMPTS = 3` hard limit.

5. **No session isolation** — all runs appended to the same `logs/athenae_codex.jsonl`. Fixed with `session_id` scoped to `logs/{session_id}/codex.jsonl`.

6. **`Stage.AGORA` broke sequential advance** — AGORA was in the Stage enum causing `list(Stage)` enumeration to include it as a valid sequential SDLC step. Fixed by removing `Next_Stage` node entirely.

7. **`memory.py` was dead code** — `LocalMemory` class was never imported or called. Removed.

8. **Live Visualization Sync** — Originally, the live GUI was disconnected from the real pipeline output. Fixed by broadcasting state + agent snippets to `.athenae_state.json`.

---

## 5. Phase Roadmap

### Phase 1: Solid Foundation (DONE)
**Goal:** Fix all bugs, add real-time streaming, add session management.

**Bug fixes:**
- [x] Fix graph routing (direct conditional edges, no `Next_Stage` node)
- [x] Fix pivot reset (Agora sets `pivot_requested=False`, routes to Build)
- [x] Fix async (SSE streaming endpoint replaces blocking `/build`)
- [x] Add QA retry limit (`qa_attempts`, `MAX_QA_ATTEMPTS = 3`)
- [x] Add `session_id` to state + codex (per-session JSONL files)
- [x] Remove dead code (`memory.py`, `rollback_index`, `Next_Stage`)
- [x] **New**: Real-time agent output streaming to Live GUI

**MVP features:**
- [x] Codex stores full agent output per stage (not just flags)
- [x] `stage_results` populated on every commit — feeds structured handoffs
- [x] Structured agent handoffs: each agent receives a `SystemMessage` briefing of all previous stages
- [x] Context window trimming: agents receive task + last 4 messages only
- [x] Retry logic on all LLM calls: 3 attempts, 2s/4s/8s backoff on rate-limit errors
- [x] `GET /symposium/sessions` — lists all past sessions, newest first
- [x] Session metadata (task, started\_at, completed, stage\_count) stored per session
- [x] Single entry point `athenae.py`: auto-installs deps, prompts for API key, starts server
- [x] **Athenae Live**: Tkinter-based live visualization with real-time philosopher commentary and code snippets.

**API surface:**
```
POST /symposium/stream           → SSE stream of stage events
POST /symposium/rollback         → restore state to a hash
GET  /symposium/codex/{id}       → full hashed stage history (with agent output)
GET  /symposium/sessions         → all sessions, newest first
```

**SSE event format:**
```json
{"event": "session_start",  "session_id": "abc123"}
{"event": "stage_update",   "node": "Research", "stage": "Research", "content": {...}}
{"event": "stage_update",   "node": "QA",       "is_approved": false, "qa_attempts": 1}
{"event": "complete",       "session_id": "abc123"}
{"event": "error",          "detail": "..."}
```

**Test coverage:**
- [x] 39 tests, 0 failures (`pytest tests/ -v`)
- Covers: context trimming, handoff builder, retry logic, transition gate (all paths), codex handler (full CRUD + session lifecycle)

---

### Phase 1.5: LLM Agnostic (Next)
**Goal:** Let users choose between Gemini, OpenAI, and Claude without touching agent code.

- [ ] Provider abstraction layer (`LLMProvider` protocol)
- [ ] Config via env var: `ATHENAE_PROVIDER=gemini|openai|claude`
- [ ] Per-agent model override support (e.g. Flash for Research, Pro for Build)
- [ ] Provider-specific structured output handling (Diogenes)
- [ ] Updated `athenae.py` to prompt for provider + key on first run

---

### Phase 2: Rich CLI (Next)
**Goal:** Give vibe coders a great terminal experience before the GUI exists.

- `athenae run "build a REST API for todos"` — fires the pipeline, renders live
- Use `rich` library for live panel rendering: agent name, streaming output, stage progress bar
- Keyboard shortcuts: `[P]` pivot, `[S]` stop, `[R]` rollback last
- Session ID shown so user can reference it later

```
┌─ ATHENAE ──────────────────────────────────────────────────┐
│  Task: Build a REST API for a todo app                     │
│  [■■■■□□□□□□]  BUILD                       session: abc123 │
│                                                            │
│  PYTHAGORAS: "Starting with the data layer.               │
│  A clean repository pattern keeps the API surface...      │
│                                                            │
│  [P]ivot   [S]top                                          │
└────────────────────────────────────────────────────────────┘
```

**Stack:** `rich`, `click` or `typer`, `httpx` (async SSE client), `asyncio`

---

### Phase 3: Web GUI — The War Room
**Goal:** A visual, real-time command center for the Symposium. Designed for vibe coders who aren't GUI experts — the UI should require almost no interaction beyond typing a task.

**Recommended stack:** Next.js 15 (App Router) + shadcn/ui + Tailwind

**Design principle:** The user has 3 interaction points. Everything else is read-only observation.

| Interaction | When | How |
|---|---|---|
| Task input | Once, at the start | One text box |
| QA gate | Once per run (maybe) | Two buttons |
| Pivot bar | Whenever instinct says redirect | Always-visible text input |

---

#### Screen 1: Launch

The only input screen. One field, one button.

```
┌─────────────────────────────────────────────────────────┐
│                                                         │
│              A T H E N A E                              │
│         The Vibe Coder's War Room                       │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  What do you want to build?                     │   │
│  │                                                 │   │
│  │  e.g. "Build a REST API for a todo app          │   │
│  │        with user auth and rate limiting"        │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  [Optional: extra context...]                           │
│                                                         │
│              [ Run the Symposium → ]                    │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

#### Screen 2: The War Room (Active Session)

Three fixed zones. Agent output builds downward like a chat thread — familiar, linear, readable top to bottom.

```
┌─────────────────────────────────────────────────────────┐
│  ATHENAE                            session: abc123 [■] │
├─────────────────────────────────────────────────────────┤
│                   ZONE 1: PIPELINE BAR                  │
│  ✓ Research  ✓ Scope  ● Plan  ○ Build  ○ QA  ○ Retro   │
│              done     live    waiting                    │
├─────────────────────────────────────────────────────────┤
│                   ZONE 2: AGENT FEED                    │
│                                                         │
│  ┌─ ARISTOTLE · Research · done ✓ ───────────────────┐  │
│  │  "First principles: this is a CRUD API with JWT   │  │
│  │  auth. The core complexity is token refresh..."   │  │
│  └───────────────────────────────────────  [expand] ─┘  │
│                                                         │
│  ┌─ EUCLID · Scope · done ✓ ─────────────────────────┐  │
│  │  "Three modules: auth, todos, users. Clean         │  │
│  │  dependency graph. No circular imports..."        │  │
│  └───────────────────────────────────────  [expand] ─┘  │
│                                                         │
│  ┌─ PLATO · Plan · thinking... ──────────────────────┐  │
│  │  "Campaign structure: Phase 1 begins with the     │  │
│  │  JWT middleware layer. Pericles' rule: secure     │  │
│  │  the supply lines before the advance..."  █       │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
├─────────────────────────────────────────────────────────┤
│                   ZONE 3: PIVOT BAR                     │
│  [ Redirect the Symposium...                     →  ]   │
└─────────────────────────────────────────────────────────┘
```

**Behaviors:**
- Completed agents collapse to a 2-line summary; `[expand]` to read in full
- The active agent is always expanded at the bottom, streaming live
- The pipeline bar shows stage progress at a glance
- The pivot bar is always visible — type at any point to redirect

---

#### Screen 3: The QA Gate

The one moment the UI stops and asks for input. Diogenes presents its verdict and waits.

```
│  ┌─ DIOGENES · QA · verdict ─────────────────────────┐  │
│  │                                                    │  │
│  │  ✗  BUILD BLOCKED                                  │  │
│  │                                                    │  │
│  │  Issues found:                                     │  │
│  │  • No input validation on POST /todos              │  │
│  │  • JWT expiry not handled in middleware            │  │
│  │  • Missing rate limiting                           │  │
│  │                                                    │  │
│  │  [ Send back to Pythagoras ]   [ Override & Ship ] │  │
│  └────────────────────────────────────────────────────┘  │
```

If approved, auto-advances to Retro with no user action needed.
After 3 failed QA cycles, the UI shows a warning and auto-advances regardless.

---

#### Screen 4: Pivot In Action

User types in the pivot bar mid-run. An Agora card appears immediately, Plato absorbs the new direction, then a new Pythagoras card follows.

```
│  ┌─ AGORA · Pivot · ⚡ redirecting ──────────────────┐  │
│  │  Your redirect: "Make it GraphQL instead of REST" │  │
│  │                                                   │  │
│  │  PLATO: Reorganizing the phalanx. The schema-     │  │
│  │  first approach changes the Build phase           │  │
│  │  significantly...  █                              │  │
│  └───────────────────────────────────────────────────┘  │
```

Pipeline bar resets Build/QA/Retro to `○` and the feed continues below.

---

#### Screen 5: Complete

```
│  ┌─ PLATO · Retro · done ✓ ──────────────────────────┐  │
│  │  "Campaign complete. The API is production-ready.  │  │
│  │  Three sprints, one pivot, two QA cycles. Ship."  │  │
│  └───────────────────────────────────────────────────┘  │
│                                                          │
│        [ New Campaign ]    [ View Codex Timeline ]       │
```

---

#### The Codex Sidebar (Slide-In Panel)

Opened by clicking "View Codex Timeline" at completion or via a `[Codex]` button in the header. This is the time-travel UI — every hashed state entry is listed in reverse chronological order.

```
          ┌─ CODEX ─────────────────────┐
          │  session: abc123             │
          │                             │
          │  ● Retro     14:32     [↩]  │
          │  ● QA        14:28     [↩]  │
          │  ● Build     14:21     [↩]  │
          │  ● Agora     14:15     [↩]  │  ← pivot point
          │  ● Build     14:09     [↩]  │
          │  ● QA        14:06     [↩]  │
          │  ● Plan      13:58     [↩]  │
          │  ● Scope     13:51     [↩]  │
          │  ● Research  13:44     [↩]  │
          │                             │
          │  [↩] = rollback to here     │
          └─────────────────────────────┘
```

Click `[↩]` on any entry → confirm dialog → state restored and a new session forks from that point.

---

#### URL Structure
- `/` — Launch screen
- `/session/[id]` — Live war room
- `/session/[id]/codex` — Full codex timeline + rollback

---

### Phase 4: VS Code Extension (Future)
- Side panel mirrors the web GUI war room
- Pythagoras can "ghost write" code directly into open files
- Diogenes diff view: shows proposed changes before accepting
- Agora pivot via Command Palette (`Cmd+Shift+P → Athenae: Pivot`)

---

## 6. Architecture: What Needs to Happen Before GUI

The backend is GUI-ready after Phase 1. The SSE stream is the contract between backend and any frontend. Nothing else needs to change before building the GUI.

**Frontend only needs to:**
1. POST to `/symposium/stream` → get `session_id`
2. Open EventSource to that endpoint and consume events
3. Render events in real-time

---

## 7. Multi-Model Strategy (Future Optimization)

Not all agents need the same model. Potential cost/speed split:

| Stage | Agent | Recommended Model |
|---|---|---|
| Research | Aristotle | Gemini 1.5 Flash (fast, cheap) |
| Scope | Euclid | Gemini 1.5 Flash |
| Plan | Plato | Gemini 1.5 Pro (needs strategy depth) |
| Build | Pythagoras | Gemini 1.5 Pro or Claude Sonnet (code quality) |
| QA | Diogenes | Gemini 1.5 Pro (structured output) |
| Retro | Plato | Gemini 1.5 Flash (summary) |

---

## 8. Structured Agent Outputs (Future)

Currently agents return raw text. Future improvement: each agent returns typed `StageOutput`:

```python
class ResearchOutput(BaseModel):
    feasibility: str
    risks: List[str]
    recommended_stack: List[str]

class ScopeOutput(BaseModel):
    modules: List[str]
    dependencies: List[str]
    architecture_notes: str
```

These feed into `stage_results` on the state, giving downstream agents structured context rather than raw message history.

---

## 9. Long-Term Ideas

- **Real code execution** — Pythagoras writes actual files to a sandbox; Diogenes runs tests
- **Git integration** — Codex commits map to actual git commits; rollback = `git reset`
- **Multi-session projects** — A project has multiple sessions (sprints), each builds on the last
- **Human-in-the-loop gates** — Pause before Build and show the Plan for user approval
- **Agent memory** — Agents accumulate cross-session knowledge about the codebase
- **Parallel agents** — Aristotle and Euclid can run concurrently (no dependency between them)

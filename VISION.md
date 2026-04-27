# VISION: Athenae — The Vibe Coder's War Room

**Single source of truth for product direction, architecture decisions, and roadmap.**

---

## 1. What Athenae Is

Athenae is a multi-agent SDLC orchestration system built for **vibe coders** — people who move fast, trust AI, and want to describe a task in plain English and watch it get built. The system runs a **Symposium** of seven agents through a structured pipeline (Complexity → Research → Scope → Plan → Build → QA → Retro), with cryptographic state tracking and the ability to pivot or roll back at any point.

**The core UX promise:** Type a task. Watch the agents think. Interrupt when needed. Ship.

---

## 2. The Agent Symposium

| Agent | Role | Tradition | Stage |
|---|---|---|---|
| **ARISTOTLE** | Complexity Analyzer | — | Complexity |
| **HERACLITUS** | Investigator | Thales | Research |
| **EUCLID** | Surveyor | Archimedes | Scope |
| **PLATO** | Architect | Pericles | Plan, Retro, Agora |
| **PYTHAGORAS** | Builder | Ictinus | Build |
| **DIOGENES** | Cynic / QA Gatekeeper | Cynic school | QA |
| **EPICURUS** | Evaluator | — | Retro |

---

## 3. Current Architecture

```
Entry points: athenae.py (CLI) · mcp_server.py (MCP) · main.py (FastAPI)
        │
        └── FastAPI ──► LangGraph State Machine ──► Agent Nodes
                                │                         │
                                │                    Codex_Commit (after each node)
                                │                         │
                          .athenae_state.json      logs/{session_id}/codex.jsonl
                                │                  (SHA256 append-only)
                                │
                          athenae_live.py (GUI)
                          polls every 500ms
```

**`AthenaeState`** (Pydantic): single source of truth. Carries messages, stage, QA flags, session ID, hashed log chain, output files.

**Codex**: Append-only JSONL per session. SHA256-hashed entries per stage transition. `transition_gate` in `graph.py` is the only routing logic. Enables time-travel rollback via `/symposium/rollback`.

**Live Broadcast**: Every stage update writes to `.athenae_state.json` (stage + session ID + full agent output + COMMENTARY speech). The live view polls this file.

---

## 4. Phase History

### Phase 1 — Foundation (DONE)

- Fixed graph routing (`Next_Stage` node removed, direct conditional edges via `transition_gate`)
- Fixed infinite pivot loop (Agora clears `pivot_requested`)
- Fixed blocking async (`app_graph.astream()` replaces `invoke()`)
- Fixed QA infinite loop (`qa_attempts` counter, `MAX_QA_ATTEMPTS=3`)
- Fixed session isolation (scoped JSONL per session_id)
- Real-time agent output broadcast to `.athenae_state.json`
- Structured agent handoffs: each agent receives full `stage_results` briefing
- Context window trimming (last 6 messages)
- LLM retry logic: 3 attempts, 2s/4s/8s backoff
- Session metadata: task, timestamps, stage count
- MCP server: `run_symposium`, `apply_files`, `get_sessions`, `rollback`, `resume`
- 39 passing tests (transition gate, codex, handoffs, context trimming, retry)

### Phase 1.5 — Live View Overhaul (DONE)

- **Symposium Log**: completed philosophers' work accumulates as signed cards at the bottom of the live view — shows the council building over time, not just one speaker at a time
- **Per-philosopher accent colors**: each of the 7 stages gets a unique color driving portrait border, pipeline highlight, speaker label, and log card accent strip
- **Dynamic speaker label**: static "AGENT OUTPUT" replaced with `⚙️ PYTHAGORAS · THE BUILDER` in the philosopher's color
- **Starfield background**: 140 drifting stars behind the right panel (50ms animation loop)
- **CRT scanlines + vignette**: `stipple="gray25"` horizontal lines every 4px, corner-darkening vignette
- **Glitch flash**: 6-step green flicker on each stage transition
- **Blinking cursor**: `█` appended after stream completes, toggles every 530ms
- **Bug fixes**: QA stage name capitalize bug (`"Qa"` → `"QA"`), `fade_in` not cancelled on `hide()`, stream job and cursor not cancelled on `hide()`, `last_output` not reset on `hide()`
- **Auto-start**: `main.py` and `mcp_server.py` launch `athenae_live.py` automatically

---

## 5. Feature Roadmap

Prioritized by impact vs effort. See full reasoning in session notes.

### P0 — Critical Path

| # | Feature | Impact | Effort |
|---|---------|--------|--------|
| 1 | **Real tool execution for Diogenes** — bash/file tools so QA can actually run tests instead of hallucinating approval | Critical | M |
| 2 | **Token-level streaming to live view** — pipe each LLM token as it arrives, not just the final output per stage | High | M |
| 3 | **Human-in-the-loop pause** — inject feedback at any stage boundary before the next agent picks up | High | M |

### P1 — High Value

| # | Feature | Impact | Effort |
|---|---------|--------|--------|
| 4 | **LangGraph SqliteSaver checkpointing** — crash recovery without losing the session | High | S |
| 5 | **Resume from any stage** — currently only from Build; should support Plan, Scope, Research | High | S |
| 6 | **QA retry loop visible in live view** — Diogenes rejection should show as a visible tension arc, not silently recycle | High | S |
| 7 | **Git auto-commit on Retro** — after Epicurus signs off, commit output files to a branch | High | S |
| 8 | **macOS notification on session complete** — fire native notification so users don't have to watch | High | XS |
| 9 | **Expandable log cards** — click a completed card to show the full agent output inline | Medium | S |
| 10 | **Token cost tracker** — surface token usage + estimated cost per stage in footer and cards | Medium | S |

### P2 — Quality of Life

| # | Feature | Impact | Effort |
|---|---------|--------|--------|
| 11 | **Stage duration on log cards** — show how long each philosopher took | Medium | XS |
| 12 | **Per-run model override** — `--model fast\|pro\|auto` flag, instead of env-var-only | Medium | XS |
| 13 | **Exponential backoff (tenacity)** — replace fixed retry delay in `_invoke_with_retry` | Medium | XS |
| 14 | **Webhook callback on complete** — POST session results to a URL | Medium | XS |
| 15 | **Parallel Research + Scope** — Heraclitus and Euclid are independent, can run simultaneously | Medium | L |
| 16 | **Philosopher tension indicator** — animate a Diogenes/Pythagoras clash when QA rejects | Medium | S |
| 17 | **Minimize to macOS menu bar** — persistent `⚗` icon instead of full hide between sessions | Low | M |
| 18 | **Session comparison** — diff two past Retro outputs side by side | Low | M |

### P3 — Bigger Bets

| # | Feature | Impact | Effort |
|---|---------|--------|--------|
| 19 | **Web UI (War Room)** — browser-based session viewer, Next.js 15 + shadcn/ui | High | XL |
| 20 | **VS Code / Cursor extension** — trigger runs from editor, live view in sidebar | High | XL |
| 21 | **Concurrent session support** — remove `.athenae_state.json` single-tenant bottleneck | High | L |
| 22 | **Proof artifacts** — Pythagoras produces runnable diffs, Diogenes cites line numbers | High | L |

---

## 6. Multi-Model Strategy

| Stage | Agent | Model |
|---|---|---|
| Complexity | Aristotle | Flash (routing/classification) |
| Research | Heraclitus | Flash (read-heavy, cheap) |
| Scope | Euclid | Flash (structured analysis) |
| Plan | Plato | Pro (strategy depth required) |
| Build | Pythagoras | Pro (code quality) |
| QA | Diogenes | Pro (structured critique) |
| Retro | Epicurus | Flash (synthesis/summary) |

Configured via `ATHENAE_FLASH_MODEL` and `ATHENAE_PRO_MODEL` env vars. Aristotle routes dynamically within the pipeline.

---

## 7. Structured Agent Outputs (Future)

Currently agents return raw text. Future: typed `StageOutput` per agent.

```python
class ComplexityOutput(BaseModel):
    score: int                    # 1-10
    routing: Literal["flash", "pro"]
    rationale: str

class ScopeOutput(BaseModel):
    modules: List[str]
    files_in_scope: List[str]
    files_out_of_scope: List[str]

class QAOutput(BaseModel):
    approved: bool
    issues: List[str]             # line-level critique
    proof: str                    # actual test output or file citation
```

These feed into `stage_results`, giving downstream agents structured context rather than raw text.

---

## 8. Web GUI — The War Room (Phase 3)

**Stack:** Next.js 15 (App Router) + Tailwind CSS + shadcn/ui  
**API contract:** SSE stream from `POST /symposium/stream` — no backend changes needed.

**Three interaction points (everything else is read-only):**

| Interaction | When | How |
|---|---|---|
| Task input | Once, at the start | Single text field |
| QA gate | Once per run (maybe) | Approve / Override buttons |
| Pivot bar | Anytime | Always-visible input, sends `pivot_msg` |

**Screen flow:** Launch → War Room (live feed of agent cards) → QA Gate (inline) → Pivot card (inline) → Complete → Codex sidebar (time-travel rollback).

Full screen designs and the `useSymposium` hook specification are in `GUI_ROADMAP.md`.

---

## 9. Long-Term

- **Real sandbox execution** — Pythagoras writes to a sandboxed container, Diogenes actually runs tests
- **Multi-session projects** — sessions as sprints, each builds on the last with persistent codebase memory
- **Agent memory** — cross-session knowledge about the codebase accumulates per project
- **LLM provider abstraction** — swap Gemini for Claude or OpenAI without touching agent code

# DEV_CONTEXT: Athenae SDLC Framework

## 1. Executive Summary

Athenae is a modular, state-gated multi-agent SDLC orchestration system for vibe coding — high-velocity iterative development where you describe a task in plain English and watch a council of AI agents work through it. The system uses a **Symposium of Agents**, each with a distinct Greek philosophical identity, to automate the full path from requirements to verified code.

---

## 2. System Architecture

```
Entry points:
  athenae.py        CLI — auto-starts FastAPI in background thread
  mcp_server.py     MCP server — Claude Code / Claude Desktop tool host
  main.py           FastAPI app — direct HTTP / SSE

FastAPI (port 8765)
  └── LangGraph state machine
        ├── Complexity  (Aristotle)
        ├── Research    (Heraclitus)
        ├── Scope       (Euclid)
        ├── Plan        (Plato)
        ├── Build       (Pythagoras)
        ├── QA          (Diogenes)  ──[block]──► Build (max 3x)
        ├── Retro       (Epicurus)
        ├── Agora       (Plato, pivot) ──► Build
        └── Codex_Commit (after every agent node)
              │
              ├── logs/{session_id}/codex.jsonl  (SHA256 append-only)
              └── .athenae_state.json            ──► athenae_live.py
```

**Layers:**
- **Orchestration**: LangGraph directed graph with conditional edges via `transition_gate`
- **Service**: FastAPI with SSE streaming (`/symposium/stream`)
- **Intelligence**: LangChain + Google Gemini (Flash for lightweight stages, Pro for Plan/Build/QA)
- **Persistence (Codex)**: Append-only JSONL, SHA256-hashed entries per stage, enables time-travel rollback
- **Live UI**: Tkinter desktop overlay (`athenae_live.py`), polled every 500ms from `.athenae_state.json`

---

## 3. The Agent Symposium

| Agent | Stage | Model | Tradition | Cognitive Role |
|---|---|---|---|---|
| **ARISTOTLE** | Complexity | Flash | — | Sizes the task, routes flash vs pro, sets framing for all downstream agents |
| **HERACLITUS** | Research | Flash | Thales | First-principles codebase analysis, nothing assumed static |
| **EUCLID** | Scope | Flash | Archimedes | Exact boundary definition, hostile to imprecision |
| **PLATO** | Plan / Retro / Agora | Pro | Pericles | Strategic blueprint (Plan), final synthesis (Retro), pivot handler (Agora) |
| **PYTHAGORAS** | Build | Pro | Ictinus | Code construction with proportion — zero bloat, zero placeholders |
| **DIOGENES** | QA | Pro | Cynic school | Adversarial binary gate — approved or blocked with specific line-level critique |
| **EPICURUS** | Retro | Flash | — | Satisfaction-focused final evaluation |

Agent personas are defined as system prompts in `agents.py`. They must stay in character and must not be neutralized into generic assistants.

---

## 4. State Management (`state.py`)

`AthenaeState` (Pydantic) is the single source of truth through the entire pipeline:

```python
session_id:      str             # 8-char hex, scopes all I/O
messages:        Sequence[BaseMessage]  # add_messages accumulator
current_stage:   Stage           # drives graph routing
stage_results:   Dict[str, Any]  # final output per completed stage
hashed_logs:     List[str]       # SHA256 chain via Codex
is_approved:     bool            # set only by Diogenes
pivot_requested: bool            # set by user, cleared by Agora node
qa_attempts:     int             # incremented per QA block, max=3
code_context:    str             # injected codebase snapshot
start_stage:     Optional[str]   # for resume runs — skip codex writes before this
output_dir:      Optional[str]   # target directory for file writes
output_files:    List[str]       # files written by Pythagoras
```

`Stage` enum values are exact strings (`"QA"`, `"Complexity"`, etc.) — do not `.capitalize()` them when writing to state files.

A `field_validator` on `current_stage` (mode `"before"`) coerces any string LangGraph restores from a checkpoint back into a proper `Stage` enum. It handles three forms: `"Build"` (by value), `"BUILD"` (by name), and `"Stage.BUILD"` (prefixed). This is necessary because LangGraph's msgpack deserializer does not automatically reconstruct custom `str, Enum` types registered outside its serializer, causing `.value` calls to raise `AttributeError` and stall the graph.

---

## 5. Graph Logic (`graph.py`)

**Entry point:** `Complexity`

**After every agent node:** `Codex_Commit` runs, writes to JSONL, updates `stage_results`.

**`transition_gate`** routes from `Codex_Commit` to next node:
- `pivot_requested=True` → Agora
- `Stage.QA` + `is_approved=False` + `qa_attempts < 3` → Build
- `Stage.QA` + (`is_approved=True` or `qa_attempts >= 3`) → Retro
- All others → sequential (Research → Scope → Plan → Build → QA → Retro → END)

**Resume logic:** `start_stage` field causes `codex_commit_node` to skip disk writes for stages before the resume point, avoiding duplicate Codex entries on re-runs.

**File writes:** `_write_build_files()` in `graph.py` parses Pythagoras output for `### \`filename\`` / ` ```code``` ` blocks and writes them to `output/{session_id}/`.

---

## 6. Agent Handoffs (`agents.py`)

Each agent receives a `SystemMessage` briefing constructed by `_build_handoff()`:
- All previous stage outputs from `stage_results`
- Full code context (from `code_context` field)
- Context trimming: only last 6 messages retained (`_trim_context`)

This ensures agents build on each other's work rather than starting from scratch.

**Retry logic:** `_invoke_with_retry()` wraps every LLM call — 3 attempts, backoff at 2s/4s/8s on rate-limit errors.

---

## 7. The Codex (`codex_handler.py`)

- Location: `logs/{session_id}/codex.jsonl` + `logs/{session_id}/meta.json`
- Each entry: `{hash, content: {stage, agent, output, is_approved, qa_attempts}}`
- Hash is SHA256 of the payload — forms a chain
- `rollback(target_hash)` replays Pydantic state to any point
- `load_for_resume(session_id)` extracts `stage_results` and `hashed_logs` for resume

---

## 8. Live View (`athenae_live.py`)

The live view polls `.athenae_state.json` every 500ms. State fields:

```json
{
  "active":     true,
  "stage":      "Build",
  "session_id": "abc12345",
  "speech":     "COMMENTARY text from state.py",
  "output":     "full agent output text"
}
```

**UI layout (left to right):**
- Left panel (300px): portrait, philosopher name, role, guiding quote
- Right panel: pipeline tracker (top) → active speaker output (middle, flexible) → Symposium Log (bottom, fixed 170px) → footer

**Symposium Log:** Each completed stage archives as a card — colored accent strip, philosopher icon + name + role, ✓ DONE badge, cleaned output excerpt. Cards accumulate as the session progresses.

**Per-philosopher colors** drive: pipeline highlight, portrait border glow, speaker label, log card accent strip.

| Stage | Philosopher | Accent Color |
|---|---|---|
| Complexity | Aristotle | `#D4AF37` gold |
| Research | Heraclitus | `#4A9EFF` blue |
| Scope | Euclid | `#00CED1` teal |
| Plan | Plato | `#A855F7` purple |
| Build | Pythagoras | `#50FA7B` green |
| QA | Diogenes | `#FF6B35` orange |
| Retro | Epicurus | `#E85D75` rose |

**Visual effects:** drifting starfield (140 dots, 50ms loop), CRT scanlines every 4px with `stipple="gray25"`, corner vignette, glitch flash on stage transition (6-step green flicker), blinking `█` cursor after stream completes.

**Completion screen:** When `active` flips to `false` in the state file, the live view shows a gold "Task finished. Closing in 5 seconds…" screen before auto-closing (`_show_finished()`). If a new session starts within that 5-second window the pending close is cancelled.

**Auto-start:** `main.py` and `mcp_server.py` both call `_ensure_live_view()` which launches `athenae_live.py` as a detached subprocess if not already running.

---

## 9. Developer Rules

**State purity:** All agent communication flows through `AthenaeState`. No side channels.

**QA gate is sacrosanct:** Only `get_diogenes()` in `agents.py` sets `is_approved`. The `transition_gate` in `graph.py` is the only routing logic.

**Stage enum:** `Stage` values are strings (`"QA"`, `"Complexity"`, etc.). Never call `.capitalize()` when reading them from state — `"QA".capitalize()` becomes `"Qa"` which breaks routing and live view display.

**Persona maintenance:** Agent system prompts must maintain Greek philosophical identity. Aristotle classifies, Diogenes is adversarial and cynical, Pythagoras is precise. Do not neutralize into generic assistants.

**Codex commit must run before next stage:** The `Codex_Commit` node between every agent ensures state is persisted before the next agent picks up. Never bypass it.

**Live view state file:** Written by `main.py` and `mcp_server.py` after each stage update. The `stage` field must use exact `Stage` enum values. Cleared to `{"active": false}` in the `finally` block.

---

## 10. Known Bugs Fixed

| Bug | File | Fix |
|---|---|---|
| `"QA".capitalize()` → `"Qa"` broke QA stage display and routing | `main.py`, `mcp_server.py` | Removed `.capitalize()` — use raw stage value |
| `fade_in` after-callbacks not cancelled on `hide()` — window reappeared after hiding | `athenae_live.py` | Track `_fade_job` ID, cancel in `hide()` |
| `_stream_job` not cancelled on `hide()` | `athenae_live.py` | Cancel in `hide()`, reset to `None` |
| `last_output` not reset on `hide()` — could suppress valid re-streams next session | `athenae_live.py` | Reset to `""` in `hide()` |
| Graph routing looped back to Research on every transition | `graph.py` | Replaced `Next_Stage` node with direct conditional edges |
| Pivot loop was infinite — `pivot_requested` never cleared | `agents.py` | Agora node sets `pivot_requested=False` |
| QA retry had no exit — Build→QA loop was infinite | `graph.py` | `qa_attempts` counter, `MAX_QA_ATTEMPTS=3` |
| No session isolation — all runs wrote to same JSONL | `codex_handler.py` | Session-scoped `logs/{session_id}/` directories |
| LangGraph checkpoint deserialization restored `current_stage` as a plain `str` instead of `Stage` enum — any `.value` call raised `AttributeError` and stalled the graph | `state.py`, `graph.py` | `field_validator` coerces strings back to `Stage`; `JsonPlusSerializer(allowed_msgpack_modules=[("state", "Stage")])` eliminates the warning at source |
| QA bash-tool path (`bash` calls but no `QAAssessment`) returned without `current_stage: Stage.QA` — `route_back_from_tools` saw `Stage.BUILD`, routed to `Codex_Commit`, committed a duplicate BUILD entry, and looped forever | `agents.py` | Added `"current_stage": Stage.QA` to that return dict |
| QA no-tool-calls path (hallucinated verdict) returned without `current_stage` or `qa_attempts` increment — `MAX_QA_ATTEMPTS` guard never fired, Build↔QA loop was infinite | `agents.py` | Added `"current_stage": Stage.QA` and `"qa_attempts": state.qa_attempts + 1` |
| `stage` variable used in `stage_durations.get(stage, 0)` but only assigned inside `if "current_stage" in node_output:` — `NameError` on any node emitting `stage_durations` without `current_stage` crashed the SSE generator | `main.py` (`event_stream` and `resume_stream`) | Initialize `stage = node_name` before the block as a safe fallback |
| Diogenes bash-tool loop was infinite when `force_verdict` fired but LLM ignored the stop instruction — the node kept returning bash `tool_calls`, `route_with_tools` sent them to `Tools`, and `route_back_from_tools` returned to QA indefinitely | `agents.py` | When `force_verdict=True` and no `QAAssessment` is found in `response.tool_calls`, emit a forced BLOCKED verdict immediately instead of routing back to `Tools` |
| Live view showed a black screen on task completion — `active=false` triggered `hide()` immediately, withdrawing the window with no feedback | `athenae_live.py` | Replace `hide()` call with `_show_finished()`: display "Task finished. Closing in 5 seconds…" in gold for 5 s, then auto-close; cancel the pending close if a new session starts within that window |

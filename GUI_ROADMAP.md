# GUI Roadmap: Athenae War Room

**Status of all visualization layers — desktop live view (shipped) and web UI (planned).**

---

## Layer 1: Desktop Live View (`athenae_live.py`) — SHIPPED

The live view is a tkinter desktop overlay that runs alongside the pipeline and shows the Symposium working in real time. It auto-starts when a task begins.

### What It Does

**Left panel (300px, fixed):**
- Philosopher portrait (220px wide, PNG from `assets/`)
- Name (Optima 17 bold, philosopher's accent color)
- Role (italic)
- Guiding quote (Baskerville, bottom-anchored)
- Portrait border glows in the philosopher's accent color when active

**Right panel (flexible):**

```
┌─────────────────────────────────────────────────────────────┐
│  COMPLEXITY → RESEARCH → SCOPE → PLAN → BUILD → QA → RETRO  │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ⚙️  PYTHAGORAS · THE BUILDER                                │
│                                                              │
│  Analyzing task structure...                                 │
│                                                              │
│  Building solution components:                               │
│  - Module A: data layer                                      │
│  - Module B: API interface                                   │
│  > Generating code files...█                                 │
│                                                              │
├─────────────────────────────────────────────────────────────┤
│  SYMPOSIUM LOG                                3 of 7        │
│  ▌ 🧐 ARISTOTLE  The Classifier            ✓  DONE          │
│    "I have classified this as HIGH complexity..."            │
│  ▌ 🔍 HERACLITUS  The Investigator         ✓  DONE          │
│    "Found 3 interconnected modules with a sync hazard..."    │
│  ▌ 📐 EUCLID  The Surveyor                 ✓  DONE          │
│    "Scope defined: auth.py lines 44-102, middleware.py..."   │
├─────────────────────────────────────────────────────────────┤
│  SESSION · abc12345          ● ACTIVE          ELAPSED 02:14 │
└─────────────────────────────────────────────────────────────┘
```

### Philosopher Accent Colors

| Stage | Philosopher | Color | Use |
|---|---|---|---|
| Complexity | Aristotle | `#D4AF37` gold | Pipeline highlight, portrait border, speaker label, log card |
| Research | Heraclitus | `#4A9EFF` blue | — |
| Scope | Euclid | `#00CED1` teal | — |
| Plan | Plato | `#A855F7` purple | — |
| Build | Pythagoras | `#50FA7B` green | — |
| QA | Diogenes | `#FF6B35` orange | — |
| Retro | Epicurus | `#E85D75` rose | — |

### Visual Effects

| Effect | Implementation | Detail |
|---|---|---|
| Starfield | Canvas with 140 oval items, 50ms `after` loop | Random colors from palette, 1-2px, upward drift |
| CRT scanlines | `create_line` every 4px, `stipple="gray25"` | Overlaid on stars |
| Vignette | `create_rectangle` at all 4 edges, `stipple="gray75/50/25"` | 3 depth layers |
| Glitch flash | 6-step fg color sequence on stage change, 55ms steps | Ends on correct green |
| Blinking cursor | `█` appended with tag, color toggles every 530ms | Cancelled on new stream |
| Fade in | Alpha `0.0→1.0` in steps of 0.1 every 30ms | Job tracked, cancelled on `hide()` |

### State File Protocol

`athenae_live.py` reads `.athenae_state.json` every 500ms:

```json
{ "active": true,  "stage": "Build", "session_id": "abc12345",
  "speech": "COMMENTARY text", "output": "full agent output" }
{ "active": false }
```

Written by `main.py` and `mcp_server.py` after each stage update. Cleared to `{"active": false}` in the `finally` block. **`stage` must be exact enum value — do not `.capitalize()` it.**

### Planned Enhancements (P1/P2)

- **QA retry visualization** — when Diogenes rejects, show a tension state between Diogenes and Pythagoras cards before Pythagoras reappears
- **Expandable log cards** — click to toggle full agent output inline
- **Stage duration on cards** — show elapsed time per stage
- **Token cost in footer** — running token usage from Gemini API response metadata
- **Minimize to menu bar** — `rumps`/`pyobjc` menu bar icon instead of full hide

---

## Layer 2: Web UI — The War Room (Planned, Phase 3)

Browser-based session viewer. No backend changes needed — consumes the existing SSE stream.

**Stack:** Next.js 15 (App Router) + Tailwind CSS + shadcn/ui

**One backend change required before building:** add CORS to `main.py`:

```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"], allow_headers=["*"])
```

### Design Principle

The user has exactly **3 interaction points**. Everything else is read-only observation.

| Interaction | When | How |
|---|---|---|
| Task input | Once, at the start | One text field |
| QA gate | Once per run (maybe) | Two buttons |
| Pivot bar | Anytime | Always-visible input |

### Screen Flow

**Launch (`/`)** → POST to `/symposium/stream` → redirect to `/session/[id]`

**War Room (`/session/[id]`)** — three fixed zones:

```
┌─────────────────────────────────────────────────────────┐
│  ATHENAE                            session: abc123 [■] │
├─────────────────────────────────────────────────────────┤
│  ZONE 1 — PIPELINE BAR                                  │
│  ✓ Research  ✓ Scope  ● Plan  ○ Build  ○ QA  ○ Retro   │
├─────────────────────────────────────────────────────────┤
│  ZONE 2 — AGENT FEED                                    │
│                                                         │
│  ┌─ ARISTOTLE · Research · done ✓ ──────────────────┐  │
│  │  "First principles: CRUD API with JWT auth..."   │  │
│  └───────────────────────────────────── [expand] ───┘  │
│                                                         │
│  ┌─ PLATO · Plan · thinking... ─────────────────────┐  │
│  │  "Phase 1: JWT middleware. Phase 2: user model..."│  │
│  │  █                                               │  │
│  └───────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────┤
│  ZONE 3 — PIVOT BAR                                     │
│  [ Redirect the Symposium...                     →  ]   │
└─────────────────────────────────────────────────────────┘
```

**QA Gate (inline)** — when Diogenes blocks:
```
│  ┌─ DIOGENES · QA · verdict ──────────────────────────┐  │
│  │  ✗  BUILD BLOCKED                                   │  │
│  │  • No input validation on POST /todos               │  │
│  │  • JWT expiry not handled in middleware             │  │
│  │  [ Send back to Pythagoras ]  [ Override & Ship ]   │  │
│  └─────────────────────────────────────────────────────┘  │
```

**Codex Sidebar** — slide-in from right, reads `GET /symposium/codex/{id}`:
```
  ● Retro     14:32    [↩]
  ● QA        14:28    [↩]
  ● Build     14:21    [↩]
  ● Agora     14:15    [↩]   ← pivot point
  ● Build     14:09    [↩]
```
Click `[↩]` → confirm → POST `/symposium/rollback` → new session forks.

### Project Structure

```
frontend/
├── app/
│   ├── page.tsx                  Launch screen
│   ├── sessions/page.tsx         Session history
│   └── session/[id]/
│       ├── page.tsx              War Room (live feed)
│       └── codex/page.tsx        Codex timeline + rollback
├── components/
│   ├── AgentCard.tsx             One agent's output, collapsed/expanded
│   ├── PipelineBar.tsx           Stage progress
│   ├── PivotBar.tsx              Always-visible redirect input
│   ├── QAGate.tsx                Approve / Override buttons
│   └── CodexSidebar.tsx          Time-travel panel
└── hooks/
    └── useSymposium.ts           SSE consumer + all state management
```

### SSE Consumer Pattern

`EventSource` only works with GET. Use `fetch` + `ReadableStream`:

```typescript
const res = await fetch("http://localhost:8765/symposium/stream", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ task, context }),
})
const reader = res.body!.getReader()
const decoder = new TextDecoder()

while (true) {
  const { done, value } = await reader.read()
  if (done) break
  for (const line of decoder.decode(value).split("\n")) {
    if (!line.startsWith("data:")) continue
    const event = JSON.parse(line.slice(5).trim())
    // dispatch to React state
  }
}
```

### SSE Event → UI Mapping

| Event | Action |
|---|---|
| `session_start` | Store session_id, begin feed |
| `stage_update` (any node) | Append AgentCard, mark previous done |
| `stage_update` (QA, `is_approved: false`) | Show QAGate with critique |
| `stage_update` (Agora) | Reset pipeline bar, insert pivot card |
| `complete` | Show completion state, enable Codex button |
| `error` | Show error banner, offer retry |

### Build Order

| Step | What | Depends on |
|---|---|---|
| 1 | CORS in `main.py` | nothing |
| 2 | `useSymposium` hook | backend running |
| 3 | Launch screen `/` | hook |
| 4 | `PipelineBar` | events array |
| 5 | `AgentCard` | events array |
| 6 | War Room page | PipelineBar + AgentCard + hook — **working product at this step** |
| 7 | `PivotBar` | hook's `run()` |
| 8 | `QAGate` | events array |
| 9 | `CodexSidebar` | `/symposium/codex/{id}` |
| 10 | Sessions list | `/symposium/sessions` |

---

## Layer 3: VS Code Extension (Phase 4, Future)

- Side panel mirrors the War Room agent feed
- Pythagoras ghost-writes code directly into open files
- Diogenes diff view: proposed changes before accepting
- Agora pivot via Command Palette (`Cmd+Shift+P → Athenae: Pivot`)
- Inline complexity indicator in status bar while pipeline runs

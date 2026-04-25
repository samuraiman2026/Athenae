# GUI Implementation Guide: Athenae War Room

**Everything needed to move from the CLI backend to the full visual experience.**

---

## Design Principle

The user has exactly **3 interaction points**. Everything else is read-only observation.

| Interaction | When | How |
|---|---|---|
| Task input | Once, at the start | One text box |
| QA gate | Once per run (maybe) | Two buttons |
| Pivot bar | Whenever instinct says redirect | Always-visible text input |

The UI should feel like a live terminal, not a dashboard. Agents appear as cards in a feed, stream their output in real time, and collapse when done. The user watches — and only touches the interface to redirect or approve.

---

## The One Backend Change

The frontend runs on port 3000, the API on 8765. Add CORS to `main.py` before building anything else:

```python
# main.py — add after app = FastAPI(...)
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## Tech Stack

**Next.js 15 (App Router) + Tailwind CSS + shadcn/ui**

| Tool | Role |
|---|---|
| Next.js 15 | File-based routing, React Server Components |
| Tailwind CSS | Styling via class names — no separate CSS files |
| shadcn/ui | Pre-built components (cards, buttons, sidebars) |

Scaffold:
```bash
npx create-next-app@latest frontend --typescript --tailwind --app
cd frontend
npx shadcn@latest init
```

Run alongside the backend:
```bash
# Terminal 1 — backend
uvicorn main:app --port 8765 --reload

# Terminal 2 — frontend
cd frontend && npm run dev
```

---

## Critical: The SSE Catch

The standard browser `EventSource` API **only works with GET requests**. The stream endpoint is POST. Use `fetch` + `ReadableStream` instead:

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
    if (line.startsWith("data:")) {
      const event = JSON.parse(line.slice(5).trim())
      // dispatch to React state
    }
  }
}
```

This pattern lives in the `useSymposium` hook. Components never call the API directly.

---

## Project Structure

```
Athenae/
├── athenae.py                   ← backend entry point (unchanged)
├── main.py                      ← FastAPI (add CORS)
├── ...
└── frontend/
    ├── app/
    │   ├── page.tsx             ← Screen 1: Launch
    │   ├── sessions/page.tsx    ← Session history list
    │   ├── session/[id]/
    │   │   ├── page.tsx         ← Screen 2: War Room (live feed)
    │   │   └── codex/page.tsx   ← Codex timeline + rollback
    │   └── layout.tsx
    ├── components/
    │   ├── AgentCard.tsx        ← one agent's output, collapsed/expanded
    │   ├── PipelineBar.tsx      ← stage progress indicator
    │   ├── PivotBar.tsx         ← always-visible redirect input
    │   ├── QAGate.tsx           ← approve / override buttons
    │   └── CodexSidebar.tsx     ← slide-in time-travel panel
    └── hooks/
        └── useSymposium.ts      ← SSE consumer + all state management
```

---

## The 5 Screens

### Screen 1 — Launch (`/`)

One field. One button. No distractions.

```
┌─────────────────────────────────────────────────────────┐
│                                                         │
│              A T H E N A E                              │
│         The Vibe Coder's War Room                       │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  What do you want to build?                     │   │
│  │                                                 │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  [Optional: extra context...]                           │
│                                                         │
│              [ Run the Symposium → ]                    │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

On submit: POST to `/symposium/stream`, receive `session_id` from `session_start` event, redirect to `/session/[id]`.

---

### Screen 2 — The War Room (`/session/[id]`)

Three fixed zones. The agent feed builds downward — each agent appears when it activates, streams its output, then collapses when done.

```
┌─────────────────────────────────────────────────────────┐
│  ATHENAE                            session: abc123 [■] │
├─────────────────────────────────────────────────────────┤
│  ZONE 1 — PIPELINE BAR                                  │
│  ✓ Research  ✓ Scope  ● Plan  ○ Build  ○ QA  ○ Retro   │
│              done     live    waiting                    │
├─────────────────────────────────────────────────────────┤
│  ZONE 2 — AGENT FEED                                    │
│                                                         │
│  ┌─ ARISTOTLE · Research · done ✓ ───────────────────┐  │
│  │  "First principles: this is a CRUD API with JWT   │  │
│  │  auth. The core complexity is token refresh..."   │  │
│  └───────────────────────────────────── [expand]  ───┘  │
│                                                         │
│  ┌─ EUCLID · Scope · done ✓ ─────────────────────────┐  │
│  │  "Three modules: auth, todos, users. Clean graph." │  │
│  └───────────────────────────────────── [expand]  ───┘  │
│                                                         │
│  ┌─ PLATO · Plan · thinking... ──────────────────────┐  │
│  │  "Phase 1: JWT middleware. Phase 2: user model..." │  │
│  │  █ (streaming)                                    │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
├─────────────────────────────────────────────────────────┤
│  ZONE 3 — PIVOT BAR                                     │
│  [ Redirect the Symposium...                     →  ]   │
└─────────────────────────────────────────────────────────┘
```

**Behaviors:**
- Completed agents collapse to 2 lines, `[expand]` to read full output
- Active agent is always expanded at the bottom, text streaming live
- Pipeline bar marks stages done/active/waiting
- Pivot bar is always visible — typing sends a new POST with `pivot_msg`

---

### Screen 3 — QA Gate (inline, within Screen 2)

When Diogenes runs and blocks, the feed pauses and shows:

```
│  ┌─ DIOGENES · QA · verdict ─────────────────────────┐  │
│  │                                                    │  │
│  │  ✗  BUILD BLOCKED                                  │  │
│  │                                                    │  │
│  │  • No input validation on POST /todos              │  │
│  │  • JWT expiry not handled in middleware            │  │
│  │  • Missing rate limiting                           │  │
│  │                                                    │  │
│  │  [ Send back to Archimedes ]  [ Override & Ship ]  │  │
│  └────────────────────────────────────────────────────┘  │
```

If approved: auto-advances, no user action needed.
After 3 failed QA cycles: shows warning banner, auto-advances to Retro.

---

### Screen 4 — Pivot In Action (inline, within Screen 2)

User types in the pivot bar. An Agora card appears immediately.

```
│  ┌─ PLATO · ⚡ Pivot · redirecting ──────────────────┐  │
│  │  Your redirect: "Make it GraphQL instead of REST" │  │
│  │                                                   │  │
│  │  "Reorganizing the phalanx. The schema-first      │  │
│  │  approach changes the Build phase..."  █          │  │
│  └───────────────────────────────────────────────────┘  │
```

Pipeline bar resets Build/QA/Retro to `○`. A new Archimedes card follows below.

---

### Screen 5 — Complete (inline, within Screen 2)

```
│  ┌─ PLATO · Retro · done ✓ ──────────────────────────┐  │
│  │  "Campaign complete. The API is production-ready. │  │
│  │  Three sprints, one pivot, two QA cycles. Ship."  │  │
│  └───────────────────────────────────────────────────┘  │
│                                                          │
│        [ New Campaign ]    [ View Codex Timeline ]       │
```

---

## The Codex Sidebar (`/session/[id]/codex`)

Slides in from the right when "View Codex Timeline" is clicked. Reads `GET /symposium/codex/{id}`.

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
          └─────────────────────────────┘
```

Click any `[↩]` → confirm dialog → POST to `/symposium/rollback` → new session forks from that state.

---

## How SSE Events Drive the UI

Every event from the stream maps directly to a state change:

| Event | What it does |
|---|---|
| `session_start` | Store `session_id`, begin rendering feed |
| `stage_update` (any node) | Append new `AgentCard` to feed, mark previous as done |
| `stage_update` (QA, `is_approved: false`) | Show `QAGate` component with critique |
| `stage_update` (Agora) | Reset pipeline bar stages, insert pivot card |
| `complete` | Show completion state, enable Codex button |
| `error` | Show error banner, offer retry |

---

## The `useSymposium` Hook

All SSE logic and state lives here. Components only read from it.

```typescript
// hooks/useSymposium.ts
export function useSymposium() {
  const [events, setEvents]       = useState<SymposiumEvent[]>([])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [status, setStatus]       = useState<"idle"|"running"|"complete"|"error">("idle")

  const run = useCallback(async (task: string, context = "", pivot = "") => {
    setStatus("running")
    setEvents([])

    const res = await fetch("http://localhost:8765/symposium/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task, context, pivot_msg: pivot || undefined }),
    })

    const reader = res.body!.getReader()
    const decoder = new TextDecoder()

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      for (const line of decoder.decode(value).split("\n")) {
        if (!line.startsWith("data:")) continue
        const event = JSON.parse(line.slice(5).trim()) as SymposiumEvent
        if (event.event === "session_start") setSessionId(event.session_id)
        if (event.event === "complete")      setStatus("complete")
        if (event.event === "error")         setStatus("error")
        setEvents(prev => [...prev, event])
      }
    }
  }, [])

  return { run, events, sessionId, status }
}
```

---

## Build Order

Build smallest-to-largest. Each step is runnable before the next begins.

| Step | Component/Page | Depends on |
|---|---|---|
| 1 | CORS in `main.py` | nothing |
| 2 | `useSymposium` hook | backend running |
| 3 | Launch screen (`/`) | hook |
| 4 | `PipelineBar` | events array |
| 5 | `AgentCard` | events array |
| 6 | War Room page | PipelineBar + AgentCard + hook |
| 7 | `PivotBar` | hook's `run()` |
| 8 | `QAGate` | events array |
| 9 | `CodexSidebar` | `/symposium/codex/{id}` endpoint |
| 10 | Sessions list (`/sessions`) | `/symposium/sessions` endpoint |

At step 6 you have a working War Room. Steps 7–10 are enhancements.

---

## Sessions List Page (`/sessions`)

The home screen after first use. Reads `GET /symposium/sessions`.

```
┌─────────────────────────────────────────────────────────┐
│  ATHENAE          Past Campaigns          [ + New ]     │
├─────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────┐   │
│  │  ✓  build a REST API for a todo app with auth   │   │
│  │     6 stages  ·  14:32  ·  abc123         [→]   │   │
│  └─────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────┐   │
│  │  ✓  add rate limiting to the existing API       │   │
│  │     4 stages  ·  13:10  ·  def456         [→]   │   │
│  └─────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────┐   │
│  │  ●  build a GraphQL schema for user profiles    │   │
│  │     running...              ghi789         [→]   │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

---

## Future Additions (Post-MVP GUI)

- **Monaco diff view** — Archimedes shows proposed file changes before accepting
- **Live file tree** — sidebar showing files Archimedes has written to `output/{session_id}/`
- **Agent avatars** — distinct visual identity per agent (colour + icon)
- **Keyboard shortcuts** — `Cmd+P` to pivot, `Esc` to stop
- **VS Code extension** — side panel mirrors the War Room, Archimedes ghost-writes into open files

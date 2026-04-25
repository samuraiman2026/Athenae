# GUI Roadmap: Visualizing the Athenae Symposium

This document outlines the strategic evolution of Athenae from a backend scaffold to a visual "War Room" for Vibe Coding.

## 1. Architectural Visions

### A. The "War Room" Dashboard (React + WebSockets)
*   **Concept:** A real-time command center where each agent (Plato, Aristotle, etc.) has a dedicated terminal card.
*   **Visuals:** Real-time streaming of agent "thoughts" via WebSockets, allowing the user to see the internal Socratic debate as it happens.

### B. The Flow-Based Canvas (React Flow)
*   **Concept:** A node-based visualization of the LangGraph state machine.
*   **Visuals:** Users can watch the "active node" pulse as it moves from Research to Build. Clicking a node opens the **Codex** history for that specific SDLC stage.

### C. The VS Code Extension (Native Integration)
*   **Concept:** The symposium lives directly in the IDE.
*   **Visuals:** A side-panel for the Agora (Pivot Channel) and the ability for Archimedes (The Builder) to "ghost write" code directly into open files.

---

## 2. Implementation Steps

### Phase 1: Real-Time Communication
*   **Action:** Upgrade `main.py` with WebSocket support.
*   **Goal:** Move away from "request-response" to a "live stream" of agent events.

### Phase 2: The Codex Visualizer (Time-Travel UI)
*   **Action:** Build a timeline component that reads `athenae_codex.jsonl`.
*   **Goal:** Create a "Time-Travel Slider" that allows the Vibe Coder to visually browse SHA256 hashes and restore the codebase to any previous state with one click.

### Phase 3: The Agora Interface
*   **Action:** Build a global interactive input for "Pivots."
*   **Goal:** Allow the user to interrupt the symposium at any time, instantly rerouting the graph back to Plato for reorganization.

### Phase 4: Live File Diff & Preview
*   **Action:** Integrate a Monaco Editor or Diff view.
*   **Goal:** Archimedes presents "Proposed Changes." The user does a "Vibe Check" and clicks a single button for Diogenes to finalize the gatekeeping.

---

## 3. Why a GUI Empowers the Vibe Coder

1.  **Reduced Cognitive Load:** Highlighting the current state in a graph eliminates the need to parse dense CLI logs.
2.  **Symposium Presence:** Giving agents avatars and distinct visual styles makes the collaborative nature of the framework tangible.
3.  **Visual Proofs:** Archimedes can render UI components in a live preview `iframe`, allowing for immediate visual feedback before code is committed.
4.  **Intuitive Rollbacks:** Reversing a bad architectural decision becomes as simple as clicking an earlier "state bubble" in the timeline.

---

## 4. Cost & Tooling Analysis (The "Free" Stack)

| Tool | Category | Cost Status |
| :--- | :--- | :--- |
| **FastAPI / Python** | Backend | **Free** (Open Source) |
| **LangGraph / LangChain** | Orchestration | **Free** (Open Source) |
| **React / Tailwind CSS** | Frontend | **Free** (Open Source) |
| **React Flow** | Visualization | **Free** (Personal/Small Biz) |
| **LangGraph Studio** | Debugging | **Free** (Beta/Local Dev) |
| **Gemini 1.5 Flash** | Intelligence | **Free Tier** (Up to 15 RPM) |
| **Ollama (Llama-3)** | Local AI | **Free** (Run on your own GPU) |

---

## 5. Strategic Recommendation
To maintain the "Vibe Coding" philosophy, the GUI should be built as a **React + Tailwind** web application hosted locally. This ensures zero latency and zero hosting costs while providing a professional, visually rich environment for conducting the Athenae Symposium.

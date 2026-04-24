# Athenae Stress Testing & Hardening Roadmap

This document outlines the lower-priority stress scenarios and the proposed architectural fixes for future versions of the Athenae SDLC Orchestrator.

## 4. Concurrent Resource Contention (Priority: Medium)
**Scenario:** Multiple simultaneous `/build` requests attempt to write to the same `athenae_logs/` directory or modify the same local workspace files.
*   **Proposed Fix:** 
    *   **Unique Workspaces:** Implement a `session_id` (UUID) for every request.
    *   **Directory Isolation:** Create `athenae_logs/{session_id}/` and `workspace/{session_id}/` dynamically.
    *   **Checkpointing:** Use LangGraph's `SqliteSaver` to ensure state persistence across process restarts, indexed by `session_id`.

## 5. API Rate Limiting & Backpressure (Priority: Medium)
**Scenario:** rapid-fire agent interactions trigger Google Cloud's `429 Too Many Requests` or long-running graphs timeout the FastAPI HTTP connection.
*   **Proposed Fix:**
    *   **Retry Logic:** Wrap LLM calls in `tenacity` decorators with exponential backoff.
    *   **Asynchronous Tasks:** Move graph execution from the FastAPI request handler to a background worker (e.g., `Celery`, `Redis Queue`, or FastAPI `BackgroundTasks`).
    *   **Status Polling:** Provide a GET `/status/{session_id}` endpoint for the client to poll for progress.

## 6. Hallucination Verification (Priority: Low)
**Scenario:** Agents claim to have performed actions (e.g., "I ran the tests and they passed") without actually executing tools, or they hallucinate the existence of local files.
*   **Proposed Fix:**
    *   **Tool-Grounded QA:** Diogenes should be given a `BashTool` or `FileSystemTool`.
    *   **Mandatory Artifacts:** The `AgentState` should require a `proof_artifact` (e.g., a file path or shell output) before the `Diogenes_Gate` allows a "QA APPROVED" status.
    *   **Cross-Verification:** Occasionally prompt a second agent to verify the existence of a file or the validity of a logic block produced by another agent.

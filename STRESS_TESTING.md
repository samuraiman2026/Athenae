# Athenae Stress Testing & Hardening Roadmap

Known failure scenarios, current mitigations, and proposed fixes.

---

## 1. LLM Rate Limiting (Priority: High — partially mitigated)

**Scenario:** Gemini 429 errors during rapid or long-running pipelines.

**Current mitigation:** `_invoke_with_retry()` in `agents.py` — 3 attempts with fixed 2s/4s/8s backoff on rate-limit errors.

**Proposed improvement:**
- Replace fixed backoff with `tenacity` exponential backoff + jitter
- Add per-session token budget tracking so high-volume runs can shed load to Flash earlier

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import google.api_core.exceptions

@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_exception_type(google.api_core.exceptions.ResourceExhausted),
)
def _invoke_safe(llm, messages):
    return llm.invoke(messages)
```

---

## 2. Server Crash Mid-Pipeline (Priority: High — unmitigated)

**Scenario:** FastAPI process dies mid-run. Session is lost entirely.

**Proposed fix:** LangGraph `SqliteSaver` checkpointing.

```python
from langgraph.checkpoint.sqlite import SqliteSaver

memory = SqliteSaver.from_conn_string("athenae_checkpoints.db")
app_graph = workflow.compile(checkpointer=memory)
```

With a `thread_id` set to `session_id`, any crash can be resumed by calling `astream()` with the same `thread_id`. This is a single-line change to `graph.py` compilation.

---

## 3. Concurrent Session Contention (Priority: Medium — partially mitigated)

**Scenario:** Multiple simultaneous runs conflict on shared resources.

**Current state:** Session IDs scope codex files (`logs/{session_id}/`). Output files scope to `output/{session_id}/`. The live view bottleneck is `.athenae_state.json` — it's a single file, so concurrent runs overwrite each other's live state.

**Proposed fix:**
- Multi-session live view: maintain a dict of active sessions in the state file or use a socket-based protocol
- Process-level locking on `.athenae_state.json` writes

---

## 4. Context Window Overflow (Priority: Medium — partially mitigated)

**Scenario:** Long sessions with many pivots accumulate messages that exceed model context limits.

**Current mitigation:** `_trim_context()` in `agents.py` — retains only the last 6 messages per agent call.

**Proposed improvement:**
- Track token count per message via `langchain_core` token counters
- Hard-trim at 80% of model context limit, not just a fixed message count
- Summarize trimmed history rather than discarding (hand to Plato for compression)

---

## 5. Hallucinated QA Approval (Priority: High — unmitigated)

**Scenario:** Diogenes approves code it cannot actually verify. Currently, all QA is reasoning-only — no tool execution.

**Proposed fix — Tool-Grounded QA:**
- Give Diogenes a `BashTool` to run test suites: `pytest`, `eslint`, `tsc --noEmit`
- Require a `proof_artifact` field in `QAOutput` before `is_approved=True` is accepted by `transition_gate`
- If no runnable tests exist, Diogenes must state this explicitly (not silently approve)

```python
class QAOutput(BaseModel):
    approved: bool
    issues: List[str]
    proof: str   # actual test runner output, or explicit "no tests exist"
```

---

## 6. Build Output Parsing Failures (Priority: Medium)

**Scenario:** Pythagoras produces output that doesn't match the `### \`filename\`` code block format, causing `_write_build_files()` to write nothing.

**Current behavior:** Silent failure — no files written, no error raised. The session completes with empty `output_files`.

**Proposed fix:**
- Log a warning when `_write_build_files()` returns an empty list after Build
- Add a fallback: if no named code blocks are found, write the entire output to `output/{session_id}/build_output.txt`
- Validate Pythagoras output format in `get_pythagoras()` system prompt more explicitly

---

## 7. Resume Correctness (Priority: Medium — partially mitigated)

**Scenario:** Resuming a session replays codex commits for skip-through stages, causing duplicate entries.

**Current mitigation:** `codex_commit_node` checks `start_stage` and skips disk writes for pass-through stages.

**Gap:** Only Build is a valid `start_stage` currently. If the user wants to resume from Plan or Scope, the skip logic applies but the entry point isn't supported in `main.py`.

**Proposed fix:** Expose `start_stage` as a parameter in `SymposiumRequest` and validate it against the codex to ensure prior stages have existing entries.

---

## 8. Live View State Corruption (Priority: Low — mitigated)

**Scenario:** `.athenae_state.json` is partially written when `athenae_live.py` polls, causing a JSON parse error.

**Current mitigation:** `update_loop()` wraps the file read in `try/except` and silently skips malformed reads.

**Proposed improvement:** Use atomic writes (write to `.athenae_state.tmp`, then `os.replace()`) to guarantee the live view never reads a partial file.

```python
import os, json, tempfile

def _write_state(path, data):
    dir_ = os.path.dirname(path)
    with tempfile.NamedTemporaryFile("w", dir=dir_, delete=False, suffix=".tmp") as f:
        json.dump(data, f)
        tmp = f.name
    os.replace(tmp, path)
```

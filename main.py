import json
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
from graph import app_graph
from state import Stage
from codex_handler import CodexHandler
from langchain_core.messages import HumanMessage, BaseMessage
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Athenae: The Vibe Coder's War Room")


class SymposiumRequest(BaseModel):
    task: str
    context:      Optional[str] = ""
    code_context: Optional[str] = ""
    session_id:   Optional[str] = None
    pivot_msg:    Optional[str] = None

class RollbackRequest(BaseModel):
    target_hash: str
    session_id:  str


def _serialize_message(msg: BaseMessage) -> dict:
    content = msg.content if isinstance(msg.content, str) else str(msg.content)
    return {"type": msg.__class__.__name__, "content": content}


# ─── endpoints ────────────────────────────────────────────────────────────────

@app.post("/symposium/stream")
async def stream_build(request: SymposiumRequest):
    """
    Runs the Athenae Symposium and streams stage events as SSE.

    Event types:
      session_start  — session_id confirmed, pipeline beginning
      stage_update   — one agent finished; includes node, stage, content
      complete       — pipeline finished successfully
      error          — unhandled exception
    """
    session_id = request.session_id or uuid4().hex[:8]

    codex = CodexHandler(session_id=session_id)
    codex.save_session_meta(task=request.task)

    task_msg = f"Task: {request.task}"
    if request.context:
        task_msg += f"\nContext: {request.context}"

    initial_state = {
        "session_id":     session_id,
        "messages":       [HumanMessage(content=task_msg)],
        "code_context":   request.code_context or "",
        "current_stage":  Stage.COMPLEXITY,
        "pivot_requested": bool(request.pivot_msg),
    }
    if request.pivot_msg:
        initial_state["messages"].append(
            HumanMessage(content=f"AGORA PIVOT: {request.pivot_msg}")
        )

    async def event_stream():
        yield f"data: {json.dumps({'event': 'session_start', 'session_id': session_id})}\n\n"
        try:
            async for chunk in app_graph.astream(
                initial_state,
                config={"recursion_limit": 50}
            ):
                for node_name, node_output in chunk.items():
                    if node_name == "Codex_Commit":
                        continue

                    event: dict = {
                        "event":      "stage_update",
                        "node":       node_name,
                        "session_id": session_id,
                    }
                    if "current_stage" in node_output:
                        event["stage"] = node_output["current_stage"]
                    if "messages" in node_output and node_output["messages"]:
                        event["content"] = _serialize_message(node_output["messages"][-1])
                    if "is_approved" in node_output:
                        event["is_approved"] = node_output["is_approved"]
                    if "qa_attempts" in node_output:
                        event["qa_attempts"] = node_output["qa_attempts"]

                    yield f"data: {json.dumps(event)}\n\n"

            yield f"data: {json.dumps({'event': 'complete', 'session_id': session_id})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'event': 'error', 'detail': str(e)})}\n\n"

        finally:
            codex.complete_session()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":    "no-cache",
            "X-Accel-Buffering": "no",
            "X-Session-ID":     session_id,
        }
    )


@app.get("/symposium/sessions")
async def list_sessions():
    """Lists all past sessions, newest first."""
    return CodexHandler.list_sessions()


@app.get("/symposium/codex/{session_id}")
async def get_codex(session_id: str):
    """Returns the full hashed stage history for a session, including agent output."""
    return CodexHandler(session_id=session_id).get_logs()


@app.post("/symposium/rollback")
async def rollback_state(request: RollbackRequest):
    """Restores the state snapshot at a given hash within a session."""
    codex = CodexHandler(session_id=request.session_id)
    previous_state = codex.rollback(request.target_hash)
    if not previous_state:
        raise HTTPException(status_code=404, detail="Hash not found in this session's codex.")
    return {"status": "Recovered", "restored_state": previous_state}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

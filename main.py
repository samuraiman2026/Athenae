import json
import logging
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
from graph import app_graph
from state import Stage, COMMENTARY
from codex_handler import CodexHandler
import os
from langchain_core.messages import HumanMessage, BaseMessage
from dotenv import load_dotenv
import subprocess
import sys

load_dotenv()

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s %(name)-20s %(levelname)-8s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Athenae: The Vibe Coder's War Room")


def _ensure_live_view():
    """Starts athenae_live.py if it is not already running."""
    try:
        # Simple check for the process name
        output = subprocess.check_output(["pgrep", "-f", "athenae_live.py"]).decode()
        if output.strip():
            return # Already running
    except subprocess.CalledProcessError:
        pass # Not running

    # Start it in the background
    live_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "athenae_live.py")
    if os.path.exists(live_script):
        subprocess.Popen([sys.executable, live_script], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL,
                         start_new_session=True)


class SymposiumRequest(BaseModel):
    task:              str
    context:           Optional[str] = ""
    code_context:      Optional[str] = ""
    session_id:        Optional[str] = None
    pivot_msg:         Optional[str] = None
    resume_session_id: Optional[str] = None
    output_dir:        Optional[str] = None

class RollbackRequest(BaseModel):
    target_hash: str
    session_id:  str


def _serialize_message(msg: BaseMessage) -> dict:
    content = msg.content
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        # Gemini returns list-of-blocks; extract text only, discard extras/signature fields
        text = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
    else:
        text = str(content)
    return {"type": msg.__class__.__name__, "content": text}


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
    _ensure_live_view()

    # ── resume: load previous session's stage outputs ──
    resume_stage_results: dict = {}
    resume_hashed_logs:   list = []
    start_stage: Optional[str] = None

    if request.resume_session_id:
        resume_data = CodexHandler.load_for_resume(request.resume_session_id)
        if not resume_data:
            async def _bad_resume():
                yield f"data: {json.dumps({'event': 'error', 'detail': f'Session {request.resume_session_id} not found or has no stages.'})}\n\n"
            return StreamingResponse(_bad_resume(), media_type="text/event-stream")
        resume_stage_results = resume_data["stage_results"]
        resume_hashed_logs   = resume_data["hashed_logs"]
        start_stage          = "Build"
        logger.info("Resuming from session %s → starting at Build", request.resume_session_id)

    codex = CodexHandler(session_id=session_id)
    codex.save_session_meta(task=request.task)

    task_msg = f"Task: {request.task}"
    if request.context:
        task_msg += f"\nContext: {request.context}"

    initial_state = {
        "session_id":      session_id,
        "messages":        [HumanMessage(content=task_msg)],
        "code_context":    request.code_context or "",
        "current_stage":   Stage.COMPLEXITY,
        "pivot_requested": bool(request.pivot_msg),
        "stage_results":   resume_stage_results,
        "hashed_logs":     resume_hashed_logs,
        "start_stage":     start_stage,
        "output_dir":      request.output_dir,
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
                        written = node_output.get("output_files", [])
                        prev    = node_output.get("stage_results", {})
                        if written:
                            out_dir = request.output_dir or f"output/{session_id}"
                            yield f"data: {json.dumps({'event': 'files_written', 'session_id': session_id, 'output_dir': out_dir, 'files': written})}\n\n"
                        continue

                    event: dict = {
                        "event":      "stage_update",
                        "node":       node_name,
                        "session_id": session_id,
                    }
                    if "current_stage" in node_output:
                        stage_raw = node_output["current_stage"]
                        stage = stage_raw.split('.')[-1].capitalize() if '.' in stage_raw else stage_raw.capitalize()
                        event["stage"] = stage_raw

                        # Update .athenae_state.json for Live view
                        try:
                            last_msg = node_output.get("messages", [])[-1] if node_output.get("messages") else None
                            output_text = ""
                            if last_msg:
                                content = last_msg.content
                                if isinstance(content, str):
                                    output_text = content
                                elif isinstance(content, list):
                                    output_text = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
                                else:
                                    output_text = str(content)

                            state_file = os.path.join(os.path.dirname(__file__), ".athenae_state.json")
                            with open(state_file, "w") as f:
                                json.dump({
                                    "stage": stage, 
                                    "session_id": session_id, 
                                    "active": True,
                                    "speech": COMMENTARY.get(stage, "The Symposium is in session..."),
                                    "output": output_text
                                }, f)
                        except Exception as e:
                            logger.error("Failed to update .athenae_state.json: %s", e)
                    if "messages" in node_output and node_output["messages"]:
                        event["content"] = _serialize_message(node_output["messages"][-1])
                    if "is_approved" in node_output:
                        event["is_approved"] = node_output["is_approved"]
                    if "qa_attempts" in node_output:
                        event["qa_attempts"] = node_output["qa_attempts"]

                    yield f"data: {json.dumps(event)}\n\n"

            yield f"data: {json.dumps({'event': 'complete', 'session_id': session_id})}\n\n"

        except Exception as e:
            logger.exception("Pipeline error in session %s", session_id)
            yield f"data: {json.dumps({'event': 'error', 'session_id': session_id, 'error_type': type(e).__name__, 'detail': str(e)})}\n\n"

        finally:
            # Clear state for Live view
            try:
                state_file = os.path.join(os.path.dirname(__file__), ".athenae_state.json")
                with open(state_file, "w") as f:
                    json.dump({"active": False}, f)
            except:
                pass

            try:
                codex.complete_session()
            except Exception as e:
                logger.error("Failed to finalize session %s: %s", session_id, e)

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

import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from graph import app_graph
from state import Stage, AthenaeState
from codex_handler import CodexHandler
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Athenae: State-Gated Vibe Framework")
codex = CodexHandler()

class SymposiumRequest(BaseModel):
    task: str
    context: Optional[str] = ""
    pivot_msg: Optional[str] = None

class RollbackRequest(BaseModel):
    target_hash: str

@app.post("/symposium/build")
async def build_task(request: SymposiumRequest):
    """Triggers the Athenae Symposium for a new SDLC campaign."""
    initial_state = {
        "messages": [HumanMessage(content=f"Task: {request.task}\nContext: {request.context}")],
        "current_stage": Stage.RESEARCH,
        "pivot_requested": True if request.pivot_msg else False
    }
    
    if request.pivot_msg:
        initial_state["messages"].append(HumanMessage(content=f"AGORA PIVOT: {request.pivot_msg}"))

    try:
        final_state = app_graph.invoke(initial_state)
        return {
            "status": "Success",
            "final_stage": final_state["current_stage"],
            "hashed_history": final_state["hashed_logs"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/symposium/rollback")
async def rollback_state(request: RollbackRequest):
    """Time-Travel Recovery: Restores the state to a specific hash."""
    previous_state = codex.rollback(request.target_hash)
    if not previous_state:
        raise HTTPException(status_code=404, detail="Hash not found in codex.")
        
    return {
        "status": "Recovered",
        "restored_state": previous_state
    }

@app.get("/symposium/codex")
async def get_codex():
    """Retrieves all cumulative project memory logs."""
    return codex.get_logs()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

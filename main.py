import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from graph import app_graph
from state import Stage
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Athenae SDLC Orchestrator")

class BuildRequest(BaseModel):
    task: str
    context: Optional[str] = ""

class BuildResponse(BaseModel):
    status: str
    final_stage: str
    history_summary: List[str]

@app.post("/build", response_model=BuildResponse)
async def start_build(request: BuildRequest):
    if not os.getenv("GOOGLE_API_KEY"):
        raise HTTPException(status_code=500, detail="GOOGLE_API_KEY not set")

    initial_state = {
        "messages": [HumanMessage(content=f"Task: {request.task}\nContext: {request.context}")],
        "current_stage": Stage.RESEARCH,
        "qa_approved": False
    }

    try:
        # Execute the Athenae LangGraph workflow
        final_state = app_graph.invoke(initial_state)
        
        summary = [msg.content[:100] + "..." for msg in final_state["messages"]]
        
        return BuildResponse(
            status="Complete",
            final_stage=final_state["current_stage"],
            history_summary=summary
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

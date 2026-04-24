from enum import Enum
from typing import List, Dict, Any, Annotated, Sequence, Optional
from pydantic import BaseModel, Field
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class Stage(str, Enum):
    RESEARCH = "Research"
    SCOPE = "Scope"
    PLAN = "Plan"
    BUILD = "Build"
    QA = "QA"
    RETRO = "Retro"
    ESCALATION = "Escalation"

class AgentState(BaseModel):
    messages: Annotated[Sequence[BaseMessage], add_messages] = Field(default_factory=list)
    current_stage: Stage = Field(default=Stage.RESEARCH)
    stage_results: Dict[str, Any] = Field(default_factory=dict)
    hashed_logs: List[str] = Field(default_factory=list)
    
    # Priority 1 & 3: Loop & Gate management
    qa_approved: bool = Field(default=False)
    rejection_reasons: List[str] = Field(default_factory=list)
    loop_count: int = Field(default=0)
    max_loops: int = Field(default=3)
    
    # Priority 2: Context management
    history_summary: Optional[str] = Field(default="")

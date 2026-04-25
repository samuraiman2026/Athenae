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
    AGORA = "Agora"  # Pivot channel

class AthenaeState(BaseModel):
    messages: Annotated[Sequence[BaseMessage], add_messages] = Field(default_factory=list)
    current_stage: Stage = Field(default=Stage.RESEARCH)
    stage_results: Dict[str, Any] = Field(default_factory=dict)
    hashed_logs: List[str] = Field(default_factory=list)
    is_approved: bool = Field(default=False)
    pivot_requested: bool = Field(default=False)
    rollback_index: Optional[int] = None

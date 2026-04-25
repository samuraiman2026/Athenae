from enum import Enum
from uuid import uuid4
from typing import List, Dict, Any, Annotated, Sequence, Optional
from pydantic import BaseModel, Field
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

MAX_QA_ATTEMPTS = 3

class Stage(str, Enum):
    COMPLEXITY = "Complexity"
    RESEARCH = "Research"
    SCOPE = "Scope"
    PLAN = "Plan"
    BUILD = "Build"
    QA = "QA"
    RETRO = "Retro"
    AGORA = "Agora"

class AthenaeState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid4().hex[:8])
    messages: Annotated[Sequence[BaseMessage], add_messages] = Field(default_factory=list)
    current_stage: Stage = Field(default=Stage.COMPLEXITY)
    stage_results: Dict[str, Any] = Field(default_factory=dict)
    hashed_logs: List[str] = Field(default_factory=list)
    is_approved: bool = Field(default=False)
    pivot_requested: bool = Field(default=False)
    qa_attempts: int = Field(default=0)
    code_context: str = Field(default="")
    start_stage: Optional[str] = Field(default=None)
    output_dir: Optional[str] = Field(default=None)
    output_files: List[str] = Field(default_factory=list)

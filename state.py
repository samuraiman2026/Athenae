from enum import Enum
from uuid import uuid4
from typing import List, Dict, Any, Annotated, Sequence, Optional
from pydantic import BaseModel, Field, field_validator
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

MAX_QA_ATTEMPTS = 3

class Stage(str, Enum):
    COMPLEXITY = "Complexity"
    RESEARCH   = "Research"
    SCOPE      = "Scope"
    PLAN       = "Plan"
    BUILD      = "Build"
    QA         = "QA"
    RETRO      = "Retro"
    AGORA      = "Agora"


class AthenaeState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid4().hex[:8])
    messages: Annotated[Sequence[BaseMessage], add_messages] = Field(default_factory=list)
    current_stage: Stage = Field(default=Stage.COMPLEXITY)

    @field_validator("current_stage", mode="before")
    @classmethod
    def coerce_stage(cls, v):
        if isinstance(v, Stage):
            return v
        if isinstance(v, str):
            # Strip "Stage." prefix if present (e.g. "Stage.BUILD" → "BUILD")
            val = v.split(".")[-1] if "." in v else v
            # Try by value first ("Build"), then by name ("BUILD")
            try:
                return Stage(val)
            except ValueError:
                return Stage[val]
        return v
    stage_results: Dict[str, Any] = Field(default_factory=dict)
    hashed_logs: List[str] = Field(default_factory=list)
    is_approved: bool = Field(default=False)
    pivot_requested: bool = Field(default=False)
    qa_attempts: int = Field(default=0)
    code_context: str = Field(default="")
    start_stage: Optional[str] = Field(default=None)
    output_dir: Optional[str] = Field(default=None)
    output_files: List[str] = Field(default_factory=list)
    stage_durations: Dict[str, float] = Field(default_factory=dict)
    interactive: bool = Field(default=False)
    token_usage: Dict[str, int] = Field(default_factory=lambda: {"input": 0, "output": 0})
    model_override: Optional[str] = Field(default="auto")

COMMENTARY = {
    "Complexity": "Aristotle: I am categorizing the essence of this task to determine its logical weight.",
    "Research":   "Heraclitus: You cannot step into the same river twice — I am mapping the current flow of the code.",
    "Scope":      "Euclid: There is no royal road to geometry — I am drawing the exact boundaries of what must change.",
    "Plan":       "Plato: I am drafting the Ideal Form for your software architecture.",
    "Build":      "Pythagoras: Number is the ruler of forms and ideas — I am constructing your code.",
    "QA":         "Diogenes: I am looking for an honest man — and honest code. Show me what you've built.",
    "Retro":      "Epicurus: I am evaluating the final outcome to ensure it brings satisfaction.",
}

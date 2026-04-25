from typing import Literal
from langgraph.graph import StateGraph, END
from state import AthenaeState, Stage
from agents import SymposiumFactory
from codex_handler import CodexHandler
from langchain_core.messages import HumanMessage

factory = SymposiumFactory()
codex = CodexHandler()

def codex_commit_node(state: AthenaeState):
    """Saves the current state to the JSONL codex."""
    # Convert state to dict for storage, avoiding non-serializable objects
    serializable_state = {
        "current_stage": state.current_stage,
        "is_approved": state.is_approved,
        "pivot_requested": state.pivot_requested
    }
    entry_hash = codex.commit(state.current_stage.value, serializable_state)
    return {"hashed_logs": state.hashed_logs + [entry_hash]}

def transition_gate(state: AthenaeState) -> str:
    """Strict gatekeeping logic for the transition from Build to Retro."""
    if state.pivot_requested:
        return "Agora"
    
    if state.current_stage == Stage.QA:
        if state.is_approved:
            return "Retro"
        else:
            return "Build" # Send back to Archimedes
            
    # Sequential default flow for simplicity in this scaffold
    stages = {
        Stage.RESEARCH: "Scope",
        Stage.SCOPE: "Plan",
        Stage.PLAN: "Build",
        Stage.BUILD: "QA",
        Stage.QA: "Retro",
        Stage.RETRO: END
    }
    return stages.get(state.current_stage, END)

def update_stage(state: AthenaeState):
    """Advances the Stage enum."""
    stages = list(Stage)
    try:
        current_idx = stages.index(state.current_stage)
        next_stage = stages[current_idx + 1] if current_idx + 1 < len(stages) else Stage.RETRO
    except ValueError:
        next_stage = Stage.RESEARCH
        
    return {
        "current_stage": next_stage,
        "is_approved": False # Reset gate
    }

# Build the Graph
workflow = StateGraph(AthenaeState)

# Add Agent Nodes
workflow.add_node("Research", factory.get_aristotle())
workflow.add_node("Scope", factory.get_euclid())
workflow.add_node("Plan", factory.get_plato())
workflow.add_node("Build", factory.get_archimedes())
workflow.add_node("QA", factory.get_diogenes())
workflow.add_node("Retro", factory.get_plato())
workflow.add_node("Agora", factory.get_plato()) # Pivot Handler

# Utility Nodes
workflow.add_node("Codex_Commit", codex_commit_node)
workflow.add_node("Next_Stage", update_stage)

# Define Flow
workflow.set_entry_point("Research")

# Transitions
workflow.add_edge("Research", "Codex_Commit")
workflow.add_edge("Scope", "Codex_Commit")
workflow.add_edge("Plan", "Codex_Commit")
workflow.add_edge("Build", "Codex_Commit")
workflow.add_edge("QA", "Codex_Commit")
workflow.add_edge("Retro", "Codex_Commit")
workflow.add_edge("Agora", "Codex_Commit")

workflow.add_conditional_edges(
    "Codex_Commit",
    transition_gate,
    {
        "Scope": "Next_Stage",
        "Plan": "Next_Stage",
        "Build": "Next_Stage",
        "QA": "Next_Stage",
        "Retro": "Next_Stage",
        "Agora": "Agora",
        END: END
    }
)

workflow.add_edge("Next_Stage", "Research") # This will be routed by stage check internally

# Simplified routing for the Next_Stage utility
def route_to_agent(state: AthenaeState):
    mapping = {
        Stage.SCOPE: "Scope",
        Stage.PLAN: "Plan",
        Stage.BUILD: "Build",
        Stage.QA: "QA",
        Stage.RETRO: "Retro"
    }
    return mapping.get(state.current_stage, "Research")

# In a full implementation, Next_Stage would have conditional edges 
# pointing to the correct agent node based on state.current_stage

app_graph = workflow.compile()

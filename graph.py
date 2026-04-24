from typing import Literal
from langgraph.graph import StateGraph, END
from state import AgentState, Stage
from agents import AgentFactory
from memory import LocalMemory
from langchain_core.messages import HumanMessage

factory = AgentFactory()
memory = LocalMemory()

def route_qa_result(state: AgentState) -> str:
    """Priority 1: Loop Gating Logic."""
    if state.qa_approved:
        if state.current_stage == Stage.RETRO: return END
        return "Transition"
    
    # Priority 1: Check loop count
    if state.loop_count >= state.max_loops:
        return "Escalation"
    
    # Otherwise, loop back to the agent responsible for the current stage
    mapping = {
        Stage.RESEARCH: "Researcher",
        Stage.SCOPE: "Scope",
        Stage.PLAN: "Plan",
        Stage.BUILD: "Build",
        Stage.QA: "QA_Stage"
    }
    return mapping.get(state.current_stage, "Researcher")

def increment_loop(state: AgentState):
    """Increments loop counter on rejection."""
    return {"loop_count": state.loop_count + 1}

def transition_node(state: AgentState):
    """Resets loop counter and advances stage."""
    stages = list(Stage)
    current_index = stages.index(state.current_stage)
    new_stage = stages[current_index + 1] if current_index + 1 < len(stages) else state.current_stage
    return {
        "current_stage": new_stage,
        "qa_approved": False,
        "loop_count": 0, # Reset counter for next stage
        "messages": [HumanMessage(content=f"--- Stage Advanced to {new_stage.value} ---")]
    }

def route_transition(state: AgentState) -> str:
    # Priority 2: Always prune history before a major transition to save tokens
    return "History_Pruner"

def after_pruning(state: AgentState) -> str:
    mapping = {
        Stage.SCOPE: "Scope",
        Stage.PLAN: "Plan",
        Stage.BUILD: "Build",
        Stage.QA: "QA_Stage",
        Stage.RETRO: "Retro",
        Stage.ESCALATION: "Escalation"
    }
    return mapping.get(state.current_stage, END)

workflow = StateGraph(AgentState)

# Nodes
workflow.add_node("Researcher", factory.get_researcher())
workflow.add_node("Scope", factory.get_codebase_expert())
workflow.add_node("Plan", factory.get_orchestrator())
workflow.add_node("Build", factory.get_builder())
workflow.add_node("QA_Stage", factory.get_qa_agent())
workflow.add_node("Retro", factory.get_orchestrator())
workflow.add_node("Escalation", factory.get_orchestrator())
workflow.add_node("Diogenes_Gate", factory.get_qa_agent())
workflow.add_node("History_Pruner", factory.get_history_pruner())
workflow.add_node("Transition", transition_node)
workflow.add_node("Inc_Loop", increment_loop)

# Flow
workflow.set_entry_point("Researcher")

# Gating edges
for node in ["Researcher", "Scope", "Plan", "Build", "QA_Stage", "Retro", "Escalation"]:
    workflow.add_edge(node, "Diogenes_Gate")

workflow.add_conditional_edges(
    "Diogenes_Gate",
    route_qa_result,
    {
        "Transition": "Transition",
        "Escalation": "Escalation",
        "Researcher": "Inc_Loop",
        "Scope": "Inc_Loop",
        "Plan": "Inc_Loop",
        "Build": "Inc_Loop",
        "QA_Stage": "Inc_Loop",
        END: END
    }
)

# After incrementing loop, go back to pruning then back to the agent
workflow.add_edge("Inc_Loop", "History_Pruner")

workflow.add_edge("Transition", "History_Pruner")

workflow.add_conditional_edges("History_Pruner", after_pruning)

app_graph = workflow.compile()

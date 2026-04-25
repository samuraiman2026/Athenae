import os
from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, END
from state import AthenaeState, Stage, MAX_QA_ATTEMPTS
from agents import SymposiumFactory
from codex_handler import CodexHandler

# Read models from env or use defaults
FLASH_MODEL = os.getenv("ATHENAE_FLASH_MODEL", "gemini-flash-latest")
PRO_MODEL   = os.getenv("ATHENAE_PRO_MODEL",   "gemini-pro-latest")

factory = SymposiumFactory(flash_model=FLASH_MODEL, pro_model=PRO_MODEL)


def _extract_last_output(state: AthenaeState) -> str:
    """Pulls the text content from the most recent message in state."""
    msgs = list(state.messages)
    if not msgs:
        return ""
    content = msgs[-1].content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content)


def codex_commit_node(state: AthenaeState):
    """Commits current stage output to the session codex and updates stage_results."""
    last_output = _extract_last_output(state)

    codex = CodexHandler(session_id=state.session_id)
    entry_hash = codex.commit(state.current_stage.value, {
        "current_stage":  state.current_stage,
        "agent":          _STAGE_AGENTS.get(state.current_stage.value, ""),
        "output":         last_output,
        "is_approved":    state.is_approved,
        "qa_attempts":    state.qa_attempts,
    })

    return {
        "hashed_logs":   state.hashed_logs + [entry_hash],
        "stage_results": {**state.stage_results, state.current_stage.value: last_output},
    }


_STAGE_AGENTS = {
    "Complexity": "PLATO",
    "Research": "ARISTOTLE",
    "Scope":    "EUCLID",
    "Plan":     "PLATO",
    "Build":    "ARCHIMEDES",
    "QA":     "DIOGENES",
    "Retro":    "PLATO",
    "Agora":    "PLATO",
}


def transition_gate(state: AthenaeState) -> str:
    """Routes to the next agent node after each Codex commit."""
    if state.pivot_requested:
        return "Agora"

    if state.current_stage == Stage.QA:
        if state.is_approved or state.qa_attempts >= MAX_QA_ATTEMPTS:
            return "Retro"
        return "Build"

    route = {
        Stage.COMPLEXITY: "Research",
        Stage.RESEARCH: "Scope",
        Stage.SCOPE:    "Plan",
        Stage.PLAN:     "Build",
        Stage.BUILD:    "QA",
        Stage.RETRO:    END,
        Stage.AGORA:    "Build",
    }
    return route.get(state.current_stage, END)


# ─── build the graph ──────────────────────────────────────────────────────────

workflow = StateGraph(AthenaeState)

workflow.add_node("Complexity",   factory.get_complexity_analyzer())
workflow.add_node("Research",     factory.get_aristotle())
workflow.add_node("Scope",        factory.get_euclid())
workflow.add_node("Plan",         factory.get_plato(Stage.PLAN))
workflow.add_node("Build",        factory.get_archimedes())
workflow.add_node("QA",           factory.get_diogenes())
workflow.add_node("Retro",        factory.get_plato(Stage.RETRO))
workflow.add_node("Agora",        factory.get_agora_pivot())
workflow.add_node("Codex_Commit", codex_commit_node)

workflow.set_entry_point("Complexity")

for node in ["Complexity", "Research", "Scope", "Plan", "Build", "QA", "Retro", "Agora"]:
    workflow.add_edge(node, "Codex_Commit")

workflow.add_conditional_edges(
    "Codex_Commit",
    transition_gate,
    {
        "Research": "Research",
        "Scope":  "Scope",
        "Plan":   "Plan",
        "Build":  "Build",
        "QA":     "QA",
        "Retro":  "Retro",
        "Agora":  "Agora",
        END:      END,
    }
)

app_graph = workflow.compile()

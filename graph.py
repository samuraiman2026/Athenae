import os
import re
import logging
import time
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.prebuilt import ToolNode
from state import AthenaeState, Stage, MAX_QA_ATTEMPTS
from agents import SymposiumFactory, bash
from codex_handler import CodexHandler

logger = logging.getLogger(__name__)

# Read models from env or use defaults
FLASH_MODEL = os.getenv("ATHENAE_FLASH_MODEL", "gemini-flash-latest")
PRO_MODEL   = os.getenv("ATHENAE_PRO_MODEL",   "gemini-pro-latest")

factory = SymposiumFactory(flash_model=FLASH_MODEL, pro_model=PRO_MODEL)

tool_node = ToolNode(factory.tools)


def _extract_last_output(state: AthenaeState) -> str:
    """Pulls the text content from the most recent message in state."""
    msgs = list(state.messages)
    if not msgs:
        return ""
    content = msgs[-1].content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
    return str(content)


_STAGE_AGENTS = {
    "Complexity": "ARISTOTLE",
    "Research":   "HERACLITUS",
    "Scope":      "EUCLID",
    "Plan":       "PLATO",
    "Build":      "PYTHAGORAS",
    "QA":         "DIOGENES",
    "Retro":      "PLATO",
    "Agora":      "PLATO",
}


_RESUME_STAGE_ORDER = ["Complexity", "Research", "Scope", "Plan", "Build", "QA", "Retro"]

_CODE_BLOCK_RE = re.compile(
    r"###\s+`?([^`\n]+?)`?\s*\n```[^\n]*\n(.*?)```",
    re.DOTALL,
)


def _write_build_files(output: str, output_dir: str) -> list:
    """Parse Pythagoras' named code blocks and write them to output_dir."""
    written = []
    for path, content in _CODE_BLOCK_RE.findall(output):
        full = os.path.join(output_dir, path)
        dir_path = os.path.dirname(full)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        with open(full, "w") as f:
            f.write(content)
        written.append(path)
    return written


def codex_commit_node(state: AthenaeState):
    """Commits current stage output to the session codex and updates stage_results."""
    # Skip disk write for pass-through stages during resume — they already exist in the codex
    if state.start_stage:
        try:
            curr_idx  = _RESUME_STAGE_ORDER.index(state.current_stage.value)
            start_idx = _RESUME_STAGE_ORDER.index(state.start_stage)
            if curr_idx < start_idx:
                logger.debug("Resume: skipping codex commit for pass-through stage %s", state.current_stage.value)
                return {"hashed_logs": state.hashed_logs, "stage_results": state.stage_results, "output_files": state.output_files}
        except ValueError:
            pass

    last_output = _extract_last_output(state)

    codex = CodexHandler(session_id=state.session_id)
    try:
        entry_hash = codex.commit(state.current_stage.value, {
            "current_stage":  state.current_stage,
            "agent":          _STAGE_AGENTS.get(state.current_stage.value, ""),
            "output":         last_output,
            "is_approved":    state.is_approved,
            "qa_attempts":    state.qa_attempts,
        })
        logger.debug("Codex commit: stage=%s hash=%s...", state.current_stage.value, entry_hash[:8])
    except Exception as e:
        logger.error("Codex commit failed for stage %s: %s", state.current_stage.value, e)
        entry_hash = "commit-failed"

    new_output_files = list(state.output_files)
    if state.current_stage == Stage.BUILD and last_output:
        out_dir = state.output_dir or os.path.join("output", state.session_id)
        try:
            written = _write_build_files(last_output, out_dir)
            if written:
                new_output_files = new_output_files + written
                logger.info("Wrote %d file(s) to %s/", len(written), out_dir)
        except Exception as e:
            logger.error("File write failed after Build: %s", e)

    return {
        "hashed_logs":   state.hashed_logs + [entry_hash],
        "stage_results": {**state.stage_results, state.current_stage.value: last_output},
        "output_files":  new_output_files,
        "stage_durations": state.stage_durations,
    }


def human_gate_node(state: AthenaeState):
    """A simple passthrough node used as an interrupt point for human-in-the-loop feedback."""
    return {}


def transition_gate(state: AthenaeState) -> str:
    """Routes to the next agent node after each Codex commit."""
    if state.pivot_requested:
        logger.info("Pivot requested — redirecting to Agora")
        return "Agora"

    if state.current_stage == Stage.QA:
        if state.is_approved:
            logger.info("QA approved — advancing to Retro")
            return "Retro"
        if state.qa_attempts >= MAX_QA_ATTEMPTS:
            logger.warning("QA max attempts (%d) reached — forcing Retro", MAX_QA_ATTEMPTS)
            return "Retro"
        logger.info("QA blocked (attempt %d/%d) — retrying Build", state.qa_attempts, MAX_QA_ATTEMPTS)
        return "Build"

    route = {
        "Complexity": "Research",
        "Research":   "Scope",
        "Scope":      "Plan",
        "Plan":       "Build",
        "Build":      "QA",
        "Retro":      END,
        "Agora":      "Build",
    }
    
    curr_val = state.current_stage.value if hasattr(state.current_stage, "value") else str(state.current_stage)
    # Handle the case where it's already a string from deserialization
    if "." in curr_val: curr_val = curr_val.split(".")[-1]
    
    destination = route.get(curr_val, END)
    logger.debug("Transition: %s → %s", curr_val, destination)
    return destination


# ─── build the graph ──────────────────────────────────────────────────────────

def record_duration(node_func, stage_name):
    def wrapped(state: AthenaeState):
        start = time.time()
        result = node_func(state)
        duration = time.time() - start
        
        # Merge with existing durations
        new_durations = {**state.stage_durations, stage_name: duration}
        
        if isinstance(result, dict):
            result["stage_durations"] = new_durations
        return result
    return wrapped

workflow = StateGraph(AthenaeState)

workflow.add_node("Complexity",   record_duration(factory.get_complexity_analyzer(), "Complexity"))
workflow.add_node("Research",     record_duration(factory.get_heraclitus(), "Research"))
workflow.add_node("Scope",        record_duration(factory.get_euclid(), "Scope"))
workflow.add_node("Plan",         record_duration(factory.get_plato(Stage.PLAN), "Plan"))
workflow.add_node("Build",        record_duration(factory.get_pythagoras(), "Build"))
workflow.add_node("QA",           record_duration(factory.get_diogenes(), "QA"))
workflow.add_node("Retro",        record_duration(factory.get_plato(Stage.RETRO), "Retro"))
workflow.add_node("Agora",        record_duration(factory.get_agora_pivot(), "Agora"))
workflow.add_node("Codex_Commit", codex_commit_node)
workflow.add_node("Human_Gate",   human_gate_node)
workflow.add_node("Tools",        tool_node)

workflow.set_entry_point("Complexity")

for node in ["Complexity", "Research", "Scope", "Plan", "Build", "Agora"]:
    workflow.add_edge(node, "Codex_Commit")

# Agents need conditional routing to Tools or Codex_Commit
def route_with_tools(state: AthenaeState):
    if state.messages and hasattr(state.messages[-1], "tool_calls") and state.messages[-1].tool_calls:
        return "Tools"
    return "Codex_Commit"

def route_back_from_tools(state: AthenaeState):
    if state.current_stage == Stage.QA:
        return "QA"
    if state.current_stage == Stage.RETRO:
        return "Retro"
    return "Codex_Commit"

workflow.add_conditional_edges("QA",    route_with_tools)
workflow.add_conditional_edges("Retro", route_with_tools)
workflow.add_conditional_edges("Tools", route_back_from_tools)

workflow.add_edge("Codex_Commit", "Human_Gate")

workflow.add_conditional_edges(
    "Human_Gate",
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

# Checkpointing — register state.Stage so the msgpack deserializer doesn't warn
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
memory = MemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=[("state", "Stage")]))
app_graph = workflow.compile(checkpointer=memory, interrupt_before=["Human_Gate"])

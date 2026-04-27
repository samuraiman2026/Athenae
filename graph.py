import os
import re
import logging
from langgraph.graph import StateGraph, END
from state import AthenaeState, Stage, MAX_QA_ATTEMPTS
from agents import SymposiumFactory
from codex_handler import CodexHandler

logger = logging.getLogger(__name__)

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
    }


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
        Stage.COMPLEXITY: "Research",
        Stage.RESEARCH: "Scope",
        Stage.SCOPE:    "Plan",
        Stage.PLAN:     "Build",
        Stage.BUILD:    "QA",
        Stage.RETRO:    END,
        Stage.AGORA:    "Build",
    }
    destination = route.get(state.current_stage, END)
    logger.debug("Transition: %s → %s", state.current_stage.value, destination)
    return destination


# ─── build the graph ──────────────────────────────────────────────────────────

workflow = StateGraph(AthenaeState)

workflow.add_node("Complexity",   factory.get_complexity_analyzer())
workflow.add_node("Research",     factory.get_heraclitus())
workflow.add_node("Scope",        factory.get_euclid())
workflow.add_node("Plan",         factory.get_plato(Stage.PLAN))
workflow.add_node("Build",        factory.get_pythagoras())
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

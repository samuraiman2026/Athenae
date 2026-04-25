import os
import time
from typing import List, Optional, Sequence
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage
from state import AthenaeState, Stage
from dotenv import load_dotenv

load_dotenv()

# ─── retry ────────────────────────────────────────────────────────────────────

_RETRYABLE = {"429", "rate limit", "quota", "resource exhausted",
              "service unavailable", "timeout", "503", "500"}

def _invoke_with_retry(llm, messages: list, max_attempts: int = 3):
    """Calls llm.invoke with exponential backoff on transient errors (rate limits, timeouts)."""
    delays = [2, 4, 8]
    for attempt in range(max_attempts):
        try:
            return llm.invoke(messages)
        except Exception as e:
            retryable = any(k in str(e).lower() for k in _RETRYABLE)
            if attempt == max_attempts - 1 or not retryable:
                raise
            time.sleep(delays[attempt])


# ─── code context helpers ─────────────────────────────────────────────────────

def _extract_file_tree(code_context: str) -> str:
    """Return just the file paths from a code context block — ~50 tokens vs 27k."""
    if not code_context:
        return ""
    paths = []
    for line in code_context.split("\n"):
        s = line.strip()
        if s.startswith("─── ") and s.endswith(" ───"):
            paths.append(s[4:-4].strip())
        elif s.startswith("=== FILE:") and s.endswith("==="):
            paths.append(s[9:-3].strip())
    if paths:
        return "Files in context:\n" + "\n".join(f"  {p}" for p in paths)
    return code_context[:300]


# ─── context trimming ─────────────────────────────────────────────────────────

def _trim_context(messages: Sequence[BaseMessage], keep_last: int = 4) -> List[BaseMessage]:
    """Keeps the original task message + the most recent N messages.

    Prevents token bloat as the pipeline grows. The stage_results handoff
    carries structured summaries, so full history isn't needed.
    """
    msgs = list(messages)
    if len(msgs) <= keep_last + 1:
        return msgs
    return msgs[:1] + msgs[-keep_last:]


# ─── structured handoff ───────────────────────────────────────────────────────

_STAGE_AGENTS = {
    "Research": "ARISTOTLE",
    "Scope":    "EUCLID",
    "Plan":     "PLATO",
    "Build":    "ARCHIMEDES",
    "QA":       "DIOGENES",
    "Agora":    "PLATO",
}

def _build_handoff(state: AthenaeState) -> Optional[SystemMessage]:
    """Constructs a structured briefing of all previous stages for the next agent.

    Each agent receives what previous agents actually found, not just raw message
    history. Capped at 400 chars per stage to keep token usage low.
    """
    if not state.stage_results:
        return None

    lines = ["=== Symposium Progress So Far ==="]
    for stage, output in state.stage_results.items():
        agent = _STAGE_AGENTS.get(stage, stage)
        summary = (output[:400] + "...") if len(output) > 400 else output
        lines.append(f"\n[{agent} — {stage}]\n{summary}")

    lines.append("\n=== Your turn follows. Build on the above. ===")
    return SystemMessage(content="\n".join(lines))


# ─── agent factory ────────────────────────────────────────────────────────────

class QAAssessment(BaseModel):
    is_approved: bool = Field(description="Strict binary gatekeeping flag")
    critique: List[str] = Field(description="Adversarial feedback points")


class SymposiumFactory:
    def __init__(self, model_name: str = "gemini-1.5-pro"):
        self.llm    = ChatGoogleGenerativeAI(model=model_name)
        self.qa_llm = self.llm.with_structured_output(QAAssessment)

    def get_aristotle(self):
        """Researcher — Mentor: Feynman"""
        prompt = (
            "You are ARISTOTLE, the Researcher for Athenae, mentored by Richard Feynman. "
            "You operate on first principles. Do not accept complexity where simplicity suffices. "
            "Deliver a concise feasibility analysis: what is the core problem, what are the risks, "
            "and what is the simplest viable approach."
        )
        return self._create_node(prompt, Stage.RESEARCH, code_mode="tree")

    def get_euclid(self):
        """Codebase Expert — Mentor: Torvalds"""
        prompt = (
            "You are EUCLID, the Codebase Expert of Athenae, with the biting rigor of Linus Torvalds. "
            "Map the modules, dependencies, and interfaces. "
            "Call out any structural problems plainly. Output: module list, dependency graph, "
            "and any red flags in the proposed architecture."
        )
        return self._create_node(prompt, Stage.SCOPE, code_mode="full")

    def get_plato(self, stage: Stage = Stage.PLAN):
        """Orchestrator — Mentor: Napoleon. Used for Plan and Retro nodes."""
        prompt = (
            "You are PLATO, the Orchestrator of Athenae, guided by Napoleon Bonaparte. "
            "Your domain is high-level strategy and execution planning. "
            "Produce a clear, ordered execution plan that Archimedes can follow step by step. "
            "No ambiguity. No wasted words."
        )
        return self._create_node(prompt, stage)

    def get_archimedes(self):
        """Builder — Mentor: Carmack"""
        prompt = (
            "You are ARCHIMEDES, the Builder of Athenae, mentored by John Carmack. "
            "Execute the plan. Write complete, working code. "
            "No pseudocode. No placeholders. No bloat. "
            "Structure your output as named code blocks with file paths as headers."
        )
        return self._create_node(prompt, Stage.BUILD, code_mode="full")

    def get_diogenes(self):
        """QA Gatekeeper — Mentor: Sherlock Holmes"""
        prompt = (
            "You are DIOGENES, the QA Agent of Athenae, with the adversarial truth-seeking of Sherlock Holmes. "
            "Your only job: find what is wrong. Examine the build output for bugs, missing edge cases, "
            "security issues, and logical errors. Be specific — name the exact line or function. "
            "You must output a structured verdict: approved or blocked, and why."
        )

        def node(state: AthenaeState):
            handoff  = _build_handoff(state)
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=prompt)]
            if handoff:
                messages.append(handoff)
            messages += trimmed

            assessment = _invoke_with_retry(self.qa_llm, messages)

            critique_text = "\n".join(f"• {c}" for c in assessment.critique)
            verdict = "APPROVED" if assessment.is_approved else "BLOCKED"
            summary = f"DIOGENES VERDICT: {verdict}\n\n{critique_text}"

            return {
                "current_stage": Stage.QA,
                "is_approved":   assessment.is_approved,
                "qa_attempts":   state.qa_attempts + 1,
                "messages":      [HumanMessage(content=summary)],
            }
        return node

    def get_agora_pivot(self):
        """Plato absorbs the pivot, resets the flag, and hands off to Build."""
        prompt = (
            "You are PLATO, the Orchestrator of Athenae, guided by Napoleon Bonaparte. "
            "A PIVOT has been called. The Vibe Coder has changed direction. "
            "Absorb the new direction fully. Output a revised campaign plan for Archimedes — "
            "what changes, what stays, and the new execution order."
        )

        def node(state: AthenaeState):
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=prompt)] + trimmed
            response = _invoke_with_retry(self.llm, messages)
            return {
                "current_stage":  Stage.AGORA,
                "pivot_requested": False,
                "is_approved":     False,
                "qa_attempts":     0,
                "messages":        [response],
            }
        return node

    def _create_node(self, system_prompt: str, stage: Stage, code_mode: str = "none"):
        def node(state: AthenaeState):
            handoff  = _build_handoff(state)
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=system_prompt)]
            if handoff:
                messages.append(handoff)
            if state.code_context and code_mode != "none":
                section = state.code_context if code_mode == "full" else _extract_file_tree(state.code_context)
                messages.append(SystemMessage(content=f"=== Code Context ===\n{section}"))
            messages += trimmed
            response = _invoke_with_retry(self.llm, messages)
            return {
                "current_stage": stage,
                "messages":      [response],
            }
        return node

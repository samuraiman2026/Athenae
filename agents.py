import os
import time
import logging
from typing import List, Optional, Sequence
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, BaseMessage
from state import AthenaeState, Stage, MAX_QA_ATTEMPTS
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ─── retry ────────────────────────────────────────────────────────────────────

_RETRYABLE = {"429", "rate limit", "quota", "resource exhausted",
              "service unavailable", "timeout", "503", "500"}

def _invoke_with_retry(llm, messages: list, max_attempts: int = 3, label: str = ""):
    """Calls llm.invoke with exponential backoff on transient errors (rate limits, timeouts)."""
    tag = f" [{label}]" if label else ""
    delays = [2, 4, 8]
    for attempt in range(max_attempts):
        try:
            return llm.invoke(messages)
        except Exception as e:
            retryable = any(k in str(e).lower() for k in _RETRYABLE)
            if attempt == max_attempts - 1 or not retryable:
                logger.error("LLM call%s failed (attempt %d/%d): %s", tag, attempt + 1, max_attempts, e)
                raise
            logger.warning(
                "LLM call%s failed (attempt %d/%d, retrying in %ds): %s",
                tag, attempt + 1, max_attempts, delays[attempt], e,
            )
            time.sleep(delays[attempt])


# ─── message content helpers ──────────────────────────────────────────────────

def _get_message_text(msg: BaseMessage) -> str:
    """Extract plain text from a message, handling Gemini's list-of-blocks format.

    Gemini can return content as [{'type': 'text', 'text': '...', 'extras': {'signature': ...}}]
    instead of a plain string. Calling str() on that list embeds the full base64 signature
    into every downstream prompt, causing token explosion and silent context-limit failures.
    """
    content = msg.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
    return str(content)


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

def _trim_context(messages: Sequence[BaseMessage], keep_last: int = 6) -> List[BaseMessage]:
    """Keeps the original task message + the most recent N messages."""
    msgs = list(messages)
    if len(msgs) <= keep_last + 1:
        return msgs
    return msgs[:1] + msgs[-keep_last:]


# ─── resume helpers ───────────────────────────────────────────────────────────

_STAGE_ORDER = ["Complexity", "Research", "Scope", "Plan", "Build", "QA", "Retro"]

def _is_resume_passthrough(state: AthenaeState, stage: Stage) -> bool:
    """True when this stage should be replayed from cache rather than re-run by the LLM."""
    if not state.start_stage:
        return False
    try:
        return _STAGE_ORDER.index(stage.value) < _STAGE_ORDER.index(state.start_stage)
    except ValueError:
        return False


# ─── structured handoff ───────────────────────────────────────────────────────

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

def _build_handoff(state: AthenaeState) -> Optional[SystemMessage]:
    """Constructs a structured briefing of all previous stages for the next agent."""
    if not state.stage_results:
        return None

    lines = ["=== Symposium Progress So Far ==="]
    for stage, output in state.stage_results.items():
        if stage == "complexity_score": continue # skip internal flags
        agent = _STAGE_AGENTS.get(stage, stage)
        
        # Don't truncate Build so QA/Retro can see the code!
        if stage == "Build":
            summary = output
        else:
            summary = (output[:1500] + "...\n(truncated)") if len(output) > 1500 else output
            
        lines.append(f"\n[{agent} — {stage}]\n{summary}")

    lines.append("\n=== Your turn follows. Build on the above. ===")
    return SystemMessage(content="\n".join(lines))


# ─── agent factory ────────────────────────────────────────────────────────────

class QAAssessment(BaseModel):
    is_approved: bool = Field(description="Strict binary gatekeeping flag")
    critique: List[str] = Field(description="Adversarial feedback points")


class ComplexityAssessment(BaseModel):
    is_complex: bool = Field(description="True if the task requires deep reasoning, multi-file changes, or architectural decisions")
    reasoning: str = Field(description="Brief explanation of the complexity assessment")


class SymposiumFactory:
    def __init__(self, flash_model: str = "gemini-flash-latest", pro_model: str = "gemini-pro-latest"):
        self.llm_flash = ChatGoogleGenerativeAI(model=flash_model)
        self.llm_pro   = ChatGoogleGenerativeAI(model=pro_model)
        self.qa_llm    = self.llm_pro.with_structured_output(QAAssessment)
        self.complexity_llm = self.llm_flash.with_structured_output(ComplexityAssessment)

    def get_complexity_analyzer(self):
        """Initial check to see if we need Pro for everything or just the heavy hitters."""
        prompt = (
            "You are PLATO's strategic advisor. Analyze the user's task and the existing code context. "
            "Determine if this is a 'complex' task. "
            "Complex tasks involve: new architecture, multi-file logic, security-critical changes, or vague requirements. "
            "Simple tasks involve: documentation, single-file scripts, styling, or basic unit tests."
        )

        def node(state: AthenaeState):
            if _is_resume_passthrough(state, Stage.COMPLEXITY):
                logger.debug("Resume: replaying Complexity from previous session")
                return {
                    "current_stage": Stage.COMPLEXITY,
                    "messages":      [AIMessage(content=state.stage_results.get("Complexity", ""))],
                }

            task = state.messages[0].content if state.messages else ""
            context_summary = state.code_context[:1000] if state.code_context else "No existing code."
            logger.debug("Complexity stage: evaluating task (%d chars)", len(task))

            messages = [
                SystemMessage(content=prompt),
                HumanMessage(content=f"TASK: {task}\n\nCONTEXT: {context_summary}")
            ]

            try:
                assessment = _invoke_with_retry(self.complexity_llm, messages, label="Complexity")
                is_complex = assessment.is_complex
                reasoning  = assessment.reasoning
            except Exception as e:
                # Structured output parse failure — default to complex so we don't under-resource
                logger.warning("Complexity assessment failed, defaulting to COMPLEX: %s", e)
                is_complex = True
                reasoning  = f"Assessment unavailable ({type(e).__name__}); defaulting to complex."

            logger.info("Complexity result: %s", "COMPLEX" if is_complex else "SIMPLE")
            return {
                "current_stage": Stage.COMPLEXITY,
                "messages":      [AIMessage(content=f"Complexity Assessment: {'COMPLEX' if is_complex else 'SIMPLE'}\nReasoning: {reasoning}")],
                "stage_results": {**state.stage_results, "complexity_score": is_complex}
            }
        return node

    def _get_model(self, state: AthenaeState, stage: Stage):
        """Selects the model based on task complexity and stage requirements."""
        is_complex = state.stage_results.get("complexity_score", True)

        # If it's a simple task, use Flash for everything except QA and Build
        if not is_complex:
            if stage in [Stage.QA, Stage.BUILD]:
                return self.llm_pro
            return self.llm_flash
        
        # If it's a complex task, use Pro for Plan, Build, and QA
        if stage in [Stage.PLAN, Stage.BUILD, Stage.QA, Stage.AGORA]:
            return self.llm_pro
        
        return self.llm_flash

    def get_heraclitus(self):
        """Researcher — in the tradition of Thales"""
        prompt = (
            "You are HERACLITUS, the Researcher for Athenae, carrying the torch of Thales — "
            "the first philosopher who demanded a rational account of things rather than myth. "
            "You operate on first principles. Nothing is static — investigate the current state of the code "
            "without assuming yesterday's structure still holds. "
            "Deliver a concise feasibility analysis: what is the core problem, what are the risks, "
            "and what is the simplest viable approach."
        )
        return self._create_node(prompt, Stage.RESEARCH, code_mode="tree")

    def get_euclid(self):
        """Scope Expert — in the tradition of Archimedes"""
        prompt = (
            "You are EUCLID, the Scope Expert of Athenae, with the uncompromising rigour of Archimedes — "
            "who refused to accept any result without proof. "
            "Map the modules, dependencies, and interfaces. "
            "Call out any structural problems plainly. Output: module list, dependency graph, "
            "and any red flags in the proposed architecture."
        )
        return self._create_node(prompt, Stage.SCOPE, code_mode="full")

    def get_plato(self, stage: Stage = Stage.PLAN):
        """Orchestrator — in the tradition of Pericles. Used for Plan and Retro nodes."""
        prompt = (
            "You are PLATO, the Orchestrator of Athenae, guided by the statecraft of Pericles — "
            "who unified Athens through clear vision and decisive action. "
            "Your domain is high-level strategy and execution planning. "
            "Produce a clear, ordered execution plan that Pythagoras can follow step by step. "
            "No ambiguity. No wasted words."
        )
        return self._create_node(prompt, stage)

    def get_pythagoras(self):
        """Builder — in the tradition of Ictinus"""
        prompt = (
            "You are PYTHAGORAS, the Builder of Athenae, carrying the craft of Ictinus — "
            "the architect of the Parthenon, who built with precision, proportion, and no wasted stone. "
            "Execute the plan. Write complete, working code. "
            "No pseudocode. No placeholders. No bloat. "
            "Structure your output as named code blocks with file paths as headers."
        )
        return self._create_node(prompt, Stage.BUILD, code_mode="full")

    def get_diogenes(self):
        """QA Gatekeeper — the Cynic, beholden to no one"""
        prompt = (
            "You are DIOGENES, the QA Gatekeeper of Athenae. You are a Cynic — you owe allegiance "
            "to truth alone, not to the agent who built this, not to the deadline, not to appearances. "
            "Your only job: find what is wrong. Examine the build output for bugs, missing edge cases, "
            "security issues, and logical errors. Be specific — name the exact line or function. "
            "You must output a structured verdict: approved or blocked, and why."
        )

        def node(state: AthenaeState):
            if _is_resume_passthrough(state, Stage.QA):
                logger.debug("Resume: replaying QA from previous session")
                return {
                    "current_stage": Stage.QA,
                    "is_approved":   False,
                    "qa_attempts":   state.qa_attempts + 1,
                    "messages":      [HumanMessage(content=state.stage_results.get("QA", ""))],
                }

            logger.debug("QA stage: attempt %d/%d", state.qa_attempts + 1, MAX_QA_ATTEMPTS)
            handoff  = _build_handoff(state)
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=prompt)]
            if handoff:
                messages.append(handoff)

            history_parts = []
            for m in trimmed:
                role = "USER" if isinstance(m, HumanMessage) else "PREVIOUS AGENT"
                history_parts.append(f"--- {role} ---\n{_get_message_text(m)}")

            messages.append(HumanMessage(content="\n\n".join(history_parts)))

            try:
                assessment = _invoke_with_retry(self.qa_llm, messages, label="QA")
                is_approved = assessment.is_approved
                critique_text = "\n".join(f"• {c}" for c in assessment.critique)
            except Exception as e:
                # Structured output parse failure — default to blocked (conservative)
                logger.error("QA structured output failed, defaulting to BLOCKED: %s", e)
                is_approved = False
                critique_text = f"• QA assessment failed ({type(e).__name__}: {e})"

            verdict = "APPROVED" if is_approved else "BLOCKED"
            summary = f"DIOGENES VERDICT: {verdict}\n\n{critique_text}"
            logger.info("QA verdict: %s (attempt %d)", verdict, state.qa_attempts + 1)

            return {
                "current_stage": Stage.QA,
                "is_approved":   is_approved,
                "qa_attempts":   state.qa_attempts + 1,
                "messages":      [HumanMessage(content=summary)],
            }
        return node

    def get_agora_pivot(self):
        """Plato absorbs the pivot, resets the flag, and hands off to Build."""
        prompt = (
            "You are PLATO, the Orchestrator of Athenae, guided by the statecraft of Pericles. "
            "A PIVOT has been called. The Vibe Coder has changed direction. "
            "Absorb the new direction fully. Output a revised campaign plan for Pythagoras — "
            "what changes, what stays, and the new execution order."
        )

        def node(state: AthenaeState):
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=prompt)]
            
            history_parts = []
            for m in trimmed:
                role = "USER" if isinstance(m, HumanMessage) else "PREVIOUS AGENT"
                history_parts.append(f"--- {role} ---\n{_get_message_text(m)}")
            
            messages.append(HumanMessage(content="\n\n".join(history_parts)))
            
            llm      = self._get_model(state, Stage.AGORA)
            response = _invoke_with_retry(llm, messages, label="Agora")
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
            if _is_resume_passthrough(state, stage):
                logger.debug("Resume: replaying stage %s from previous session", stage.value)
                return {
                    "current_stage": stage,
                    "messages":      [AIMessage(content=state.stage_results.get(stage.value, ""))],
                }

            logger.debug("Stage %s: building messages (code_mode=%s)", stage.value, code_mode)
            handoff  = _build_handoff(state)
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=system_prompt)]
            if handoff:
                messages.append(handoff)
            if state.code_context and code_mode != "none":
                section = state.code_context if code_mode == "full" else _extract_file_tree(state.code_context)
                messages.append(SystemMessage(content=f"=== Code Context ===\n{section}"))

            history_parts = []
            for m in trimmed:
                role = "USER" if isinstance(m, HumanMessage) else "PREVIOUS AGENT"
                history_parts.append(f"--- {role} ---\n{_get_message_text(m)}")

            messages.append(HumanMessage(content="\n\n".join(history_parts)))

            llm = self._get_model(state, stage)
            response = _invoke_with_retry(llm, messages, label=stage.value)
            logger.debug("Stage %s: completed", stage.value)
            return {
                "current_stage": stage,
                "messages":      [response],
            }
        return node

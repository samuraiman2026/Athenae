import os
import time
import logging
import json
from typing import List, Optional, Sequence, Any
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, BaseMessage
from state import AthenaeState, Stage, MAX_QA_ATTEMPTS, COMMENTARY
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
    before_sleep_log
)

# ─── retry ────────────────────────────────────────────────────────────────────

_RETRYABLE_KEYWORDS = {"429", "rate limit", "quota", "resource exhausted",
                       "service unavailable", "timeout", "503", "500"}

def _is_retryable_exception(e: Exception) -> bool:
    """Check if the exception is one of the transient errors we should retry."""
    err_str = str(e).lower()
    return any(k in err_str for k in _RETRYABLE_KEYWORDS)

def _update_live_state(session_id: str, stage: str, output: str):
    """Updates the .athenae_state.json file for the Live View."""
    state_file = os.path.join(os.path.dirname(__file__), ".athenae_state.json")
    try:
        # We don't have duration here easily, but it's okay for partial streaming
        with open(state_file, "w") as f:
            json.dump({
                "stage": stage, 
                "session_id": session_id, 
                "active": True,
                "speech": COMMENTARY.get(stage, "The Symposium is in session..."),
                "output": output,
            }, f)
    except Exception:
        pass

def _invoke_with_retry(llm, messages: list, max_attempts: int = 5, label: str = "", stream_state: Optional[dict] = None):
    """Calls llm.invoke (or astream if stream_state is provided) with exponential backoff."""
    tag = f" [{label}]" if label else ""
    
    @retry(
        retry=retry_if_exception(_is_retryable_exception),
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True
    )
    def _do_invoke():
        if stream_state:
            # Token-level streaming
            full_content = ""
            session_id = stream_state.get("session_id")
            stage      = stream_state.get("stage")
            
            # For streaming, we don't get metadata until the end.
            # langchain_google_genai usually doesn't provide it easily in stream loop.
            # We'll rely on the final response for token counting if possible,
            # or just accept that streamed chunks don't have metadata yet.
            last_chunk = None
            for chunk in llm.stream(messages):
                content = chunk.content
                if isinstance(content, list):
                    text = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
                else:
                    text = str(content)
                
                full_content += text
                last_chunk = chunk
                if session_id and stage:
                    _update_live_state(session_id, stage, full_content)
            
            # Use metadata from last chunk if available
            metadata = last_chunk.response_metadata if last_chunk else {}
            usage_info = getattr(last_chunk, "usage_metadata", {}) if last_chunk else {}
            
            # If we have usage_metadata, we should inject it into the return
            return AIMessage(content=full_content, response_metadata=metadata, usage_metadata=usage_info)
        else:
            return llm.invoke(messages)
    
    try:
        response = _do_invoke()
        usage = {}
        
        # 1. Try usage_metadata (newer LangChain)
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage = response.usage_metadata
        # 2. Try response_metadata (older/provider specific)
        elif hasattr(response, "response_metadata") and response.response_metadata:
            usage = response.response_metadata.get("token_usage", {})
            
        logger.info("Extracted usage: %s", usage)
        return response, usage
    except Exception as e:
        logger.error("LLM call%s failed after %d attempts: %s", tag, max_attempts, e)
        raise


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
        
        # Don't send full code to QA/Retro — send paths to save thousands of tokens.
        # They can use the bash tool to read files if needed.
        if stage == "Build":
            paths = _extract_file_tree(output)
            summary = f"Pythagoras generated the following files in output/{state.session_id}/:\n{paths}"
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


import subprocess
from langchain_core.tools import tool

@tool
def bash(command: str):
    """Executes a bash command in the current workspace. Use this to run tests, linters, or check file contents."""
    # Safety: we are in a controlled environment, but we should be careful.
    # For now, we allow most commands.
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
        output = f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        if result.returncode != 0:
            output += f"\nEXIT CODE: {result.returncode}"
        return output
    except Exception as e:
        return f"ERROR: {str(e)}"


def _update_token_usage(state: AthenaeState, usage: dict):
    """Accumulates token counts from a response into the graph state."""
    new_usage = dict(state.token_usage)
    if usage:
        # Support various key formats from different LangChain providers
        in_tokens = (
            usage.get("input_tokens") or 
            usage.get("prompt_tokens") or 
            usage.get("prompt_token_count") or 0
        )
        out_tokens = (
            usage.get("output_tokens") or 
            usage.get("completion_tokens") or 
            usage.get("candidates_token_count") or 
            usage.get("total_token_count", 0) - in_tokens if "total_token_count" in usage else 0
        )
        new_usage["input"]  += in_tokens
        new_usage["output"] += out_tokens
    return new_usage

class SymposiumFactory:
    def __init__(self, flash_model: str = "gemini-flash-latest", pro_model: str = "gemini-pro-latest"):
        self.llm_flash = ChatGoogleGenerativeAI(model=flash_model)
        self.llm_pro   = ChatGoogleGenerativeAI(model=pro_model)
        self.qa_llm    = self.llm_pro # Will bind tools later
        self.complexity_llm = self.llm_flash.with_structured_output(ComplexityAssessment)
        self.tools = [bash]
        self.qa_llm_with_tools = self.llm_pro.bind_tools(self.tools + [QAAssessment])
        self.retro_llm_with_tools = self.llm_flash.bind_tools(self.tools) # Epicurus uses tools too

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
                # Complexity assessment usually doesn't stream, but we handle it consistently
                assessment, usage = _invoke_with_retry(self.complexity_llm, messages, label="Complexity")
                is_complex = assessment.is_complex
                reasoning  = assessment.reasoning
            except Exception as e:
                # Structured output parse failure — default to complex so we don't under-resource
                logger.warning("Complexity assessment failed, defaulting to COMPLEX: %s", e)
                is_complex = True
                reasoning  = f"Assessment unavailable ({type(e).__name__}); defaulting to complex."
                usage = {}

            logger.info("Complexity result: %s", "COMPLEX" if is_complex else "SIMPLE")
            return {
                "current_stage": Stage.COMPLEXITY,
                "messages":      [AIMessage(content=f"Complexity Assessment: {'COMPLEX' if is_complex else 'SIMPLE'}\nReasoning: {reasoning}")],
                "stage_results": {**state.stage_results, "complexity_score": is_complex},
                "token_usage":   _update_token_usage(state, usage)
            }
        return node

    def _get_model(self, state: AthenaeState, stage: Stage):
        """Selects the model based on task complexity and stage requirements."""
        override = state.model_override
        if override == "fast":
            return self.llm_flash
        if override == "pro":
            return self.llm_pro
            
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
        if stage == Stage.RETRO:
            prompt = (
                "You are EPICURUS, the Evaluator of Athenae. Your domain is final assessment. "
                "Review the journey from Research to Build. Verify if the final code satisfies the user's intent. "
                "The generated code is in output/{session_id}/. Use your BASH tool if you need to read the final files. "
                "Provide a concise final summary of the work done and any advice for the user."
            )
            return self._create_node(prompt, stage, use_tools=True)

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
        """QA Gatekeeper — the Cynic, beholden to no one. Now with tools!"""
        MAX_BASH_CALLS = 5

        def node(state: AthenaeState):
            if _is_resume_passthrough(state, Stage.QA):
                logger.debug("Resume: replaying QA from previous session")
                return {
                    "current_stage": Stage.QA,
                    "is_approved":   False,
                    "qa_attempts":   state.qa_attempts + 1,
                    "messages":      [HumanMessage(content=state.stage_results.get("QA", ""))],
                }

            # Count bash iterations already executed to detect infinite-tool-loop
            from langchain_core.messages import ToolMessage
            bash_iters = sum(1 for m in state.messages if isinstance(m, ToolMessage))
            force_verdict = bash_iters >= MAX_BASH_CALLS

            logger.debug("QA stage: attempt %d/%d, bash_iters=%d", state.qa_attempts + 1, MAX_QA_ATTEMPTS, bash_iters)

            prompt = (
                "You are DIOGENES, the QA Gatekeeper of Athenae. You are a Cynic — you owe allegiance "
                "to truth alone. Your only job: find what is wrong. "
                "Examine the build output for bugs, missing edge cases, security issues, and logical errors. "
                f"The generated code is located in the directory: output/{state.session_id}/. "
                f"You MUST use your BASH tool (e.g., `bash cat output/{state.session_id}/file.py`) to inspect the code. "
                "When you are certain of your verdict, call the QAAssessment tool with your final approval and critique. "
                "Be specific — name the exact line or function if possible."
            )

            handoff  = _build_handoff(state)
            trimmed  = _trim_context(state.messages)
            messages = [SystemMessage(content=prompt)]
            if handoff:
                messages.append(handoff)

            history_parts = []
            for m in trimmed:
                role = m.__class__.__name__.replace("Message", "").upper()
                text = _get_message_text(m)
                # Include tool_calls info for AI messages so the LLM sees what was called
                if isinstance(m, AIMessage) and hasattr(m, "tool_calls") and m.tool_calls:
                    calls_summary = "; ".join(f"{tc['name']}({tc['args']})" for tc in m.tool_calls)
                    text = f"[called: {calls_summary}]\n{text}".strip()
                history_parts.append(f"--- {role} ---\n{text}")

            messages.append(HumanMessage(content="\n\n".join(history_parts)))

            if force_verdict:
                logger.warning("QA bash iteration limit (%d) reached — forcing QAAssessment verdict", MAX_BASH_CALLS)
                messages.append(SystemMessage(content=
                    f"You have already run {bash_iters} bash commands. "
                    "STOP running bash. You MUST call QAAssessment right now with your final is_approved verdict and critique list."
                ))

            try:
                response, usage = _invoke_with_retry(self.qa_llm_with_tools, messages, label="QA")
                new_usage = _update_token_usage(state, usage)

                if response.tool_calls:
                    for tc in response.tool_calls:
                        if tc["name"] == "QAAssessment":
                            args = tc["args"]
                            is_approved = args.get("is_approved", False)
                            critique = args.get("critique", [])
                            critique_text = "\n".join(f"• {c}" for c in critique)
                            verdict = "APPROVED" if is_approved else "BLOCKED"
                            summary = f"DIOGENES VERDICT: {verdict}\n\n{critique_text}"
                            return {
                                "current_stage": Stage.QA,
                                "is_approved":   is_approved,
                                "qa_attempts":   state.qa_attempts + 1,
                                "messages":      [AIMessage(content=summary)],
                                "token_usage":   new_usage
                            }

                    # Only bash tool calls. If force_verdict is active, the LLM ignored the stop
                    # instruction — break the loop by emitting a forced BLOCKED verdict.
                    if force_verdict:
                        logger.warning("QA force_verdict active but LLM still calling bash — forcing BLOCKED verdict")
                        return {
                            "current_stage": Stage.QA,
                            "is_approved":   False,
                            "qa_attempts":   state.qa_attempts + 1,
                            "messages":      [AIMessage(content="DIOGENES VERDICT: BLOCKED\n\n• QA bash limit reached without a definitive assessment.")],
                            "token_usage":   new_usage
                        }

                    # Normal bash calls — return to graph so ToolNode can execute them.
                    # current_stage must be set so route_back_from_tools returns here.
                    return {
                        "current_stage": Stage.QA,
                        "messages":      [response],
                        "token_usage":   new_usage
                    }

                # No tool calls at all — Diogenes forgot to use a tool.
                logger.warning("QA agent returned no tool calls. Retrying with explicit prompt.")
                return {
                    "current_stage": Stage.QA,
                    "qa_attempts":   state.qa_attempts + 1,
                    "messages":      [response, HumanMessage(content="Please provide your final verdict using the QAAssessment tool.")],
                    "token_usage":   new_usage
                }

            except Exception as e:
                logger.error("QA call failed: %s", e)
                return {
                    "current_stage": Stage.QA,
                    "is_approved":   False,
                    "qa_attempts":   state.qa_attempts + 1,
                    "messages":      [HumanMessage(content=f"QA failed: {e}")],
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
            stream_state = {"session_id": state.session_id, "stage": Stage.AGORA.value}
            response, usage = _invoke_with_retry(llm, messages, label="Agora", stream_state=stream_state)
            return {
                "current_stage":  Stage.AGORA,
                "pivot_requested": False,
                "is_approved":     False,
                "qa_attempts":     0,
                "messages":        [response],
                "token_usage":     _update_token_usage(state, usage)
            }
        return node

    def _create_node(self, system_prompt: str, stage: Stage, code_mode: str = "none", use_tools: bool = False):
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
            
            # Format system prompt with session_id if needed
            formatted_system = system_prompt.format(session_id=state.session_id)
            messages = [SystemMessage(content=formatted_system)]
            
            if handoff:
                messages.append(handoff)
            if state.code_context and code_mode != "none":
                section = state.code_context if code_mode == "full" else _extract_file_tree(state.code_context)
                messages.append(SystemMessage(content=f"=== Code Context ===\n{section}"))

            history_parts = []
            for m in trimmed:
                role = m.__class__.__name__.replace("Message", "").upper()
                history_parts.append(f"--- {role} ---\n{_get_message_text(m)}")

            messages.append(HumanMessage(content="\n\n".join(history_parts)))

            if use_tools and stage == Stage.RETRO:
                llm = self.retro_llm_with_tools
            else:
                llm = self._get_model(state, stage)
                
            stream_state = {"session_id": state.session_id, "stage": stage.value}
            response, usage = _invoke_with_retry(llm, messages, label=stage.value, stream_state=stream_state)
            logger.debug("Stage %s: completed", stage.value)
            return {
                "current_stage": stage,
                "messages":      [response],
                "token_usage":   _update_token_usage(state, usage)
            }
        return node

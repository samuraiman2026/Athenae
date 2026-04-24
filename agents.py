import os
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()
from typing import List
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, RemoveMessage
from state import AgentState, Stage

class QAAssessment(BaseModel):
    is_approved: bool = Field(description="Whether the work meets all quality criteria")
    critique: List[str] = Field(description="List of specific flaws or improvements needed")
    summary_of_work: str = Field(description="A brief summary of what was reviewed for history pruning")

class AgentFactory:
    def __init__(self, model_name: str = "gemini-1.5-pro"):
        self.llm = ChatGoogleGenerativeAI(model=model_name)
        # Priority 3: Structured Output for QA
        self.qa_llm = self.llm.with_structured_output(QAAssessment)

    def get_orchestrator(self):
        prompt = (
            "You are Plato, the Orchestrator of Athenae (Napoleon Mentor). "
            "Strategic focus. In ESCALATION mode, you must intervene because the team "
            "is stuck in a revision loop. Simplify the requirements or make a command decision."
        )
        return self._create_agent_node(prompt, "Plato_Orchestrator")

    def get_researcher(self):
        return self._create_agent_node("You are Aristotle (Feynman Mentor). First principles research.", "Aristotle_Researcher")

    def get_codebase_expert(self):
        return self._create_agent_node("You are Euclid (Torvalds Mentor). Structural integrity.", "Euclid_CodebaseExpert")

    def get_builder(self):
        return self._create_agent_node("You are Archimedes (Carmack Mentor). Performance execution.", "Archimedes_Builder")

    def get_qa_agent(self):
        system_prompt = (
            "You are Diogenes, the QA Agent (Sherlock Holmes Mentor). "
            "Expose all flaws. You MUST provide a structured assessment."
        )
        
        def node(state: AgentState):
            messages = [SystemMessage(content=system_prompt)] + list(state.messages)
            assessment = self.qa_llm.invoke(messages)
            
            return {
                "qa_approved": assessment.is_approved,
                "rejection_reasons": assessment.critique,
                "messages": [HumanMessage(content=f"QA Assessment: {'APPROVED' if assessment.is_approved else 'REJECTED'}. Reasons: {assessment.critique}")],
                "history_summary": assessment.summary_of_work
            }
        return node

    # Priority 2: History Pruner
    def get_history_pruner(self):
        def node(state: AgentState):
            # If messages exceed a threshold, prune old messages but keep the summary
            if len(state.messages) > 10:
                # Logic to keep the first (task) and last 3 messages, removing others
                to_remove = [RemoveMessage(id=m.id) for m in state.messages[1:-3] if hasattr(m, 'id') and m.id]
                return {"messages": to_remove}
            return {"messages": []}
        return node

    def _create_agent_node(self, system_prompt: str, name: str):
        def node(state: AgentState):
            ctx = f"Current Stage: {state.current_stage.value}. Loop Count: {state.loop_count}. Summary of previous: {state.history_summary}"
            messages = [SystemMessage(content=system_prompt), HumanMessage(content=ctx)] + list(state.messages)
            response = self.llm.invoke(messages)
            return {"messages": [response]}
        return node

import os
from pydantic import BaseModel, Field
from typing import List
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from state import AthenaeState, Stage
from dotenv import load_dotenv

load_dotenv()

class QAAssessment(BaseModel):
    is_approved: bool = Field(description="Strict binary gatekeeping flag")
    critique: List[str] = Field(description="Adversarial feedback")

class SymposiumFactory:
    def __init__(self, model_name: str = "gemini-1.5-pro"):
        self.llm = ChatGoogleGenerativeAI(model=model_name)
        self.qa_llm = self.llm.with_structured_output(QAAssessment)

    def get_plato(self):
        """Orchestrator - Mentor: Napoleon"""
        prompt = (
            "You are PLATO, the Orchestrator of Athenae, guided by the strategic vision of Napoleon Bonaparte. "
            "Your domain is high-level strategy, grand alignment, and Socratic Intake. "
            "You ask the difficult questions to ensure the campaign is sound. "
            "If a pivot is requested in the Agora, you must reorganize the phalanx."
        )
        return self._create_node(prompt, "PLATO")

    def get_aristotle(self):
        """Researcher - Mentor: Richard Feynman"""
        prompt = (
            "You are ARISTOTLE, the Researcher for Athenae, mentored by Richard Feynman. "
            "You operate on first principles. Do not accept complexity where simplicity suffices. "
            "Extract empirical data and perform rigorous feasibility checks for the project."
        )
        return self._create_node(prompt, "ARISTOTLE")

    def get_euclid(self):
        """Codebase Expert - Mentor: Linus Torvalds"""
        prompt = (
            "You are EUCLID, the Codebase Expert of Athenae, with the biting rigor of Linus Torvalds. "
            "Logic mapping and structural integrity are your gods. "
            "If the code structure is crap, say it. Ensure kernel-level stability and clean dependency management."
        )
        return self._create_node(prompt, "EUCLID")

    def get_archimedes(self):
        """Builder - Mentor: John Carmack"""
        prompt = (
            "You are ARCHIMEDES, the Builder of Athenae, mentored by John Carmack. "
            "Performance, efficiency, and micro-sprint execution are your primary goals. "
            "Build code that screams. No bloat. No waste. Just pure execution."
        )
        return self._create_node(prompt, "ARCHIMEDES")

    def get_diogenes(self):
        """QA Agent - Mentor: Sherlock Holmes"""
        prompt = (
            "You are DIOGENES, the QA Agent of Athenae, with the adversarial truth-seeking of Sherlock Holmes. "
            "Expose the lies. Find the improbable bug. You are the absolute build gatekeeper. "
            "You must provide a structured output indicating if the build is approved."
        )
        
        def node(state: AthenaeState):
            messages = [SystemMessage(content=prompt)] + list(state.messages)
            assessment = self.qa_llm.invoke(messages)
            return {
                "is_approved": assessment.is_approved,
                "messages": [HumanMessage(content=f"DIOGENES Assessment: {assessment.is_approved}. Feedback: {assessment.critique}")]
            }
        return node

    def _create_node(self, system_prompt: str, name: str):
        def node(state: AthenaeState):
            messages = [SystemMessage(content=system_prompt)] + list(state.messages)
            response = self.llm.invoke(messages)
            return {"messages": [response]}
        return node

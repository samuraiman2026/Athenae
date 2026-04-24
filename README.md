# Athenae: Modular Multi-Agent SDLC Orchestrator

Athenae is a production-grade, modular orchestration system designed for local development. It leverages **LangGraph** to manage a sophisticated state machine of five specialized AI agents, each mentored by a historical or technical legend.

## 🏛 The Athenae Team

| Agent | Identity | Mentor | Focus |
| :--- | :--- | :--- | :--- |
| **Orchestrator** | Plato | Napoleon Bonaparte | Strategy & Alignment |
| **Researcher** | Aristotle | Richard Feynman | First Principles |
| **Codebase Expert** | Euclid | Linus Torvalds | Structural Integrity |
| **Builder** | Archimedes | John Carmack | Performance & Execution |
| **QA Agent** | Diogenes | Sherlock Holmes | Adversarial Truth-Seeking |

## 🚀 Key Features

- **LangGraph State Machine**: Robust control flow with cyclic loops and conditional edges.
- **Strict QA Gating**: Every stage must be approved by Diogenes (QA) using Pydantic-based structured output.
- **Infinite Loop Protection**: Automatic escalation to Plato if a stage fails revision more than 3 times.
- **Context Pruning**: Intelligent history management keeps token usage low without losing semantic memory.
- **FastAPI Integration**: Simple REST API to trigger complex SDLC workflows.
- **Persistent Memory**: Session-based JSONL logging for auditability.

## 🛠 Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/samuraiman2026/Athenae.git
   cd Athenae
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment:**
   Create a `.env` file:
   ```env
   GOOGLE_API_KEY=your_gemini_api_key_here
   ```

## 🖥 Usage

Start the orchestration server:
```bash
python main.py
```

Trigger a build:
```bash
curl -X POST "http://localhost:8000/build" \
     -H "Content-Type: application/json" \
     -d '{"task": "Build a secure password generator CLI", "context": "Must use Argon2 for hashing"}'
```

## 📁 Project Structure

- `main.py`: FastAPI entry point.
- `graph.py`: LangGraph workflow and gating logic.
- `agents.py`: Agent Factory and persona definitions.
- `state.py`: Pydantic state schema.
- `memory.py`: Persistent logging implementation.
- `athenae_logs/`: Directory for build session logs.

## 🛡 Stress Testing & Robustness
See [STRESS_TESTING.md](./STRESS_TESTING.md) for details on the error handling and hardening strategies implemented.

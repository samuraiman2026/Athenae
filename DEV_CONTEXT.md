# DEV_CONTEXT: Athenae SDLC Framework

## 1. Executive Summary
**Athenae** is a modular, state-gated multi-agent SDLC (Software Development Life Cycle) orchestration system designed for "Vibe Coding"—a high-velocity, iterative development style that balances fluid creative pivots with rigorous engineering stability. The system uses a **Symposium of Agents**, each possessing specific cognitive biases and historical "Mentors," to automate the transition from abstract requirements to verified production code.

## 2. System Architecture
Athenae is built on a "State-Machine-as-a-Service" architecture:
- **Orchestration Layer**: [LangGraph](https://github.com/langchain-ai/langgraph) manages the directed acyclic graph (DAG) and cyclic loops of the SDLC stages.
- **Service Layer**: [FastAPI] provides the external interface for triggering builds, pivots, and state rollbacks.
- **Intelligence Layer**: [LangChain + Google Gemini] powers the reasoning engine for the symposium.
- **Persistence Layer (The Codex)**: An append-only JSONL system with SHA256 hashing for every state transition, enabling cryptographic auditability and "Time-Travel Recovery."

## 3. The Athenae Symposium (Agent Personas)
Agents are instantiated via the `SymposiumFactory`. Each agent draws on a Greek philosophical tradition:

| Agent | Tradition | Cognitive Bias / Role |
| :--- | :--- | :--- |
| **ARISTOTLE** | — | **Complexity Analyzer**: Categorises the task, routes simple vs. complex work to the right models. |
| **HERACLITUS** | Tradition of Thales | **Researcher**: First-principles analysis. Nothing is assumed static — investigates the current state of the code. |
| **EUCLID** | Tradition of Archimedes | **Scope Expert**: Defines exact boundaries. Structural integrity mapping, hostile to imprecision. |
| **PLATO** | Statecraft of Pericles | **Orchestrator**: Produces the execution blueprint (Plan), synthesises the final summary (Retro), and handles pivot rerouting (Agora). |
| **PYTHAGORAS** | Craft of Ictinus | **Builder**: Constructs code with precision and proportion — zero-bloat, zero placeholders. |
| **DIOGENES** | The Cynic school | **QA Gatekeeper**: Adversarial truth-seeking. Strict binary gate — approved or blocked, with specific critique. |
| **EPICURUS** | — | **Retro Evaluator**: Assesses the final outcome, ensuring the result is coherent and satisfying. |

## 4. State Management (`state.py`)
The `AthenaeState` (Pydantic) is the single source of truth:
- `messages`: Cumulative chat history between agents and the user.
- `current_stage`: Current SDLC node (Complexity, Research, Scope, Plan, Build, QA, Retro).
- `stage_results`: JSON proofs of work for each stage.
- `hashed_logs`: A list of SHA256 hashes pointing to the `athenae_codex.jsonl`.
- `is_approved`: A binary flag set by Diogenes to unlock the `Retro` stage.
- `pivot_requested`: A flag triggered by the **Agora** side-channel to force a re-evaluation of current strategy.

## 5. Workflow Logic (`graph.py`)
The system follows a **Spiral SDLC**:
1. **Complexity Assessment**: A dedicated complexity analyzer sizes up the task and sets routing parameters.
2. **Analysis**: Aristotle researches feasibility; Euclid maps dependencies.
3. **Planning**: Plato produces the architectural blueprint (`Plan` stage).
4. **Execution**: Pythagoras builds the micro-sprint.
5. **Gatekeeping**: Diogenes performs adversarial testing.
   - *Failure Path*: If `is_approved` is False, the state cycles back to `Build`.
   - *Success Path*: Transition to `Retro` (also handled by Plato) for final synthesis.
6. **The Agora**: At any point, a user can inject a "Pivot Message" which reroutes the graph to Plato for strategic reorganization.

## 6. The Codex & Recovery (`codex_handler.py`)
- **Append-Only Logging**: Every node completion triggers a `Codex_Commit`.
- **Hashed Integrity**: Each entry contains a hash of the previous state, creating a chain of project memory.
- **Time-Travel Recovery**: The `/symposium/rollback` endpoint allows the system to instantly restore its Pydantic state to any historical hash, effectively "erasing" failed pivots or logic branches.

## 7. Developer Guidelines for LLM Agents
When modifying this codebase:
- **Maintain Personas**: Ensure system prompts in `agents.py` maintain each agent's Greek philosophical identity and tradition.
- **State Purity**: Never bypass the `AthenaeState` for agent communication; all data must flow through the Pydantic schema.
- **QA Rigor**: The `transition_gate` in `graph.py` is sacrosanct. Diogenes is the only agent who can set `is_approved` to True.
- **Modularity**: Keep the `CodexHandler` isolated from the LLM logic to ensure reliable persistence.

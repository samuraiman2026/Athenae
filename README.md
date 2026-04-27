# 🏛️ Athenae: Your AI Software Symphony

Athenae turns your plain-English ideas into working code using a team of AI agents — each one specialising in a different part of the software process. Think of it as having a whole engineering team available on demand.

---

## 🚀 Getting Started (2 Steps)

### Step 1 — Run the Setup Script
Open your terminal inside the Athenae folder and run:
```bash
python3 setup_athenae.py
```
This connects Athenae to all your AI tools automatically — **Claude Desktop**, **Claude Code**, **Gemini CLI**, and **Google Antigravity**.

### Step 2 — Start the Live View (Optional but Recommended)
To see the philosophers appear on-screen while they work, run:
```bash
python3 athenae_live.py &
```
The Live View features a **high-end aesthetic** designed for a professional feel:
*   **Philosopher Profiles:** A dedicated left panel showcasing each agent with classic portrait art, bold typography, and their guiding philosophy.
*   **Real-time Code Stream:** A monospaced Emerald-on-Ebony code view tracking the analysis and build progress.
*   **Elegant Design:** Sophisticated color palette (Ancient Gold, Charcoal, Deep Ebony) and refined typography (Optima, Baskerville, Menlo).

It stays hidden until a task starts. Press `Ctrl+C` to stop it later.

---

## 🖥️ Using Athenae in Claude Desktop (the App)

This is the easiest way to use Athenae — just open Claude and talk to it naturally.

### First Time Setup
After running `setup_athenae.py`, **restart Claude Desktop completely** (quit and reopen). Claude will then have Athenae's tools loaded and ready.

> **How to check it worked:** In a Claude Desktop chat, type: *"What Athenae tools do you have?"* — Claude should list `run_symposium`, `apply_files`, `get_sessions`, `rollback`, and `resume`.

### What to Say

**To build something new:**
> *"Use Athenae to build me a login page with email and password fields."*
> *"Athenae, create a Python script that reads a CSV and outputs a summary."*

Claude will run the full multi-agent pipeline and tell you where the files were saved (e.g. `output/abc12345/`).

**To apply the generated files to your project:**
> *"Apply the files from session abc12345 to my project at ~/Documents/MyApp."*

This copies the generated code directly into your project folder.

**To see your past sessions:**
> *"Show me my recent Athenae sessions."*

**To undo the last changes:**
> *"Roll back session abc12345 in ~/Documents/MyApp."*

*(Your project folder must be a git repo for rollback to work.)*

**To retry a failed build:**
> *"Resume session abc12345 — the QA stage failed last time."*

---

## 💻 Using Athenae in Claude Code (the Terminal Tool)

Claude Code works the same way — just type your request in the terminal chat window. Claude Code has Athenae's tools available and will use them when you ask.

```
> Athenae, build a REST API with two endpoints: GET /users and POST /users
> Apply the output from the last session to ./my-project
> Show me all my Athenae sessions
```

---

## 🖥️ Using Athenae from the Terminal Directly

You can also run Athenae without any AI tool, straight from your terminal:

```bash
python3 ath.py build "A to-do app with add, remove, and list commands"
python3 ath.py build --spec path/to/spec.md
python3 ath.py list
```

To undo changes, use the `rollback` command via Claude, or run `git restore` in your project directory.

---

## 🏛️ Meet the Agents

Each time you run a task, seven specialists work in sequence:

| Agent | Role |
|---|---|
| **Aristotle** (Complexity) | Sizes up your request — simple fix or big build? |
| **Heraclitus** (Research) | Reads your existing codebase to understand the current state |
| **Euclid** (Scope) | Draws the exact boundaries — what changes, what stays untouched |
| **Plato** (Plan) | Writes the blueprint — the full plan before any code is touched |
| **Pythagoras** (Build) | Constructs the actual code |
| **Diogenes** (QA) | Reviews and stress-tests the output — the adversarial gatekeeper |
| **Epicurus** (Retro) | Summarises what was built and checks everything is coherent |

---

## 🆘 Troubleshooting

**Claude Desktop doesn't see Athenae tools after setup.**
Make sure you fully quit and restarted Claude Desktop (not just closed the window). Then try asking: *"What tools do you have?"*

**The live view isn't showing up.**
Run `python3 athenae_live.py` in a separate terminal window. It only appears when an agent is actively working on a task.

**Rollback says "not a git repo".**
Your project folder needs to be initialised with git. Run `git init` inside it, then try again.

**A build failed mid-way.**
Use the `resume` command — it replays the Research/Scope/Plan context and tries the Build stage again without starting from scratch.
> *"Resume session abc12345"*

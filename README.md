# 🏛️ Athenae: Your AI Software Symphony

Welcome to **Athenae**, a system that turns your ideas into high-quality code using a "Symposium" of AI agents. Instead of just one AI trying to do everything, Athenae uses a team of specialized Greek Philosophers—each an expert in one part of the software process.

---

## 🚀 Quick Start (Layman's Guide)

If you've just downloaded Athenae, you only need to do two things to get started.

### 1. One-Click Setup
Open your terminal in this folder and run:
```bash
python3 setup_athenae.py
```
This automatically connects Athenae to your favorite AI tools (**Gemini CLI**, **Claude Code**, and **Google Antigravity**) and installs the helper commands.

### 2. Start the "Live" Experience
To see the philosophers appear on your screen while they work, run:
```bash
python3 athenae_live.py &
```
*(You can keep this running in the background. It will only show up when an agent is actually working. You'll see their real-time output stream directly under their portraits!)*

---

## 🛠️ How to Use It

Once you're set up, you can talk to your AI agents (Gemini, Claude, or Antigravity) and give them "Athenae" commands.

### Inside Gemini or Claude:
*   **"Athenae, build [my idea]"**: Starts the full pipeline. You'll see the philosophers cycle through their roles in the **Symposium**.
*   **"Athenae, list"**: Shows you all your previous coding sessions and their status.
*   **"Athenae, apply [id]"**: Once you're happy with what the agents built, this command moves the code into your actual project folder.

### From your Terminal:
We've created a simple shortcut called `ath`. You can use it anytime:
*   `./ath.py list` — See what your agents have been up to.
*   `./ath.py build "My project idea"` — Start a new build immediately.

---

## 🏛️ Meet the Orchestrators

When you start a task, you'll see these philosophers appear on your screen:

1.  **Aristotle (Complexity)**: First, he analyzes your request to see how difficult it is.
2.  **Thales (Research)**: He hunts through your existing code to understand how things work.
3.  **Parmenides (Scope)**: He draws the boundaries—deciding exactly what needs to be changed.
4.  **Plato (Plan)**: He creates the "Ideal Form" (the blueprint) for the code.
5.  **Archimedes (Build)**: The engineer who actually writes the code blocks.
6.  **Socrates (QA)**: The "Gadfly" who tests the code and asks, "Are you sure this works?"
7.  **Epicurus (Retro)**: He summarizes the final results and ensures everything is perfect.

---

## 🆘 Troubleshooting & Rollback

**"I don't like what it built!"**
No problem. Since Athenae uses Git, you can undo any changes easily:
`./ath.py undo [session_id]`

**"The UI isn't showing up."**
Make sure you have `athenae_live.py` running in a separate terminal window. It stays hidden until an agent starts a task.

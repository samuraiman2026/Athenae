#!/usr/bin/env python3
"""
Athenae — start here.

  python athenae.py                           interactive: prompts for your task
  python athenae.py "build a todo API"        runs directly
  python athenae.py "build a todo API" "use FastAPI and Postgres"   with context
"""

# ─── install deps before any project imports ──────────────────────────────────
import sys, os, subprocess

def _ensure_deps():
    try:
        import fastapi, uvicorn, langgraph, langchain_google_genai, dotenv
    except ImportError:
        print("\n  Installing dependencies (first run only, takes ~30s)...")
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r",
             os.path.join(os.path.dirname(os.path.abspath(__file__)), "requirements.txt"), "-q"],
            stdout=subprocess.DEVNULL,
        )
        if result.returncode != 0:
            print("\n  Install failed. Try manually:\n    pip install -r requirements.txt\n")
            sys.exit(1)
        print("  Done. Starting...\n")
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])

_ensure_deps()

# ─── rest of imports (deps guaranteed above) ──────────────────────────────────
import time, json, textwrap, threading, urllib.request, urllib.error

PORT = 8765
W    = 56  # output card width

AGENT_LABELS = {
    "Research": "ARISTOTLE   Research",
    "Scope":    "EUCLID      Scope   ",
    "Plan":     "PLATO       Plan    ",
    "Build":    "ARCHIMEDES  Build   ",
    "QA":       "DIOGENES    QA      ",
    "Retro":    "PLATO       Retro   ",
    "Agora":    "PLATO       Pivot   ",
}

STAGE_ORDER = ["Research", "Scope", "Plan", "Build", "QA", "Retro"]


# ─── first-run: check and save API key ────────────────────────────────────────
def _ensure_api_key():
    from dotenv import load_dotenv
    load_dotenv()
    if os.getenv("GOOGLE_API_KEY"):
        return

    _header()
    print("  Before you can run the Symposium, Athenae needs a Gemini API key.")
    print("  It's free — takes about 30 seconds to get one:\n")
    print("  → https://aistudio.google.com/app/apikey\n")
    key = input("  Paste your key here: ").strip()
    if not key:
        print("\n  No key entered. Exiting.\n")
        sys.exit(1)

    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    with open(env_path, "w") as f:
        f.write(f"GOOGLE_API_KEY={key}\n")
    os.environ["GOOGLE_API_KEY"] = key
    print("\n  Key saved to .env — you won't be asked again.\n")


# ─── server ───────────────────────────────────────────────────────────────────
def _start_server():
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=PORT, log_level="critical")

def _wait_for_server(timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/docs", timeout=1)
            return True
        except Exception:
            time.sleep(0.3)
    return False


# ─── streaming + rendering ────────────────────────────────────────────────────
def _stream(task, context="", pivot=""):
    payload = {"task": task, "context": context}
    if pivot:
        payload["pivot_msg"] = pivot

    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/symposium/stream",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req) as resp:
            for raw in resp:
                line = raw.decode().strip()
                if not line.startswith("data:"):
                    continue
                try:
                    event = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                _render(event)
    except urllib.error.URLError as e:
        print(f"\n  Connection error: {e}\n")
        sys.exit(1)


def _render(ev):
    t = ev.get("event")

    if t == "session_start":
        sid = ev.get("session_id", "")
        print(f"  session: {sid}\n")

    elif t == "stage_update":
        node     = ev.get("node", "")
        label    = AGENT_LABELS.get(node, node)
        content  = (ev.get("content") or {}).get("content", "")
        approved = ev.get("is_approved")
        attempts = ev.get("qa_attempts")

        print(f"  ┌─ {label} {'─' * (W - len(label) - 1)}┐")

        if content:
            for paragraph in content.split("\n"):
                paragraph = paragraph.strip()
                if not paragraph:
                    print("  │")
                    continue
                for line in textwrap.wrap(paragraph, width=W - 2) or [""]:
                    print(f"  │  {line}")

        if approved is not None:
            verdict = "✓  approved" if approved else "✗  blocked"
            suffix  = f"  (attempt {attempts}/3)" if attempts else ""
            print(f"  │")
            print(f"  │  {verdict}{suffix}")

        print(f"  └{'─' * (W + 2)}┘\n")

    elif t == "complete":
        sid = ev.get("session_id", "")
        print("  ─" * 30)
        print(f"\n  Symposium complete.")
        print(f"  Full log: http://127.0.0.1:{PORT}/symposium/codex/{sid}\n")

    elif t == "error":
        print(f"\n  Error: {ev.get('detail')}\n")


# ─── pipeline progress bar ────────────────────────────────────────────────────
def _progress(active_stage: str):
    parts = []
    found = False
    for s in STAGE_ORDER:
        if s == active_stage:
            parts.append(f"[{s}]")
            found = True
        elif not found:
            parts.append(f"✓{s}")
        else:
            parts.append(s)
    print("  " + "  →  ".join(parts) + "\n")


# ─── header ───────────────────────────────────────────────────────────────────
def _header():
    print()
    print("  ┌──────────────────────────────────────┐")
    print("  │   A T H E N A E                      │")
    print("  │   The Vibe Coder's Symposium          │")
    print("  └──────────────────────────────────────┘")
    print()


# ─── main ─────────────────────────────────────────────────────────────────────
def main():
    _ensure_api_key()
    _header()

    args = sys.argv[1:]

    if args:
        task    = args[0]
        context = args[1] if len(args) > 1 else ""
        pivot   = args[2] if len(args) > 2 else ""
    else:
        print("  What do you want to build?")
        task = input("  > ").strip()
        if not task:
            sys.exit(0)
        print()
        print("  Any extra context? (stack preferences, constraints, etc.)")
        print("  Press enter to skip.")
        context = input("  > ").strip()
        pivot   = ""
        print()

    print(f"  Task: {task}")
    if context:
        print(f"  Context: {context}")
    print()
    print("  Starting the Symposium...\n")

    thread = threading.Thread(target=_start_server, daemon=True)
    thread.start()

    if not _wait_for_server():
        print("  The server didn't start in time.")
        print("  Try running manually: uvicorn main:app\n")
        sys.exit(1)

    _stream(task, context, pivot)


if __name__ == "__main__":
    main()

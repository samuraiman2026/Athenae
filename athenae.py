#!/usr/bin/env python3
"""
Athenae — start here.

  python athenae.py                                    interactive prompts
  python athenae.py "add dark mode"                    direct task
  python athenae.py "add dark mode" --dir ./my-app     with existing codebase
  python athenae.py "fix this bug"  --file ./api.py    with a single file
  python athenae.py "add dark mode" --dir ./my-app --context "keep it minimal"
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

# ─── rest of imports ──────────────────────────────────────────────────────────
import argparse, time, json, textwrap, threading, urllib.request, urllib.error

PORT = 8765
W    = 56

AGENT_LABELS = {
    "Complexity": "ARISTOTLE   Analyze ",
    "Research":   "HERACLITUS  Research",
    "Scope":      "EUCLID      Scope   ",
    "Plan":       "PLATO       Plan    ",
    "Build":      "PYTHAGORAS  Build   ",
    "QA":         "DIOGENES    QA      ",
    "Retro":      "PLATO       Retro   ",
    "Agora":      "PLATO       Pivot   ",
}

STAGE_ORDER = ["Complexity", "Research", "Scope", "Plan", "Build", "QA", "Retro"]

# Files to read when scanning a directory
_CODE_EXTS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs",
    ".html", ".css", ".scss", ".svelte", ".vue",
    ".go", ".rs", ".java", ".rb", ".php", ".cs", ".swift", ".kt",
    ".json", ".yaml", ".yml", ".toml", ".sql", ".sh",
    ".md", ".txt",
}

# Directories to always skip
_SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".venv", "venv", "env",
    ".next", "dist", "build", ".cache", "coverage", "logs",
    ".idea", ".vscode", "target", "bin", "obj", ".pytest_cache",
    "icons", "images", "assets", "fonts",
}

_MAX_FILE_BYTES  = 30_000   # 30 KB per file
_MAX_TOTAL_BYTES = 120_000  # 120 KB total across all files


# ─── code ingestion ───────────────────────────────────────────────────────────

def _read_file(path: str) -> str:
    """Read a single file and format it for the agents."""
    path = os.path.expanduser(os.path.abspath(path))
    if not os.path.isfile(path):
        print(f"\n  File not found: {path}\n")
        sys.exit(1)

    with open(path, "r", errors="replace") as f:
        content = f.read()

    name = os.path.basename(path)
    kb   = len(content) / 1024
    print(f"  Loading: {name}  ({kb:.1f} KB)")

    if len(content) > _MAX_FILE_BYTES:
        content = content[:_MAX_FILE_BYTES] + f"\n\n... [truncated at 30 KB — {name} continues]"

    return f"=== FILE: {name} ===\n\n{content}\n\n=== END: {name} ==="


def _read_dir(dirpath: str) -> str:
    """Read all code files in a directory and format them for the agents."""
    dirpath = os.path.expanduser(os.path.abspath(dirpath))
    if not os.path.isdir(dirpath):
        print(f"\n  Directory not found: {dirpath}\n")
        sys.exit(1)

    collected = []
    total_bytes = 0
    skipped = []

    for root, dirs, files in os.walk(dirpath):
        # Prune skipped directories in-place so os.walk doesn't descend into them
        dirs[:] = sorted(
            d for d in dirs
            if d not in _SKIP_DIRS and not d.startswith(".")
        )

        for fname in sorted(files):
            _, ext = os.path.splitext(fname)
            if ext.lower() not in _CODE_EXTS and fname not in ("Makefile", "Dockerfile"):
                continue

            fpath = os.path.join(root, fname)
            rel   = os.path.relpath(fpath, dirpath)

            try:
                with open(fpath, "r", errors="replace") as f:
                    content = f.read()
            except Exception:
                continue

            if total_bytes + len(content) > _MAX_TOTAL_BYTES:
                skipped.append(rel)
                continue

            if len(content) > _MAX_FILE_BYTES:
                content = content[:_MAX_FILE_BYTES] + f"\n... [truncated at 30 KB]"

            collected.append((rel, content))
            total_bytes += len(content)

    if not collected:
        print(f"\n  No code files found in: {dirpath}\n")
        sys.exit(1)

    # Print summary
    dirname = os.path.basename(dirpath)
    print(f"  Loading: {dirname}/  ({len(collected)} files, {total_bytes/1024:.0f} KB)")
    for rel, content in collected:
        lines = content.count("\n")
        print(f"    ├── {rel}  ({lines} lines)")
    if skipped:
        print(f"    └── skipped {len(skipped)} file(s) — over size limit")

    # Format for agents
    parts = [f"=== EXISTING CODEBASE: {dirname}/ ===\n"]
    for rel, content in collected:
        parts.append(f"\n{'─'*3} {rel} {'─'*3}\n{content}")
    parts.append(f"\n\n=== END CODEBASE ({len(collected)} files) ===")

    return "\n".join(parts)


def _build_context(code_context: str, manual_context: str) -> str:
    """Merge code context and any manual context the user typed."""
    parts = []
    if code_context:
        parts.append(code_context)
    if manual_context:
        parts.append(f"Additional instructions: {manual_context}")
    return "\n\n".join(parts)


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

def _stream(task, context="", code_context="", pivot="", resume=None, output_dir=None, pause=False, model="auto"):
    payload = {"task": task, "context": context}
    if code_context:
        payload["code_context"] = code_context
    if pivot:
        payload["pivot_msg"] = pivot
    if resume:
        payload["resume_session_id"] = resume
    if output_dir:
        payload["output_dir"] = output_dir
    if pause:
        payload["interactive"] = True
    if model:
        payload["model"] = model

    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/symposium/stream",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    return _process_stream(req)


def _process_stream(req):
    result = {"session_id": None, "output_dir": None, "output_files": []}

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
                
                t = event.get("event")
                if t == "session_start":
                    result["session_id"] = event.get("session_id")
                elif t == "files_written":
                    result["output_dir"] = event.get("output_dir")
                    result["output_files"].extend(event.get("files", []))
                elif t == "waiting_for_feedback":
                    sid = event.get("session_id")
                    print(f"  [PAUSED] Inject feedback or press Enter to continue...")
                    try:
                        feedback = input("  > ").strip()
                    except (EOFError, KeyboardInterrupt):
                        feedback = ""
                    
                    print("\n  Resuming...\n")
                    resume_req = urllib.request.Request(
                        f"http://127.0.0.1:{PORT}/symposium/resume",
                        data=json.dumps({"session_id": sid, "feedback": feedback}).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    # Recurse to process the rest of the stream
                    sub_res = _process_stream(resume_req)
                    # Merge results
                    if sub_res["output_dir"]:
                        result["output_dir"] = sub_res["output_dir"]
                    result["output_files"].extend(sub_res["output_files"])
                    
    except urllib.error.URLError as e:
        print(f"\n  Connection error: {e}\n")
        sys.exit(1)

    return result


def _apply_files(output_dir, files, target_dir):
    """Copy written files from output_dir into target_dir, preserving relative paths."""
    import shutil
    applied = []
    for rel_path in files:
        src = os.path.join(output_dir, rel_path)
        dst = os.path.join(target_dir, rel_path)
        dir_path = os.path.dirname(dst)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        shutil.copy2(src, dst)
        applied.append(rel_path)
    return applied


def _git_commit_push(target_dir, files, session_id):
    """Stage the applied files, commit with the session task as message, and push."""
    task = ""
    meta_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", session_id, "session.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path) as f:
                task = json.load(f).get("task", "")
        except Exception:
            pass
    msg = f"Athenae: {task[:72]}" if task else f"Athenae session {session_id}"

    abs_files = [os.path.join(target_dir, f) for f in files]
    for step, cmd in [
        ("git add",    ["git", "add"]    + abs_files),
        ("git commit", ["git", "commit", "-m", msg]),
        ("git push",   ["git", "push"]),
    ]:
        r = subprocess.run(cmd, cwd=target_dir, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"  {step} failed: {r.stderr.strip()}\n")
            return False
    return True


def _rollback(session_id, target_dir):
    """Restore files from a session's output folder using git restore."""
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", session_id)
    if not os.path.exists(out_dir):
        print(f"\n  No output found for session {session_id}.\n")
        sys.exit(1)

    files = []
    for root, _, fnames in os.walk(out_dir):
        for fname in fnames:
            files.append(os.path.relpath(os.path.join(root, fname), out_dir))

    if not files:
        print(f"\n  No files found in output/{session_id}/.\n")
        sys.exit(1)

    print(f"\n  Rolling back {len(files)} file(s) in {target_dir}/\n")
    abs_files = [os.path.join(target_dir, f) for f in files]
    r = subprocess.run(["git", "restore"] + abs_files, cwd=target_dir, capture_output=True, text=True)
    if r.returncode == 0:
        for f in files:
            print(f"  ✓  {f}")
        print()
    else:
        print(f"  git restore failed: {r.stderr.strip()}")
        print(f"  Run manually in {target_dir}/:")
        print(f"    git restore {' '.join(files)}\n")
        sys.exit(1)


def _render(ev):
    t = ev.get("event")

    if t == "session_start":
        print(f"  session: {ev.get('session_id', '')}\n")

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
            print(f"  │\n  │  {verdict}{suffix}")
        print(f"  └{'─' * (W + 2)}┘\n")

    elif t == "files_written":
        files   = ev.get("files", [])
        out_dir = ev.get("output_dir", "output/…")
        label   = f"PYTHAGORAS  Files   "
        print(f"  ┌─ {label} {'─' * (W - len(label) - 1)}┐")
        for fp in files:
            print(f"  │  {out_dir}/{fp}")
        print(f"  └{'─' * (W + 2)}┘\n")

    elif t == "complete":
        sid = ev.get("session_id", "")
        print("  " + "─" * 58)
        print(f"\n  Symposium complete.")
        print(f"  Full log: http://127.0.0.1:{PORT}/symposium/codex/{sid}\n")

    elif t == "error":
        error_type = ev.get("error_type", "")
        detail     = ev.get("detail", "unknown error")
        sid        = ev.get("session_id", "")
        prefix     = f"[{error_type}] " if error_type else ""
        suffix     = f"  (session: {sid})" if sid else ""
        print(f"\n  Error: {prefix}{detail}{suffix}\n")


# ─── header ───────────────────────────────────────────────────────────────────

def _header():
    G = "\033[32m"
    R = "\033[31m"
    W = "\033[37m"
    Z = "\033[0m"
    
    banner = f"""
{G} ____________________________________________________________
 /   ______________________________________________________   \\
|   |                                                      |   |
|   |{R}               🏛️   A T H E N A E   🏛️                {G}|   |
|   |{W}               The Vibe Coder's Symposium             {G}|   |
|   |______________________________________________________|   |
 \____________________________________________________________/
    ||                                                    ||
    ||{R}  Heraclitus  {G}─────>{R}   Euclid   {G}─────>{R}  Pythagoras   {G}||
    ||{W}     (Res)             (Scope)            (Build)     {G}||
    ||{G}       ^                                     │        ||
    ||{G}       │             {R}[ PLATO ]{G}               v        ||
    ||{R}     Retro    {G}<─────{R}  [ GATE ]  {G}<─────{R}   Diogenes     {G}||
    ||{W}    (Assess)          (Admin)              (QA)       {G}||
    ||____________________________________________________||
{Z}"""
    print(banner)


# ─── argument parsing ─────────────────────────────────────────────────────────

def _parse_args():
    p = argparse.ArgumentParser(
        prog="athenae",
        description="The Vibe Coder's Symposium",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  python athenae.py
  python athenae.py "add dark mode"
  python athenae.py --spec product_idea.md
  python athenae.py "add dark mode" --dir ./my-app
  python athenae.py "fix the auth bug" --file ./src/auth.py
  python athenae.py "add tests" --dir ./src --context "use pytest"
        """
    )
    p.add_argument("task",      nargs="?", default=None,  help="What to do")
    p.add_argument("--dir",  "-d", metavar="PATH", default=None, help="Existing codebase directory")
    p.add_argument("--file", "-f", metavar="PATH", default=None, help="Existing code file")
    p.add_argument("--spec", "-s", metavar="PATH", default=None, help="Path to a file containing the task description")
    p.add_argument("--context", "-c", metavar="TEXT", default="", help="Extra instructions")
    p.add_argument("--pivot",   "-p", metavar="MSG",        default="",   help="Pivot message")
    p.add_argument("--resume",   "-r", metavar="SESSION_ID", default=None, help="Resume a previous session, replaying its context and starting fresh from Build")
    p.add_argument("--pause",         action="store_true",                 help="Human-in-the-loop: pause at each stage boundary for feedback")
    p.add_argument("--model",   "-m", choices=["auto", "fast", "pro"], default="auto", help="Model strategy: auto (dynamic), fast (flash), or pro (pro only)")
    p.add_argument("--rollback",       metavar="SESSION_ID", default=None, help="Undo files applied from a session (uses git restore)")
    p.add_argument("--output",   "-o", metavar="PATH",       default=None, help="Directory to write generated files into (default: output/<session_id>/)")
    p.add_argument("--debug",          action="store_true",                 help="Enable verbose debug logging")
    return p.parse_args()


# ─── main ─────────────────────────────────────────────────────────────────────

def main():
    _ensure_api_key()
    _header()

    args = _parse_args()

    # ── rollback: no server needed, exit after ──
    if args.rollback:
        target_dir = os.path.expanduser(os.path.abspath(args.dir)) if args.dir else os.getcwd()
        _rollback(args.rollback, target_dir)
        sys.exit(0)

    if args.debug:
        import logging
        logging.basicConfig(
            level=logging.DEBUG,
            format="%(asctime)s %(name)-20s %(levelname)-8s %(message)s",
            datefmt="%H:%M:%S",
        )
        print("  [debug mode enabled]\n")

    resume = args.resume

    # ── if resuming, show the original session's task as the default ──
    if resume and not args.task:
        meta_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", resume, "session.json")
        original_task = ""
        if os.path.exists(meta_path):
            try:
                with open(meta_path) as f:
                    original_task = json.load(f).get("task", "")
            except Exception:
                pass
        if original_task:
            print(f"  Resuming session: {resume}")
            print(f"  Original task:    {original_task}")
            print(f"  Focus? (press enter to keep original task, or describe what to fix)")
            override = input("  > ").strip()
            print()
            args.task = override if override else original_task
        else:
            print(f"  Session {resume} not found. Check the ID and try again.\n")
            sys.exit(1)

    # ── gather task ──
    task = args.task
    if args.spec:
        spec_path = os.path.expanduser(os.path.abspath(args.spec))
        if not os.path.isfile(spec_path):
            print(f"\n  Spec file not found: {spec_path}\n")
            sys.exit(1)
        with open(spec_path, "r", errors="replace") as f:
            task = f.read().strip()
        print(f"  Loaded task from spec: {args.spec}")

    if not task:
        print("  What do you want to do?")
        task = input("  > ").strip()
        if not task:
            sys.exit(0)
        print()

    # ── gather code context ──
    code_context = ""

    if args.file:
        print()
        code_context = _read_file(args.file)
        print()
    elif args.dir:
        print()
        code_context = _read_dir(args.dir)
        print()
    else:
        # Interactive: ask if there's existing code
        print("  Existing code? Enter a file or folder path, or press enter to skip.")
        path = input("  > ").strip()
        print()
        if path:
            path = os.path.expanduser(path)
            if os.path.isfile(path):
                code_context = _read_file(path)
            elif os.path.isdir(path):
                code_context = _read_dir(path)
            else:
                print(f"  Path not found: {path} — continuing without code context.\n")

    # ── gather manual context ──
    manual_context = args.context
    if not manual_context and not args.file and not args.dir:
        print("  Any extra instructions? (stack preferences, constraints, etc.) Press enter to skip.")
        manual_context = input("  > ").strip()
        print()

    pivot = args.pivot

    # ── confirm and run ──
    print(f"  Task: {task}")
    if manual_context:
        print(f"  Context: {manual_context}")
    print()
    print("  Starting the Symposium...\n")

    thread = threading.Thread(target=_start_server, daemon=True)
    thread.start()

    if not _wait_for_server():
        print(f"  The server didn't start in time (port {PORT}).")
        print(f"  Is something already running on :{PORT}? Try: lsof -i :{PORT}")
        print(f"  Or start manually: uvicorn main:app --port {PORT}\n")
        sys.exit(1)

    if resume:
        print(f"  Resuming session {resume} — replaying Research/Scope/Plan context, rebuilding from Build.\n")

    output_dir = os.path.expanduser(args.output) if args.output else None
    if output_dir:
        print(f"  Output directory: {output_dir}\n")

    try:
        result = _stream(task, manual_context, code_context, pivot, resume, output_dir, args.pause, args.model)
    except KeyboardInterrupt:
        print("\n\n  Symposium interrupted.\n")
        sys.exit(0)

    # ── offer to apply generated files to the source project ──
    target_dir = os.path.expanduser(os.path.abspath(args.dir)) if args.dir else None
    if target_dir and result and result["output_files"]:
        out_dir = result["output_dir"]
        files   = result["output_files"]
        print(f"  Apply {len(files)} generated file(s) to {target_dir}/? [y/N]")
        for f in files:
            print(f"    {f}")
        try:
            answer = input("\n  > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        print()
        if answer == "y":
            try:
                applied = _apply_files(out_dir, files, target_dir)
                print(f"  Applied {len(applied)} file(s):")
                for f in applied:
                    print(f"    ✓  {target_dir}/{f}")
                print()
            except Exception as e:
                print(f"  Apply failed: {e}\n")
                applied = []

            if applied:
                sid = result.get("session_id", "")
                print(f"  Commit and push? [y/N]")
                print(f"  (to undo later: python athenae.py --rollback {sid} --dir {target_dir})")
                try:
                    commit_answer = input("\n  > ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    commit_answer = ""
                print()
                if commit_answer == "y":
                    if _git_commit_push(target_dir, applied, sid):
                        print(f"  Committed and pushed.\n")


if __name__ == "__main__":
    main()

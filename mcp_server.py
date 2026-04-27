#!/usr/bin/env python3
"""
Athenae MCP Server — exposes the Symposium pipeline as MCP tools.

Register with Claude Code:
  claude mcp add athenae python3 /absolute/path/to/athenae/mcp_server.py

Register with Gemini CLI (~/.gemini/settings.json):
  {
    "mcpServers": {
      "athenae": {
        "command": "python3",
        "args": ["/absolute/path/to/athenae/mcp_server.py"]
      }
    }
  }
"""

import asyncio
import logging
import os
import subprocess
import sys
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

server = Server("athenae")

# ─── code ingestion (mirrors athenae.py) ──────────────────────────────────────

_CODE_EXTS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs",
    ".html", ".css", ".scss", ".svelte", ".vue",
    ".go", ".rs", ".java", ".rb", ".php", ".cs", ".swift", ".kt",
    ".json", ".yaml", ".yml", ".toml", ".sql", ".sh", ".md", ".txt",
}
_SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".venv", "venv", "env",
    ".next", "dist", "build", ".cache", "coverage", "logs",
    ".idea", ".vscode", "target", "bin", "obj", ".pytest_cache",
    "icons", "images", "assets", "fonts",
}
_MAX_FILE_BYTES  = 30_000
_MAX_TOTAL_BYTES = 120_000


def _read_dir(dirpath: str) -> str:
    dirpath = os.path.expanduser(os.path.abspath(dirpath))
    if not os.path.isdir(dirpath):
        return ""
    collected, total_bytes = [], 0
    for root, dirs, files in os.walk(dirpath):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith("."))
        for fname in sorted(files):
            _, ext = os.path.splitext(fname)
            if ext.lower() not in _CODE_EXTS and fname not in ("Makefile", "Dockerfile"):
                continue
            fpath = os.path.join(root, fname)
            rel   = os.path.relpath(fpath, dirpath)
            try:
                content = open(fpath, "r", errors="replace").read()
            except Exception:
                continue
            if total_bytes + len(content) > _MAX_TOTAL_BYTES:
                continue
            if len(content) > _MAX_FILE_BYTES:
                content = content[:_MAX_FILE_BYTES] + "\n... [truncated]"
            collected.append((rel, content))
            total_bytes += len(content)
    if not collected:
        return ""
    dirname = os.path.basename(dirpath)
    parts = [f"=== EXISTING CODEBASE: {dirname}/ ===\n"]
    for rel, content in collected:
        parts.append(f"\n{'─'*3} {rel} {'─'*3}\n{content}")
    parts.append(f"\n\n=== END CODEBASE ({len(collected)} files) ===")
    return "\n".join(parts)


def _ensure_live_view():
    """Starts athenae_live.py if it is not already running."""
    try:
        # Simple check for the process name
        output = subprocess.check_output(["pgrep", "-f", "athenae_live.py"]).decode()
        if output.strip():
            return # Already running
    except subprocess.CalledProcessError:
        pass # Not running

    # Start it in the background
    live_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "athenae_live.py")
    if os.path.exists(live_script):
        # We use a subprocess that survives after the MCP server might close
        # but is detached. On Darwin/Linux, nohup or simple background works.
        subprocess.Popen([sys.executable, live_script], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL,
                         start_new_session=True)

# ─── pipeline runner ──────────────────────────────────────────────────────────

async def _run_pipeline(
    task: str,
    dir: str = "",
    context: str = "",
    output_dir: str = "",
    start_stage: str = None,
    resume_stage_results: dict = None,
    resume_hashed_logs: list = None,
) -> dict:
    from graph import app_graph
    from state import Stage, COMMENTARY
    from codex_handler import CodexHandler
    from langchain_core.messages import HumanMessage

    _ensure_live_view()
    session_id   = uuid4().hex[:8]
    code_context = _read_dir(dir) if dir else ""
    task_msg     = f"Task: {task}" + (f"\nContext: {context}" if context else "")

    codex = CodexHandler(session_id=session_id)
    codex.save_session_meta(task=task)

    initial_state = {
        "session_id":      session_id,
        "messages":        [HumanMessage(content=task_msg)],
        "code_context":    code_context,
        "current_stage":   Stage.COMPLEXITY,
        "pivot_requested": False,
        "stage_results":   resume_stage_results or {},
        "hashed_logs":     resume_hashed_logs   or [],
        "start_stage":     start_stage,
        "output_dir":      output_dir or None,
    }

    stages_done, output_files = [], []

    print(f"Debug: Initializing pipeline for session {session_id}...")
    config = {"recursion_limit": 50, "configurable": {"thread_id": session_id}}
    current_input = initial_state

    while True:
        async for chunk in app_graph.astream(current_input, config=config):
            for node_name, node_output in chunk.items():
                if node_name == "Human_Gate":
                    continue

                if "current_stage" in node_output:
                    # Clean the stage name (e.g. Stage.RESEARCH -> RESEARCH)
                    stage_raw = str(node_output["current_stage"])
                    stage = stage_raw.split('.')[-1] if '.' in stage_raw else stage_raw
                    
                    print(f"Debug: Entering stage {stage}...")
                    stages_done.append(stage_raw)
                    # --- BROADCAST STAGE ---
                    try:
                        state_file = os.path.join(os.path.dirname(__file__), ".athenae_state.json")
                        
                        # Extract last message content for "real output"
                        msgs = node_output.get("messages", [])
                        output_text = ""
                        if msgs:
                            last_msg = msgs[-1]
                            content = getattr(last_msg, "content", "")
                            if isinstance(content, str):
                                output_text = content
                            elif isinstance(content, list):
                                output_text = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
                            else:
                                output_text = str(content)

                        with open(state_file, "w") as f:
                            import json
                            json.dump({
                                "stage": stage, 
                                "session_id": session_id, 
                                "active": True,
                                "speech": COMMENTARY.get(stage, "The Symposium is in session..."),
                                "output": output_text
                            }, f)
                    except:
                        pass
                    # -----------------------
                if node_name == "Codex_Commit":
                    output_files.extend(node_output.get("output_files", []))

        # Check for interrupts
        snapshot = await app_graph.aget_state(config)
        if not snapshot.next:
            break
        
        if "Human_Gate" in snapshot.next:
            # MCP server is currently non-interactive, so we auto-resume
            current_input = None
        else:
            break

    # Clear state when done
    try:
        state_file = os.path.join(os.path.dirname(__file__), ".athenae_state.json")
        with open(state_file, "w") as f:
            import json
            json.dump({"active": False}, f)
    except:
        pass

    codex.complete_session()

    logs       = codex.get_logs()
    retro_logs = [l for l in logs if l["content"]["stage"] == "Retro"]
    retro_text = retro_logs[-1]["content"]["data"]["output"] if retro_logs else ""
    out_dir    = output_dir or os.path.join("output", session_id)

    return {
        "session_id":   session_id,
        "stages":       list(dict.fromkeys(stages_done)),
        "output_files": output_files,
        "output_dir":   out_dir,
        "retro":        retro_text,
    }


def _format_result(r: dict) -> str:
    lines = [
        f"Session: {r['session_id']}",
        f"Stages:  {', '.join(r['stages'])}",
    ]
    if r["output_files"]:
        lines.append(f"\nFiles written to {r['output_dir']}/:")
        # Show unique files only
        for f in sorted(list(set(r["output_files"]))):
            lines.append(f"  • {f}")
    else:
        lines.append("\nNo named code blocks found in Build output.")
    if r["retro"]:
        lines.append(f"\nRetro summary:\n{r['retro'][:800]}")
    return "\n".join(lines)


# ─── tool implementations ─────────────────────────────────────────────────────

def _apply_files(session_id: str, target_dir: str) -> str:
    import shutil
    out_dir    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", session_id)
    target_dir = os.path.expanduser(os.path.abspath(target_dir))

    if not os.path.exists(out_dir):
        return f"No output found for session {session_id}."

    files = []
    for root, _, fnames in os.walk(out_dir):
        for fname in fnames:
            files.append(os.path.relpath(os.path.join(root, fname), out_dir))

    if not files:
        return f"No files in output/{session_id}/."

    applied = []
    for rel in files:
        src      = os.path.join(out_dir, rel)
        dst      = os.path.join(target_dir, rel)
        dir_path = os.path.dirname(dst)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        shutil.copy2(src, dst)
        applied.append(rel)

    return f"Applied {len(applied)} file(s) to {target_dir}/:\n" + "\n".join(f"  ✓ {f}" for f in applied)


def _get_sessions() -> str:
    from codex_handler import CodexHandler
    sessions = CodexHandler.list_sessions()
    if not sessions:
        return "No sessions found."
    lines = []
    for s in sessions[:15]:
        status = "✓" if s.get("completed") else "…"
        lines.append(f"{status}  {s.get('session_id','')}  {s.get('started_at','')[:10]}  {s.get('task','')[:60]}")
    return "\n".join(lines)


def _rollback(session_id: str, dir: str = "") -> str:
    target_dir = os.path.expanduser(os.path.abspath(dir)) if dir else os.getcwd()
    out_dir    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", session_id)

    if not os.path.exists(out_dir):
        return f"No output found for session {session_id}."

    files = []
    for root, _, fnames in os.walk(out_dir):
        for fname in fnames:
            files.append(os.path.relpath(os.path.join(root, fname), out_dir))

    if not files:
        return f"No files in output/{session_id}/."

    abs_files = [os.path.join(target_dir, f) for f in files]
    r = subprocess.run(["git", "restore"] + abs_files, cwd=target_dir, capture_output=True, text=True)
    if r.returncode == 0:
        return f"Rolled back {len(files)} file(s):\n" + "\n".join(f"  ✓ {f}" for f in files)
    return f"git restore failed: {r.stderr.strip()}\nRun manually in {target_dir}/:\n  git restore {' '.join(files)}"


# ─── MCP tool definitions ─────────────────────────────────────────────────────

@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="run_symposium",
            description=(
                "Run the full Athenae multi-agent pipeline on a task. "
                "Agents: Complexity → Research → Scope → Plan → Build → QA → Retro. "
                "Writes generated files to output/<session_id>/ by default. "
                "Returns the session_id, written files, and a retro summary."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "task":       {"type": "string", "description": "What to build or fix"},
                    "dir":        {"type": "string", "description": "Existing codebase path to include as context"},
                    "context":    {"type": "string", "description": "Extra instructions or constraints"},
                    "output_dir": {"type": "string", "description": "Where to write generated files (default: output/<session_id>/)"},
                },
                "required": ["task"],
            },
        ),
        types.Tool(
            name="apply_files",
            description=(
                "Copy files generated by a session into the target project directory. "
                "Call this after run_symposium once you're ready to apply the changes."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": {"type": "string", "description": "Session ID from run_symposium"},
                    "dir":        {"type": "string", "description": "Target project directory"},
                },
                "required": ["session_id", "dir"],
            },
        ),
        types.Tool(
            name="get_sessions",
            description="List recent Athenae sessions with their task, date, and status.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="rollback",
            description="Undo files applied from a session using git restore. Target dir must be a git repo.",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": {"type": "string", "description": "Session whose files to undo"},
                    "dir":        {"type": "string", "description": "Project directory (default: cwd)"},
                },
                "required": ["session_id"],
            },
        ),
        types.Tool(
            name="resume",
            description=(
                "Resume a previous session from the Build stage, replaying Research/Scope/Plan context. "
                "Useful when QA blocked and you want a fresh attempt."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": {"type": "string", "description": "Session to resume"},
                    "task":       {"type": "string", "description": "Override the original task (optional)"},
                    "dir":        {"type": "string", "description": "Codebase directory"},
                    "output_dir": {"type": "string", "description": "Where to write generated files"},
                },
                "required": ["session_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    try:
        result = await _dispatch(name, arguments)
    except Exception as e:
        logger.exception("Tool %s failed", name)
        result = f"Error ({type(e).__name__}): {e}"
    return [types.TextContent(type="text", text=result)]


async def _dispatch(name: str, args: dict) -> str:
    if name == "run_symposium":
        r = await _run_pipeline(
            task=args["task"],
            dir=args.get("dir", ""),
            context=args.get("context", ""),
            output_dir=args.get("output_dir", ""),
        )
        return _format_result(r)

    if name == "apply_files":
        return _apply_files(args["session_id"], args["dir"])

    if name == "get_sessions":
        return _get_sessions()

    if name == "rollback":
        return _rollback(args["session_id"], args.get("dir", ""))

    if name == "resume":
        from codex_handler import CodexHandler
        resume_data = CodexHandler.load_for_resume(args["session_id"])
        if not resume_data:
            return f"Session {args['session_id']} not found or has no stages."
        r = await _run_pipeline(
            task=args.get("task") or resume_data.get("task", ""),
            dir=args.get("dir", ""),
            output_dir=args.get("output_dir", ""),
            start_stage="Build",
            resume_stage_results=resume_data["stage_results"],
            resume_hashed_logs=resume_data["hashed_logs"],
        )
        return _format_result(r)

    return f"Unknown tool: {name}"


# ─── entrypoint ───────────────────────────────────────────────────────────────

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())

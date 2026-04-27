#!/usr/bin/env python3
import sys
import os
import subprocess

# Add project root to path to allow importing CodexHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def print_help():
    print("Athenae CLI Wrapper")
    print("Usage: ath [command]")
    print("\nCommands:")
    print("  list                       List recent Athenae sessions")
    print("  build \"task\"               Run build on a specific task")
    print("  build --spec <path>        Run build on a task description from a file")
    print("  setup                      Run the easy setup script")
    print("  gui                        (Coming Soon) Launch the Athenae dashboard")
    print("  help                       Show this message")

def list_sessions():
    try:
        from codex_handler import CodexHandler
        sessions = CodexHandler.list_sessions()
        if not sessions:
            print("No sessions found.")
            return
        
        print(f"{'Status':<8} {'ID':<10} {'Date':<12} {'Task'}")
        print("-" * 60)
        for s in sessions[:15]:
            status = "DONE" if s.get("completed") else "RUNNING"
            date = s.get('started_at', '')[:10]
            task = s.get('task', '')[:40]
            print(f"{status:<8} {s.get('session_id',''):<10} {date:<12} {task}")
    except Exception as e:
        print(f"Error loading sessions: {e}")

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
        subprocess.Popen([sys.executable, live_script], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL,
                         start_new_session=True)

def build_task(task_desc):
    import asyncio
    from mcp_server import _run_pipeline, _format_result
    _ensure_live_view()
    try:
        print(f"Starting build task: {task_desc}")
        print("Summoning the Philosophers... (this may take a minute)")
        result = asyncio.run(_run_pipeline(
            task=task_desc,
            dir=os.getcwd(),
            output_dir=os.path.join(os.getcwd(), "output", "test_build")
        ))
        print("\n--- BUILD COMPLETE ---")
        print(_format_result(result))
    except Exception as e:
        print(f"Build failed: {e}")

def main():
    if len(sys.argv) < 2:
        print_help()
        return

    cmd = sys.argv[1].lower()

    if cmd == "list":
        list_sessions()
    elif cmd == "setup":
        subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "setup_athenae.py")])
    elif cmd == "build":
        if len(sys.argv) < 3:
            print("Usage: ath build \"your task description\"")
            print("       ath build --spec path/to/spec.md")
        else:
            if sys.argv[2] in ("--spec", "-s"):
                if len(sys.argv) < 4:
                    print("Error: --spec requires a file path.")
                    return
                spec_path = os.path.expanduser(os.path.abspath(sys.argv[3]))
                if not os.path.isfile(spec_path):
                    print(f"Spec file not found: {spec_path}")
                    return
                with open(spec_path, "r") as f:
                    task_desc = f.read().strip()
            else:
                task_desc = sys.argv[2]
            build_task(task_desc)
    elif cmd == "help":
        print_help()
    elif cmd == "gui":
        print("🚀 GUI is under development. Check GUI_ROADMAP.md!")
    else:
        print(f"Unknown command: {cmd}")
        print_help()

if __name__ == "__main__":
    main()

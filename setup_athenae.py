#!/usr/bin/env python3
import os
import json
import subprocess
import sys

def get_abs_path(rel_path):
    return os.path.abspath(os.path.join(os.path.dirname(__file__), rel_path))

def setup_gemini():
    print("Checking Gemini CLI configuration...")
    settings_path = os.path.expanduser("~/.gemini/settings.json")
    server_path = get_abs_path("mcp_server.py")
    
    if not os.path.exists(settings_path):
        settings = {"mcpServers": {}}
    else:
        with open(settings_path, "r") as f:
            try:
                settings = json.load(f)
            except:
                settings = {"mcpServers": {}}

    if "mcpServers" not in settings:
        settings["mcpServers"] = {}

    settings["mcpServers"]["athenae"] = {
        "command": "python3",
        "args": [server_path]
    }

    os.makedirs(os.path.dirname(settings_path), exist_ok=True)
    with open(settings_path, "w") as f:
        json.dump(settings, f, indent=2)
    print("✅ Gemini CLI configured.")

def setup_claude():
    print("Checking Claude Code configuration...")
    server_path = get_abs_path("mcp_server.py")
    try:
        subprocess.run([
            "claude", "mcp", "add", "athenae", "-s", "user", "python3", server_path
        ], check=True, capture_output=True)
        print("✅ Claude Code configured (user scope — available in every project).")
    except Exception:
        print("⚠️  Claude Code not found or failed to configure. Skipping.")


def setup_claude_desktop():
    print("Checking Claude Desktop configuration...")
    server_path = get_abs_path("mcp_server.py")
    python_path = sys.executable

    if sys.platform == "darwin":
        config_path = os.path.expanduser(
            "~/Library/Application Support/Claude/claude_desktop_config.json"
        )
    elif sys.platform == "win32":
        config_path = os.path.join(
            os.environ.get("APPDATA", ""), "Claude", "claude_desktop_config.json"
        )
    else:
        print("⚠️  Claude Desktop setup is only supported on macOS and Windows. Skipping.")
        return

    if not os.path.exists(config_path):
        print(f"⚠️  Claude Desktop config not found at {config_path}. Is Claude Desktop installed?")
        return

    with open(config_path, "r") as f:
        try:
            config = json.load(f)
        except Exception:
            config = {}

    if "mcpServers" not in config:
        config["mcpServers"] = {}

    config["mcpServers"]["athenae"] = {
        "command": python_path,
        "args": [server_path]
    }

    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print("✅ Claude Desktop configured.")
    print("👉 Restart Claude Desktop (quit and reopen) for the changes to take effect.")

def install_skill():
    print("Installing Athenae Skill...")
    skill_path = get_abs_path("athenae.skill")
    if not os.path.exists(skill_path):
        print("⚠️  athenae.skill not found. Please package it first.")
        return
    
    try:
        subprocess.run(["gemini", "skills", "install", skill_path, "--scope", "user"], check=True)
        print("✅ Athenae Skill installed.")
        print("👉 Remember to run '/skills reload' inside Gemini CLI.")
    except Exception as e:
        print(f"⚠️  Failed to install skill: {e}")

def setup_antigravity():
    print("Checking Google Antigravity configuration...")
    settings_path = os.path.expanduser("~/.gemini/antigravity/mcp_config.json")
    server_path = get_abs_path("mcp_server.py")
    
    if not os.path.exists(settings_path):
        settings = {"mcpServers": {}}
    else:
        with open(settings_path, "r") as f:
            try:
                settings = json.load(f)
            except:
                settings = {"mcpServers": {}}

    if "mcpServers" not in settings:
        settings["mcpServers"] = {}

    settings["mcpServers"]["athenae"] = {
        "command": "python3",
        "args": [server_path]
    }

    os.makedirs(os.path.dirname(settings_path), exist_ok=True)
    with open(settings_path, "w") as f:
        json.dump(settings, f, indent=2)
    print("✅ Google Antigravity configured.")

if __name__ == "__main__":
    print("--- Athenae Easy Setup ---")
    setup_gemini()
    setup_claude()
    setup_claude_desktop()
    setup_antigravity()
    install_skill()
    print("\nAll done! You can now use Athenae in Claude Desktop, Claude Code, Gemini CLI, and Google Antigravity.")

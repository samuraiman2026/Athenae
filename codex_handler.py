import json
import logging
import os
import hashlib
from datetime import datetime
from typing import Any, Dict, List, Optional

LOG_DIR = "logs"

logger = logging.getLogger(__name__)


class CodexHandler:
    def __init__(self, session_id: str = "global", log_dir: str = LOG_DIR):
        self.session_id  = session_id
        self.session_dir = os.path.join(log_dir, session_id)
        os.makedirs(self.session_dir, exist_ok=True)
        self.log_file    = os.path.join(self.session_dir, "codex.jsonl")
        self.meta_file   = os.path.join(self.session_dir, "session.json")

    # ─── codex entries ────────────────────────────────────────────────────────

    def commit(self, stage: str, data: Dict[str, Any]) -> str:
        timestamp = datetime.now().isoformat()
        payload   = {"timestamp": timestamp, "stage": stage, "data": data}
        entry_hash = hashlib.sha256(json.dumps(payload).encode()).hexdigest()
        try:
            with open(self.log_file, "a") as f:
                f.write(json.dumps({"hash": entry_hash, "content": payload}) + "\n")
        except OSError as e:
            logger.error("Failed to write codex for session=%s stage=%s: %s", self.session_id, stage, e)
            raise
        return entry_hash

    def get_logs(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.log_file):
            return []
        logs = []
        try:
            with open(self.log_file) as f:
                for lineno, line in enumerate(f, 1):
                    if not line.strip():
                        continue
                    try:
                        logs.append(json.loads(line))
                    except json.JSONDecodeError as e:
                        logger.warning(
                            "Skipping malformed codex entry at line %d in %s: %s",
                            lineno, self.log_file, e,
                        )
        except OSError as e:
            logger.error("Failed to read codex for session=%s: %s", self.session_id, e)
        return logs

    def rollback(self, target_hash: str) -> Optional[Dict[str, Any]]:
        for log in self.get_logs():
            if log["hash"] == target_hash:
                return log["content"]["data"]
        return None

    # ─── session metadata ─────────────────────────────────────────────────────

    def save_session_meta(self, task: str):
        """Called once when a session starts."""
        meta = {
            "session_id":  self.session_id,
            "task":        task,
            "started_at":  datetime.now().isoformat(),
            "completed":   False,
            "completed_at": None,
        }
        with open(self.meta_file, "w") as f:
            json.dump(meta, f, indent=2)

    def complete_session(self):
        """Called when the pipeline finishes (success or error)."""
        if not os.path.exists(self.meta_file):
            return
        with open(self.meta_file) as f:
            meta = json.load(f)
        meta["completed"]    = True
        meta["completed_at"] = datetime.now().isoformat()
        meta["stage_count"]  = len(self.get_logs())
        with open(self.meta_file, "w") as f:
            json.dump(meta, f, indent=2)

    # ─── sessions index ───────────────────────────────────────────────────────

    @staticmethod
    def list_sessions(log_dir: str = LOG_DIR) -> List[Dict[str, Any]]:
        """Returns all session metadata, newest first."""
        sessions = []
        if not os.path.exists(log_dir):
            return sessions
        for name in os.listdir(log_dir):
            meta_path = os.path.join(log_dir, name, "session.json")
            if os.path.exists(meta_path):
                with open(meta_path) as f:
                    sessions.append(json.load(f))
        return sorted(sessions, key=lambda s: s.get("started_at", ""), reverse=True)

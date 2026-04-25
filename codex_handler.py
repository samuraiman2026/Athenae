import json
import os
import hashlib
from datetime import datetime
from typing import Any, Dict, List, Optional

class CodexHandler:
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
        self.log_file = os.path.join(self.log_dir, "athenae_codex.jsonl")

    def _generate_hash(self, data: str) -> str:
        return hashlib.sha256(data.encode()).hexdigest()

    def commit(self, stage: str, state_data: Dict[str, Any]) -> str:
        timestamp = datetime.now().isoformat()
        payload = {
            "timestamp": timestamp,
            "stage": stage,
            "data": state_data
        }
        raw_data = json.dumps(payload)
        entry_hash = self._generate_hash(raw_data)
        
        entry = {
            "hash": entry_hash,
            "content": payload
        }
        
        with open(self.log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")
            
        return entry_hash

    def get_logs(self) -> List[Dict[str, Any]]:
        logs = []
        if os.path.exists(self.log_file):
            with open(self.log_file, "r") as f:
                for line in f:
                    logs.append(json.loads(line))
        return logs

    def rollback(self, target_hash: str) -> Optional[Dict[str, Any]]:
        logs = self.get_logs()
        for log in logs:
            if log["hash"] == target_hash:
                return log["content"]["data"]
        return None

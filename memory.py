import json
import os
from datetime import datetime
from typing import Any, Dict

class LocalMemory:
    def __init__(self, log_dir: str = "athenae_logs"):
        self.log_dir = log_dir
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
        
        self.current_session_file = os.path.join(
            self.log_dir, 
            f"build_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
        )

    def log_event(self, stage: str, data: Dict[str, Any]):
        entry = {
            "timestamp": datetime.now().isoformat(),
            "stage": stage,
            "data": data
        }
        with open(self.current_session_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def read_logs(self) -> list:
        logs = []
        if os.path.exists(self.current_session_file):
            with open(self.current_session_file, "r") as f:
                for line in f:
                    logs.append(json.loads(line))
        return logs

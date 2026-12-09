"""
Watermark State Store for Change Data Capture (CDC).
Persists high-watermark timestamps atomically in JSON format.
"""
import json
import os
import time
from typing import Dict, Any, Optional

from config.settings import CDC_STATE_FILE

class WatermarkStore:
    """
    Manages persistent CDC watermarks per entity.
    """
    DEFAULT_INITIAL_WATERMARK = "2024-01-01 00:00:00"

    def __init__(self, state_file_path: Optional[str] = None):
        self.state_file = state_file_path or CDC_STATE_FILE
        self._ensure_dir()

    def _ensure_dir(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.state_file)), exist_ok=True)

    def load_all_watermarks(self) -> Dict[str, Any]:
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def get_watermark(self, entity_name: str = "Customer") -> str:
        state = self.load_all_watermarks()
        entity_info = state.get(entity_name, {})
        if isinstance(entity_info, dict):
            return entity_info.get("watermark", self.DEFAULT_INITIAL_WATERMARK)
        if isinstance(entity_info, str):
            return entity_info
        return self.DEFAULT_INITIAL_WATERMARK

    def set_watermark(self, entity_name: str, watermark: str, rows_synced: int = 0):
        state = self.load_all_watermarks()
        state[entity_name] = {
            "watermark": watermark,
            "last_synced_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "rows_synced": rows_synced
        }
        temp_file = f"{self.state_file}.tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        os.replace(temp_file, self.state_file)

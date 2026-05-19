from __future__ import annotations

import json
from pathlib import Path

from app.core.config import get_settings
from app.models.schemas import AnalysisResult


class AuditLogger:
    def __init__(self):
        self.settings = get_settings()

    def write(self, result: AnalysisResult) -> Path:
        self.settings.audit_log_dir.mkdir(parents=True, exist_ok=True)
        path = self.settings.audit_log_dir / f"{result.case_id}.json"
        path.write_text(
            json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

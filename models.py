import json
import os
from datetime import datetime
from pydantic import BaseModel, Field


class AuditEntry(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    agent_id: str = "churn-risk-agent"
    action: str
    confidence: float
    reviewer_id: str
    decision: str


def append_audit_log(entry: AuditEntry, filepath: str = "audit_log.json") -> None:
    """Appends an AuditEntry to audit_log.json safely without overwriting past history."""
    logs = []
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                logs = json.load(f)
                if not isinstance(logs, list):
                    logs = []
        except (json.JSONDecodeError, OSError):
            logs = []
    
    logs.append(entry.model_dump())
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2, ensure_ascii=False)

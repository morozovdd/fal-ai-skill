from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4


SESSION_VERSION = 1


@dataclass(slots=True)
class SessionStore:
    root: Path

    def __post_init__(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)

    def create(self, *, intent: str | None, command: str, constraints: dict[str, Any]) -> dict[str, Any]:
        session_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
        session = {
            "schema_version": SESSION_VERSION,
            "session_id": session_id,
            "created_at": _timestamp(),
            "updated_at": _timestamp(),
            "stage": "created",
            "intent": intent,
            "last_command": command,
            "constraints": deepcopy(constraints),
            "task_profile": {},
            "assets": [],
            "discovery": {"query": None, "category": None, "candidates": []},
            "pricing": {"snapshot": []},
            "schemas": {},
            "selection": {"model_id": None, "probe_model_id": None, "reason": None},
            "probe_runs": [],
            "final_run": {},
            "refinements": [],
            "jobs": [],
            "notes": [],
        }
        self.save(session)
        return session

    def load(self, session_ref: str | Path) -> dict[str, Any]:
        path = self.path_for(session_ref)
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def save(self, session: dict[str, Any]) -> Path:
        session["updated_at"] = _timestamp()
        path = self.path_for(session["session_id"])
        with path.open("w", encoding="utf-8") as handle:
            json.dump(session, handle, indent=2, sort_keys=True)
            handle.write("\n")
        return path

    def path_for(self, session_ref: str | Path) -> Path:
        candidate = Path(session_ref)
        if candidate.suffix == ".json":
            return candidate if candidate.is_absolute() else self.root / candidate.name
        return self.root / f"{candidate.name}.json"


def _timestamp() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")

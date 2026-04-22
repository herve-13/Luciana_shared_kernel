from __future__ import annotations

from pathlib import Path

from backend_shared.runtime_bridge import resolve_workspace_root


def resolve_legacy_clients_root(start_file: str | Path | None = None) -> Path:
    return resolve_workspace_root(start_file) / "chatfriends_runtime_api" / "data" / "clients"


def resolve_shared_storage_root(start_file: str | Path | None = None) -> Path:
    workspace_root = resolve_workspace_root(start_file)
    configured = workspace_root / "data" / "shared_storage"
    configured.mkdir(parents=True, exist_ok=True)
    return configured


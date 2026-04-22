from __future__ import annotations

import sys
from pathlib import Path


def resolve_workspace_root(start_file: str | Path | None = None) -> Path:
    current = Path(start_file).resolve() if start_file is not None else Path(__file__).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "WORKFLOW.md").exists():
            return candidate
    return Path(__file__).resolve().parents[3]


def ensure_backend_shared_on_path(start_file: str | Path | None = None) -> Path:
    workspace_root = resolve_workspace_root(start_file)
    shared_src = workspace_root / "chatfriends_shared_kernel" / "src"
    shared_text = str(shared_src)
    if shared_text not in sys.path:
        sys.path.insert(0, shared_text)
    return shared_src

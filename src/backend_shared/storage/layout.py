from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from backend_shared.core.config import settings


class WorkspaceLayoutService:
    def __init__(self, paths: object) -> None:
        self._paths = paths

    def ensure_client_layout(self, *, tenant_id: str | None = None, label: str | None = None) -> Path:
        tenant_value = self._paths._normalized_tenant_id(tenant_id)
        tenant_dir = self._paths.tenant_dir(tenant_value)
        assistants_dir = tenant_dir / "assistants"
        assistants_dir.mkdir(parents=True, exist_ok=True)

        tenant_manifest = tenant_dir / "tenant.json"
        default_label = self._paths._default_tenant_label(tenant_value)
        payload = {
            "tenant_id": tenant_value,
            "name": str(label or default_label).strip() or default_label,
            "label": str(label or default_label).strip() or default_label,
            "mode": "super_admin_v1",
        }
        if tenant_manifest.exists():
            try:
                existing = json.loads(tenant_manifest.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
            if isinstance(existing, dict):
                merged = dict(existing)
                merged.update({key: value for key, value in payload.items() if value})
                payload = merged
        tenant_manifest.write_text(
            json.dumps(payload, indent=2, ensure_ascii=True),
            encoding="utf-8",
        )
        return tenant_dir

    def ensure_workspace_layout(self, *, tenant_id: str | None = None, assistant_id: str | None = None) -> Path:
        tenant_value = self._paths._normalized_tenant_id(tenant_id)
        assistant_value = self._paths._normalized_assistant_id(assistant_id)
        self.ensure_client_layout(tenant_id=tenant_value)
        assistant_dir = self._paths.assistant_dir(assistant_value, tenant_value)
        for path in (
            settings.platform_dir / "templates",
            settings.platform_dir / "shared",
            settings.platform_dir / "snapshots",
            assistant_dir / "config",
            assistant_dir / "prompts",
            assistant_dir / "assets" / "gifts",
            assistant_dir / "assets" / "photos",
            assistant_dir / "assets" / "videos",
            assistant_dir / "assets" / "audio",
            assistant_dir / "assets" / "package_covers",
            assistant_dir / "assets" / "thumbs",
            assistant_dir / "users",
        ):
            path.mkdir(parents=True, exist_ok=True)

        assistant_manifest = assistant_dir / "assistant.json"
        if not assistant_manifest.exists():
            assistant_manifest.write_text(
                json.dumps(
                    {
                        "tenant_id": tenant_value,
                        "assistant_id": assistant_value,
                        "label": assistant_value.replace("_", " ").title(),
                    },
                    indent=2,
                    ensure_ascii=True,
                ),
                encoding="utf-8",
            )
        return assistant_dir

    @staticmethod
    def assistant_dir_has_runtime_content(assistant_dir: Path) -> bool:
        if not assistant_dir.exists() or not assistant_dir.is_dir():
            return False
        if any((assistant_dir / name).exists() for name in ("metadata.json", "assistant.json", "avatar.png")):
            return True
        gallery_dir = assistant_dir / "gallery"
        if gallery_dir.exists() and any(gallery_dir.iterdir()):
            return True
        prompts_dir = assistant_dir / "prompts"
        if prompts_dir.exists() and any(prompts_dir.iterdir()):
            return True
        return False

    def resolve_assistant_runtime_dir(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        migrate: bool = True,
    ) -> Path | None:
        _ = migrate
        target = self._paths.assistant_dir(assistant_id, tenant_id)
        if self.assistant_dir_has_runtime_content(target):
            return target
        if target.exists() and target.is_dir():
            return target
        return None

    def iter_assistant_runtime_dirs(self, *, tenant_id: str | None = None) -> Iterator[Path]:
        if tenant_id:
            tenant_dirs = [self._paths.tenant_dir(tenant_id)]
        elif settings.tenants_dir.exists():
            tenant_dirs = [path for path in settings.tenants_dir.iterdir() if path.is_dir()]
        else:
            tenant_dirs = []
        for tenant_dir in tenant_dirs:
            assistants_dir = tenant_dir / "assistants"
            if not assistants_dir.exists():
                continue
            for assistant_dir in sorted(path for path in assistants_dir.iterdir() if path.is_dir()):
                resolved = self.resolve_assistant_runtime_dir(
                    assistant_dir.name.lower(),
                    tenant_id=tenant_dir.name,
                    migrate=True,
                )
                if resolved is not None:
                    yield resolved

    def assistant_text_export_dir(
        self,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        target = self._paths.assistant_prompts_dir(assistant_id=assistant_id, tenant_id=tenant_id)
        target.mkdir(parents=True, exist_ok=True)
        return target

    def iter_media_source_dirs(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str | None = None,
    ) -> Iterator[Path]:
        if not assistant_id:
            return
        workspace_dirs = [
            self._paths.assistant_assets_dir("gifts", tenant_id=tenant_id, assistant_id=assistant_id),
            self._paths.assistant_assets_dir("photos", tenant_id=tenant_id, assistant_id=assistant_id),
            self._paths.assistant_assets_dir("videos", tenant_id=tenant_id, assistant_id=assistant_id),
            self._paths.assistant_assets_dir("audio", tenant_id=tenant_id, assistant_id=assistant_id),
            self._paths.assistant_assets_dir("package_covers", tenant_id=tenant_id, assistant_id=assistant_id),
        ]
        for path in workspace_dirs:
            path.mkdir(parents=True, exist_ok=True)
            yield path

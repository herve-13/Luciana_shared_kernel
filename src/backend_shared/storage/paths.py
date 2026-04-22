from __future__ import annotations

from pathlib import Path
from typing import Iterator

from backend_shared.core.config import settings
from backend_shared.storage.layout import WorkspaceLayoutService


class WorkspacePaths:
    def __init__(self) -> None:
        self._layout_service = WorkspaceLayoutService(self)

    @staticmethod
    def _require_tenant_id(tenant_id: str | None = None) -> str:
        resolved = str(tenant_id or "").strip()
        if not resolved:
            raise ValueError("tenant_id is required")
        return resolved

    @staticmethod
    def _require_assistant_id(assistant_id: str | None = None) -> str:
        resolved = str(assistant_id or "").strip().lower()
        if not resolved:
            raise ValueError("assistant_id is required")
        return resolved

    @staticmethod
    def _default_tenant_label(tenant_id: str | None = None) -> str:
        tenant_value = str(tenant_id or settings.default_tenant_id or "").strip() or settings.default_tenant_id
        if tenant_value == settings.default_tenant_id:
            return str(settings.default_tenant_label or "").strip() or "Client Hervé"
        return tenant_value.replace("_", " ").title()

    def _normalized_tenant_id(self, tenant_id: str | None = None) -> str:
        return self._require_tenant_id(tenant_id)

    def _normalized_assistant_id(self, assistant_id: str | None = None) -> str:
        return self._require_assistant_id(assistant_id)

    def _normalized_user_id(self, user_id: str) -> str:
        return str(user_id or "").strip()

    def tenant_dir(self, tenant_id: str | None = None) -> Path:
        return settings.tenants_dir / self._normalized_tenant_id(tenant_id)

    def assistants_dir(self, tenant_id: str | None = None) -> Path:
        return self.tenant_dir(tenant_id) / "assistants"

    def assistant_dir(self, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
        return self.assistants_dir(tenant_id) / self._normalized_assistant_id(assistant_id)

    def assistant_prompts_dir(self, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
        return self.assistant_dir(assistant_id, tenant_id) / "prompts"

    def assistant_assets_dir(
        self,
        asset_kind: str,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        mapping = {
            "gift": "gifts",
            "gifts": "gifts",
            "photo": "photos",
            "photos": "photos",
            "video": "videos",
            "videos": "videos",
            "audio": "audio",
            "package_cover": "package_covers",
            "package_covers": "package_covers",
            "thumb": "thumbs",
            "thumbs": "thumbs",
        }
        key = mapping.get(str(asset_kind or "").strip().lower(), str(asset_kind or "").strip().lower())
        return self.assistant_dir(assistant_id, tenant_id) / "assets" / key

    def assistant_asset_file_path(
        self,
        asset_kind: str,
        relpath: str | Path,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        return self.assistant_assets_dir(asset_kind, assistant_id=assistant_id, tenant_id=tenant_id) / Path(relpath)

    def assistant_users_dir(self, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
        return self.assistant_dir(assistant_id, tenant_id) / "users"

    def assistant_user_dir(
        self,
        user_id: str,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        return self.assistant_users_dir(assistant_id, tenant_id) / self._normalized_user_id(user_id)

    def assistant_user_profile_path(
        self,
        user_id: str,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        return self.assistant_user_dir(user_id, assistant_id=assistant_id, tenant_id=tenant_id) / "profile.json"

    def assistant_user_assets_dir(
        self,
        user_id: str,
        asset_kind: str,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        mapping = {
            "audio": "chat_audio",
            "chat_audio": "chat_audio",
            "conversation_audio": "chat_audio",
        }
        key = mapping.get(str(asset_kind or "").strip().lower(), str(asset_kind or "").strip().lower())
        return self.assistant_user_dir(user_id, assistant_id=assistant_id, tenant_id=tenant_id) / "assets" / key

    def assistant_user_asset_file_path(
        self,
        user_id: str,
        asset_kind: str,
        relpath: str | Path,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        return self.assistant_user_assets_dir(
            user_id,
            asset_kind,
            assistant_id=assistant_id,
            tenant_id=tenant_id,
        ) / Path(relpath)

    def ensure_client_layout(self, *, tenant_id: str | None = None, label: str | None = None) -> Path:
        return self._layout_service.ensure_client_layout(tenant_id=tenant_id, label=label)

    def ensure_workspace_layout(self, *, tenant_id: str | None = None, assistant_id: str | None = None) -> Path:
        return self._layout_service.ensure_workspace_layout(tenant_id=tenant_id, assistant_id=assistant_id)

    def _assistant_dir_has_runtime_content(self, assistant_dir: Path) -> bool:
        return self._layout_service.assistant_dir_has_runtime_content(assistant_dir)

    def resolve_assistant_runtime_dir(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        migrate: bool = True,
    ) -> Path | None:
        return self._layout_service.resolve_assistant_runtime_dir(
            assistant_id,
            tenant_id=tenant_id,
            migrate=migrate,
        )

    def iter_assistant_runtime_dirs(self, *, tenant_id: str | None = None) -> Iterator[Path]:
        return self._layout_service.iter_assistant_runtime_dirs(tenant_id=tenant_id)

    def resolve_user_profile_path(
        self,
        user_id: str,
        *,
        tenant_id: str | None = None,
        assistant_id: str | None = None,
        migrate: bool = True,
    ) -> Path:
        _ = migrate
        safe_user_id = self._normalized_user_id(user_id)
        if assistant_id:
            resolved_tenant_id = self._require_tenant_id(tenant_id)
            resolved_assistant_id = self._require_assistant_id(assistant_id)
            scoped = self.assistant_user_profile_path(
                safe_user_id,
                tenant_id=resolved_tenant_id,
                assistant_id=resolved_assistant_id,
            )
            if scoped.exists():
                return scoped
        else:
            for profile_path in self.iter_user_profile_paths(
                tenant_id=tenant_id,
                assistant_id=None,
                migrate=False,
            ):
                if profile_path.parent.name == safe_user_id:
                    return profile_path

        if not assistant_id:
            raise ValueError("assistant_id is required when user profile path cannot be discovered")

        return self.assistant_user_profile_path(
            safe_user_id,
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )

    def iter_user_profile_paths(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str | None = None,
        migrate: bool = True,
    ) -> Iterator[Path]:
        _ = migrate
        seen: set[str] = set()
        if assistant_id:
            users_dir = self.assistant_users_dir(
                assistant_id=self._require_assistant_id(assistant_id),
                tenant_id=self._require_tenant_id(tenant_id),
            )
            if users_dir.exists():
                for user_dir in sorted(path for path in users_dir.iterdir() if path.is_dir()):
                    profile = user_dir / "profile.json"
                    if profile.exists():
                        seen.add(user_dir.name)
                        yield profile
            return

        assistant_dirs = list(self._layout_service.iter_assistant_runtime_dirs(tenant_id=tenant_id))
        for assistant_dir in assistant_dirs:
            users_dir = assistant_dir / "users"
            if not users_dir.exists():
                continue
            for user_dir in sorted(path for path in users_dir.iterdir() if path.is_dir()):
                profile = user_dir / "profile.json"
                if profile.exists() and user_dir.name not in seen:
                    seen.add(user_dir.name)
                    yield profile

    def assistant_text_export_dir(
        self,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path:
        return self._layout_service.assistant_text_export_dir(
            assistant_id=self._require_assistant_id(assistant_id),
            tenant_id=self._require_tenant_id(tenant_id),
        )

    def iter_media_source_dirs(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str | None = None,
    ) -> Iterator[Path]:
        return self._layout_service.iter_media_source_dirs(
            tenant_id=self._require_tenant_id(tenant_id) if assistant_id else tenant_id,
            assistant_id=self._require_assistant_id(assistant_id) if assistant_id else assistant_id,
        )


workspace_paths = WorkspacePaths()

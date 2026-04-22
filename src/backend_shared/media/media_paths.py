"""
Utilities media (chemins disque + URLs signees).
Centralise la logique d'acces aux assets media par personnage.
"""

from pathlib import Path
from typing import Optional

from backend_shared.assistants.configuration_service import assistant_configuration_service
from backend_shared.assets.service import assistant_assets_service
from backend_shared.storage.paths import workspace_paths


def profile_dir_for(
    ai_profiles_dir: Path,
    assistant_id: str,
    *,
    tenant_id: str | None = None,
) -> Optional[Path]:
    if ai_profiles_dir and ai_profiles_dir.exists():
        if ai_profiles_dir.is_dir() and any(
            (ai_profiles_dir / name).exists()
            for name in ("metadata.json", "assistant.json", "avatar.png")
        ):
            return ai_profiles_dir
    if not assistant_id:
        return None
    return workspace_paths.resolve_assistant_runtime_dir(
        assistant_id,
        tenant_id=tenant_id,
        migrate=True,
    )

def asset_urls(
    ai_profiles_dir: Path,
    assistant_id: str,
    *,
    tenant_id: str | None = None,
) -> dict[str, Optional[str] | list[str]]:
    avatar = None
    gallery: list[str] = []

    profile_dir = profile_dir_for(ai_profiles_dir, assistant_id, tenant_id=tenant_id)
    if profile_dir:
        try:
            gallery_refs = assistant_configuration_service.get_gallery_asset_refs(
                tenant_id=tenant_id,
                assistant_id=assistant_id,
            )
        except Exception:
            gallery_refs = []

        try:
            avatar_asset_ref = assistant_configuration_service.get_avatar_asset_ref(
                tenant_id=tenant_id,
                assistant_id=assistant_id,
            )
        except Exception:
            avatar_asset_ref = ""
        avatar_path = None
        if avatar_asset_ref:
            avatar_path = assistant_assets_service.resolve_asset_ref_to_path(
                avatar_asset_ref,
                assistant_id=assistant_id,
                tenant_id=tenant_id,
            )
            if avatar_path is None and "/" not in avatar_asset_ref:
                candidate = profile_dir / avatar_asset_ref
                if candidate.exists() and candidate.is_file():
                    avatar_path = candidate

        if avatar_path and avatar_path.exists() and avatar_path.is_file():
            try:
                avatar = assistant_assets_service.issue_signed_preview_urls_for_path(
                    file_path=avatar_path,
                    asset_kind="profile_avatar",
                    assistant_id=assistant_id,
                    tenant_id=tenant_id,
                )["url"]
            except Exception:
                avatar = None

        resolved_paths: list[Path] = []
        seen_paths: set[str] = set()
        for gallery_ref in gallery_refs:
            file_path = assistant_assets_service.resolve_asset_ref_to_path(
                gallery_ref,
                assistant_id=assistant_id,
                tenant_id=tenant_id,
            )
            if file_path is None and "/" not in gallery_ref:
                candidate = workspace_paths.assistant_asset_file_path(
                    "photo",
                    gallery_ref,
                    assistant_id=assistant_id,
                    tenant_id=tenant_id,
                )
                if candidate.exists() and candidate.is_file():
                    file_path = candidate
            if file_path is None:
                candidate = profile_dir / "gallery" / gallery_ref
                if candidate.exists() and candidate.is_file():
                    file_path = candidate
            if file_path is None or not file_path.exists() or not file_path.is_file() or ".thumbs" in file_path.parts:
                continue
            key = str(file_path.resolve())
            if key in seen_paths:
                continue
            seen_paths.add(key)
            resolved_paths.append(file_path)

        for file_path in resolved_paths:
            try:
                signed = assistant_assets_service.issue_signed_preview_urls_for_path(
                    file_path=file_path,
                    asset_kind="profile_gallery",
                    assistant_id=assistant_id,
                    tenant_id=tenant_id,
                )["url"]
                if signed:
                    gallery.append(signed)
            except Exception:
                continue

    return {"avatar_url": avatar, "gallery_urls": gallery}

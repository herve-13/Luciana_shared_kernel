from __future__ import annotations

import re
from pathlib import Path

from backend_shared.core.config import settings
from backend_shared.storage.paths import workspace_paths


def _require_assistant_id(assistant_id: str | None = None) -> str:
    clean = str(assistant_id or "").strip().lower()
    if not clean:
        raise ValueError("assistant_id is required")
    return clean


def _require_tenant_id(tenant_id: str | None = None) -> str:
    clean = str(tenant_id or "").strip()
    if not clean:
        raise ValueError("tenant_id is required")
    return clean


def _profile_assets_root(assistant_id: str | None = None) -> str:
    _ = assistant_id
    return "source"


def resolve_photo_video_root() -> Path:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings.data_dir


def resolve_gifts_dir(*, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    workspace_root = workspace_paths.assistant_assets_dir(
        "gifts",
        tenant_id=_require_tenant_id(tenant_id),
        assistant_id=_require_assistant_id(assistant_id),
    )
    workspace_root.mkdir(parents=True, exist_ok=True)
    return workspace_root


def resolve_gift_dir(slug: str, *, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    _ = slug
    return resolve_gifts_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_gift_image_dir(slug: str, *, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    _ = slug
    return resolve_gifts_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_assistant_gift_photo_dir(
    slug: str | None = None,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    return resolve_gifts_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_assistant_gift_video_dir(
    slug: str | None = None,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    return resolve_gifts_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def package_slug(value: str) -> str:
    return _safe_slug(value)


def resolve_package_dir(slug: str, *, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    _ = slug
    target = resolve_package_photo_dir(assistant_id=assistant_id, tenant_id=tenant_id).parent
    target.mkdir(parents=True, exist_ok=True)
    return target


def resolve_package_cover_photo_dir(
    slug: str,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    return resolve_package_photo_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_package_cover_video_dir(
    slug: str,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    return resolve_package_media_video_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_package_gift_dir(
    slug: str,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    target = resolve_gifts_dir(assistant_id=assistant_id, tenant_id=tenant_id)
    target.mkdir(parents=True, exist_ok=True)
    return target


def resolve_package_photo_bucket_dir(
    slug: str,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    return resolve_package_media_photo_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_package_video_bucket_dir(
    slug: str,
    *,
    assistant_id: str | None = None,
    tenant_id: str | None = None,
) -> Path:
    _ = slug
    return resolve_package_media_video_dir(assistant_id=assistant_id, tenant_id=tenant_id)


def resolve_package_photo_dir(*, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    workspace_root = workspace_paths.assistant_assets_dir(
        "package_covers",
        tenant_id=_require_tenant_id(tenant_id),
        assistant_id=_require_assistant_id(assistant_id),
    )
    workspace_root.mkdir(parents=True, exist_ok=True)
    return workspace_root


def resolve_package_media_photo_dir(*, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    workspace_root = workspace_paths.assistant_assets_dir(
        "photos",
        tenant_id=_require_tenant_id(tenant_id),
        assistant_id=_require_assistant_id(assistant_id),
    )
    workspace_root.mkdir(parents=True, exist_ok=True)
    return workspace_root


def resolve_package_media_video_dir(*, assistant_id: str | None = None, tenant_id: str | None = None) -> Path:
    workspace_root = workspace_paths.assistant_assets_dir(
        "videos",
        tenant_id=_require_tenant_id(tenant_id),
        assistant_id=_require_assistant_id(assistant_id),
    )
    workspace_root.mkdir(parents=True, exist_ok=True)
    return workspace_root


def gift_asset_url(slug: str, kind: str, filename: str) -> str:
    _ = slug
    safe_kind = kind if kind in {"gift", "photo", "video"} else "gift"
    if safe_kind == "gift":
        return f"source_gift/{filename}"
    return f"source/{safe_kind}/{filename}"


def assistant_photo_asset_url(filename: str, *, assistant_id: str | None = None) -> str:
    _ = assistant_id
    parts = _split_nested_ref(filename)
    if len(parts) >= 3:
        return f"source/photo/{parts[-1]}"
    return f"source/photo/{filename}"


def assistant_video_asset_url(filename: str, *, assistant_id: str | None = None) -> str:
    _ = assistant_id
    parts = _split_nested_ref(filename)
    if len(parts) >= 3:
        return f"source/video/{parts[-1]}"
    return f"source/video/{filename}"

def pack_cover_photo_asset_url(filename: str) -> str:
    return f"pack_cover_photo/{filename}"


def pack_photo_asset_url(filename: str, *, assistant_id: str | None = None) -> str:
    _ = assistant_id
    return f"pack_photo/{filename}"


def pack_video_asset_url(filename: str, *, assistant_id: str | None = None) -> str:
    _ = assistant_id
    return f"pack_video/{filename}"


def package_cover_photo_asset_url(slug: str, filename: str) -> str:
    _ = slug
    return f"pack_cover_photo/{filename}"


def package_cover_video_asset_url(slug: str, filename: str, *, assistant_id: str | None = None) -> str:
    _ = slug
    _ = assistant_id
    return f"pack_video/{filename}"


def package_gift_asset_url(slug: str, filename: str, *, assistant_id: str | None = None) -> str:
    _ = slug
    _ = assistant_id
    return f"source_gift/{filename}"


def package_photo_asset_url(slug: str, filename: str, *, assistant_id: str | None = None) -> str:
    _ = slug
    _ = assistant_id
    return f"pack_photo/{filename}"


def package_video_asset_url(slug: str, filename: str, *, assistant_id: str | None = None) -> str:
    _ = slug
    _ = assistant_id
    return f"pack_video/{filename}"


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")
    return slug or "gift"


def _split_nested_ref(value: str) -> list[str]:
    return [part for part in str(value or "").replace("\\", "/").split("/") if part]

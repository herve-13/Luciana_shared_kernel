from __future__ import annotations

import hashlib
import hmac
import json
import mimetypes
from pathlib import Path
from time import time
from typing import Any
from urllib.parse import urlencode

from backend_shared.core.config import settings
from backend_shared.assets.repository import assistant_assets_repository
from backend_shared.assets.gift_paths import (
    resolve_package_media_photo_dir,
    resolve_package_media_video_dir,
    resolve_package_photo_dir,
)
from backend_shared.media.image_variants import ensure_thumbnail, ensure_video_poster, is_image_file, is_video_file
from backend_shared.storage.paths import workspace_paths


class AssistantAssetsService:
    _valid_variants = {"original", "thumbnail", "poster"}

    @staticmethod
    def _default_tenant_label(tenant_id: str | None = None) -> str:
        resolved = str(tenant_id or settings.default_tenant_id).strip() or settings.default_tenant_id
        if resolved == settings.default_tenant_id:
            return str(settings.default_tenant_label or "").strip() or "Client Hervé"
        return resolved.replace("_", " ").title()

    @staticmethod
    def _scoped_tenant_id(tenant_id: str | None = None) -> str:
        resolved = str(tenant_id or "").strip()
        if not resolved:
            raise ValueError("tenant_id is required")
        return resolved

    @staticmethod
    def _scoped_assistant_id(assistant_id: str | None = None) -> str:
        resolved = str(assistant_id or "").strip().lower()
        if not resolved:
            raise ValueError("assistant_id is required")
        return resolved

    @staticmethod
    def _signed_url_expiry(ttl_seconds: int | None = None) -> int:
        ttl_value = max(1, int(ttl_seconds or settings.asset_signed_url_ttl_seconds))
        bucket_seconds = max(1, int(settings.asset_signed_url_bucket_seconds or ttl_value))
        now = int(time())
        bucket_edge = ((now // bucket_seconds) + 1) * bucket_seconds
        return bucket_edge + ttl_value

    @staticmethod
    def cache_max_age_for_exp(exp: int) -> int:
        now = int(time())
        remaining = max(0, int(exp) - now)
        configured_cap = max(0, int(settings.asset_response_cache_seconds or 0))
        if configured_cap <= 0:
            return remaining
        return min(remaining, configured_cap)

    def ensure_bootstrap(self) -> None:
        assistant_assets_repository.ensure_schema()
        assistant_assets_repository.ensure_workspace(
            tenant_id=settings.default_tenant_id,
            assistant_id=settings.default_assistant_id,
            tenant_label=self._default_tenant_label(settings.default_tenant_id),
            assistant_label=settings.default_assistant_id.replace("_", " ").title(),
        )
        assistant_assets_repository.ensure_scope_columns()
        self.ensure_workspace_layout(
            tenant_id=settings.default_tenant_id,
            assistant_id=settings.default_assistant_id,
        )

    def ensure_workspace_layout(self, *, tenant_id: str, assistant_id: str) -> None:
        for path in (
            settings.platform_dir / "templates",
            settings.platform_dir / "shared",
            settings.platform_dir / "snapshots",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "config",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "prompts",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assets" / "gifts",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assets" / "photos",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assets" / "videos",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assets" / "audio",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assets" / "package_covers",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assets" / "thumbs",
            settings.tenants_dir / tenant_id / "assistants" / assistant_id / "users",
        ):
            path.mkdir(parents=True, exist_ok=True)

        tenant_manifest = settings.tenants_dir / tenant_id / "tenant.json"
        assistant_manifest = settings.tenants_dir / tenant_id / "assistants" / assistant_id / "assistant.json"
        if not tenant_manifest.exists():
            tenant_manifest.write_text(
                json.dumps(
                    {
                        "tenant_id": tenant_id,
                        "label": self._default_tenant_label(tenant_id),
                        "mode": "super_admin_v1",
                    },
                    indent=2,
                    ensure_ascii=True,
                ),
                encoding="utf-8",
            )
        if not assistant_manifest.exists():
            assistant_manifest.write_text(
                json.dumps(
                    {
                        "tenant_id": tenant_id,
                        "assistant_id": assistant_id,
                        "label": assistant_id.replace("_", " ").title(),
                    },
                    indent=2,
                    ensure_ascii=True,
                ),
                encoding="utf-8",
            )

    @staticmethod
    def _normalize_relpath(path: Path) -> str:
        return path.as_posix().strip("/")

    @staticmethod
    def _safe_relpath(path: Path, *, root: Path) -> str:
        try:
            return AssistantAssetsService._normalize_relpath(path.relative_to(root))
        except Exception as exc:
            raise ValueError(f"Path is outside allowed root: {path}") from exc

    def _resolve_variant_paths(self, file_path: Path) -> tuple[Path | None, Path | None]:
        thumb_path = ensure_thumbnail(file_path) if is_image_file(file_path) else None
        poster_path = ensure_video_poster(file_path) if is_video_file(file_path) else None
        if thumb_path is None and is_video_file(file_path):
            thumb_path = poster_path
        return thumb_path, poster_path

    @staticmethod
    def _variant_file_exists(relpath: str | None) -> bool:
        rel = str(relpath or "").strip()
        if not rel:
            return False
        path = settings.data_dir / rel
        return path.exists() and path.is_file()

    def _asset_row_is_ready(self, asset_row: dict[str, Any], *, file_path: Path) -> bool:
        storage_relpath = str(asset_row.get("storage_relpath") or "").strip()
        if not storage_relpath:
            return False
        original_path = settings.data_dir / storage_relpath
        if not original_path.exists() or not original_path.is_file():
            return False
        if is_image_file(file_path):
            return self._variant_file_exists(asset_row.get("thumbnail_relpath"))
        if is_video_file(file_path):
            return self._variant_file_exists(asset_row.get("poster_relpath")) or self._variant_file_exists(
                asset_row.get("thumbnail_relpath")
            )
        return True

    @staticmethod
    def _guess_mime_type(file_path: Path) -> str:
        mime_type, _ = mimetypes.guess_type(file_path.name)
        return mime_type or "application/octet-stream"

    def register_file(
        self,
        *,
        file_path: Path,
        asset_kind: str,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
        title: str | None = None,
        description: str | None = None,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        if not file_path.exists() or not file_path.is_file():
            return None
        tenant_value = self._scoped_tenant_id(tenant_id)
        assistant_value = self._scoped_assistant_id(assistant_id)
        thumb_path, poster_path = self._resolve_variant_paths(file_path)
        storage_relpath = self._safe_relpath(file_path, root=settings.data_dir)
        thumbnail_relpath = self._safe_relpath(thumb_path, root=settings.data_dir) if thumb_path and thumb_path.exists() else None
        poster_relpath = self._safe_relpath(poster_path, root=settings.data_dir) if poster_path and poster_path.exists() else None
        return assistant_assets_repository.upsert_asset(
            tenant_id=tenant_value,
            assistant_id=assistant_value,
            asset_kind=asset_kind,
            storage_relpath=storage_relpath,
            thumbnail_relpath=thumbnail_relpath,
            poster_relpath=poster_relpath,
            mime_type=self._guess_mime_type(file_path),
            title=title,
            description=description,
            is_active=True,
            meta_json=meta_json,
        )

    def sign_asset_url(
        self,
        *,
        asset_id: str,
        tenant_id: str,
        assistant_id: str,
        variant: str = "original",
        user_id: str | None = None,
        ttl_seconds: int | None = None,
    ) -> str:
        variant_value = variant if variant in self._valid_variants else "original"
        exp = self._signed_url_expiry(ttl_seconds)
        payload = ":".join(
            [
                str(asset_id),
                variant_value,
                str(exp),
                str(tenant_id),
                str(assistant_id),
                str(user_id or ""),
            ]
        )
        signature = hmac.new(
            settings.asset_signing_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        query_params = {
            "variant": variant_value,
            "exp": exp,
            "tenant_id": tenant_id,
            "assistant_id": assistant_id,
            "sig": signature,
        }
        if str(user_id or "").strip():
            query_params["user_id"] = str(user_id).strip()
        return f"/assets/{asset_id}/content?{urlencode(query_params)}"

    def sign_preview_urls_for_asset_row(
        self,
        asset_row: dict[str, Any],
        *,
        user_id: str | None = None,
    ) -> dict[str, str | None]:
        try:
            tenant_value = self._scoped_tenant_id(asset_row.get("tenant_id"))
            assistant_value = self._scoped_assistant_id(asset_row.get("assistant_id"))
        except ValueError:
            return {"url": None, "thumbnail_url": None}
        asset_id = str(asset_row.get("asset_id") or "").strip()
        if not asset_id:
            return {"url": None, "thumbnail_url": None}
        preview_variant = (
            "thumbnail"
            if str(asset_row.get("thumbnail_relpath") or "").strip()
            else "poster"
            if str(asset_row.get("poster_relpath") or "").strip()
            else "original"
        )
        return {
            "url": self.sign_asset_url(
                asset_id=asset_id,
                tenant_id=tenant_value,
                assistant_id=assistant_value,
                variant="original",
                user_id=user_id,
            ),
            "thumbnail_url": self.sign_asset_url(
                asset_id=asset_id,
                tenant_id=tenant_value,
                assistant_id=assistant_value,
                variant=preview_variant,
                user_id=user_id,
            ),
        }

    def verify_signature(
        self,
        *,
        asset_id: str,
        tenant_id: str,
        assistant_id: str,
        variant: str,
        exp: int,
        sig: str,
        user_id: str | None = None,
    ) -> bool:
        if variant not in self._valid_variants or int(exp) < int(time()):
            return False
        payload = ":".join(
            [
                str(asset_id),
                variant,
                str(exp),
                str(tenant_id),
                str(assistant_id),
                str(user_id or ""),
            ]
        )
        expected = hmac.new(
            settings.asset_signing_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(str(sig or ""), expected)

    def asset_path_for_variant(self, asset_row: dict[str, Any], *, variant: str) -> Path | None:
        if variant == "thumbnail":
            rel = str(asset_row.get("thumbnail_relpath") or "").strip()
            if rel:
                return settings.data_dir / rel
        if variant == "poster":
            rel = str(asset_row.get("poster_relpath") or "").strip()
            if rel:
                return settings.data_dir / rel
        rel = str(asset_row.get("storage_relpath") or "").strip()
        if not rel:
            return None
        return settings.data_dir / rel

    def get_asset_for_request(
        self,
        *,
        asset_id: str,
        tenant_id: str,
        assistant_id: str,
        variant: str,
        exp: int,
        sig: str,
        user_id: str | None = None,
    ) -> tuple[dict[str, Any] | None, Path | None, str | None]:
        if not self.verify_signature(
            asset_id=asset_id,
            tenant_id=tenant_id,
            assistant_id=assistant_id,
            variant=variant,
            exp=exp,
            sig=sig,
            user_id=user_id,
        ):
            return None, None, "signature_invalid_or_expired"
        asset_row = assistant_assets_repository.get_asset(asset_id=asset_id)
        if not asset_row:
            return None, None, "asset_not_found"
        if str(asset_row.get("tenant_id") or "") != str(tenant_id or ""):
            return None, None, "asset_forbidden"
        if str(asset_row.get("assistant_id") or "") != str(assistant_id or ""):
            return None, None, "asset_forbidden"
        file_path = self.asset_path_for_variant(asset_row, variant=variant)
        if file_path is None or not file_path.exists() or not file_path.is_file():
            return None, None, "asset_variant_not_found"
        return asset_row, file_path, None

    def issue_signed_preview_urls_for_path(
        self,
        *,
        file_path: Path,
        asset_kind: str,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
        user_id: str | None = None,
        title: str | None = None,
        description: str | None = None,
    ) -> dict[str, str | None]:
        if not file_path.exists() or not file_path.is_file():
            return {"url": None, "thumbnail_url": None}
        tenant_value = self._scoped_tenant_id(tenant_id)
        assistant_value = self._scoped_assistant_id(assistant_id)
        storage_relpath = self._safe_relpath(file_path, root=settings.data_dir)
        asset_row = assistant_assets_repository.get_asset_by_scope_path(
            tenant_id=tenant_value,
            assistant_id=assistant_value,
            storage_relpath=storage_relpath,
        )
        if not asset_row or not self._asset_row_is_ready(asset_row, file_path=file_path):
            asset_row = self.register_file(
                file_path=file_path,
                asset_kind=asset_kind,
                assistant_id=assistant_value,
                tenant_id=tenant_value,
                title=title,
                description=description,
            )
        if not asset_row:
            return {"url": None, "thumbnail_url": None}
        return self.sign_preview_urls_for_asset_row(asset_row, user_id=user_id)

    def _resolve_assistant_relative_asset_path(
        self,
        raw: str,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path | None:
        tenant_value = self._scoped_tenant_id(tenant_id)
        assistant_value = self._scoped_assistant_id(assistant_id)
        runtime_dir = workspace_paths.resolve_assistant_runtime_dir(
            assistant_value,
            tenant_id=tenant_value,
            migrate=True,
        )
        if runtime_dir is None or not runtime_dir.exists():
            return None

        relative = Path(raw.replace("\\", "/"))
        if relative.is_absolute():
            return None
        if any(part in {"..", ""} for part in relative.parts):
            return None

        candidates = [runtime_dir / relative]
        if len(relative.parts) == 1:
            for asset_kind in ("photo", "video", "audio", "gift", "package_cover", "thumb"):
                candidates.append(
                    workspace_paths.assistant_asset_file_path(
                        asset_kind,
                        relative,
                        tenant_id=tenant_value,
                        assistant_id=assistant_value,
                    )
                )
            candidates.append(runtime_dir / "gallery" / relative)

        for candidate in candidates:
            try:
                if candidate.exists() and candidate.is_file():
                    return candidate
            except Exception:
                continue
        return None

    def resolve_asset_ref_to_path(
        self,
        value: str,
        *,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
    ) -> Path | None:
        raw = str(value or "").strip()
        if not raw or raw.startswith("http://") or raw.startswith("https://"):
            return None
        if raw.startswith("/assets/"):
            path_part = raw.split("?", 1)[0]
            parts = [part for part in path_part.split("/") if part]
            if len(parts) >= 3:
                asset_row = assistant_assets_repository.get_asset(asset_id=parts[1])
                if asset_row:
                    return self.asset_path_for_variant(asset_row, variant="original")
            return None
        tenant_value = self._scoped_tenant_id(tenant_id)
        assistant_value = self._scoped_assistant_id(assistant_id)
        if raw.startswith("source/"):
            parts = [part for part in raw.split("/") if part]
            if len(parts) >= 3:
                kind = parts[1].lower()
                if kind in {"gift", "photo", "video", "audio"}:
                    rel = Path(*parts[2:])
                    return workspace_paths.assistant_asset_file_path(
                        {"gift": "gifts", "photo": "photos", "video": "videos", "audio": "audio"}[kind],
                        rel,
                        tenant_id=tenant_value,
                        assistant_id=assistant_value,
                    )
            return None
        if raw.startswith("source_gift/"):
            rel = raw[len("source_gift/"):].strip("/")
            if rel:
                return workspace_paths.assistant_asset_file_path(
                    "gifts",
                    rel,
                    tenant_id=tenant_value,
                    assistant_id=assistant_value,
                )
            return None
        if raw.startswith("pack_cover_photo/"):
            rel = raw[len("pack_cover_photo/"):].strip("/")
            return (
                resolve_package_photo_dir(
                    tenant_id=tenant_value,
                    assistant_id=assistant_value,
                )
                / rel
            ) if rel else None
        if raw.startswith("pack_photo/"):
            rel = raw[len("pack_photo/"):].strip("/")
            return (
                resolve_package_media_photo_dir(
                    tenant_id=tenant_value,
                    assistant_id=assistant_value,
                )
                / rel
            ) if rel else None
        if raw.startswith("pack_video/"):
            rel = raw[len("pack_video/"):].strip("/")
            return (
                resolve_package_media_video_dir(
                    tenant_id=tenant_value,
                    assistant_id=assistant_value,
                )
                / rel
            ) if rel else None
        return self._resolve_assistant_relative_asset_path(
            raw,
            assistant_id=assistant_value,
            tenant_id=tenant_value,
        )

    def issue_signed_url_for_asset_ref(
        self,
        asset_ref: str,
        *,
        asset_kind: str,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
        user_id: str | None = None,
    ) -> str | None:
        file_path = self.resolve_asset_ref_to_path(asset_ref, assistant_id=assistant_id, tenant_id=tenant_id)
        if file_path is None or not file_path.exists() or not file_path.is_file():
            return None
        return self.issue_signed_preview_urls_for_path(
            file_path=file_path,
            asset_kind=asset_kind,
            assistant_id=assistant_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )["url"]

    def issue_signed_thumbnail_for_asset_ref(
        self,
        asset_ref: str,
        *,
        asset_kind: str,
        assistant_id: str | None = None,
        tenant_id: str | None = None,
        user_id: str | None = None,
    ) -> str | None:
        file_path = self.resolve_asset_ref_to_path(asset_ref, assistant_id=assistant_id, tenant_id=tenant_id)
        if file_path is None or not file_path.exists() or not file_path.is_file():
            return None
        return self.issue_signed_preview_urls_for_path(
            file_path=file_path,
            asset_kind=asset_kind,
            assistant_id=assistant_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )["thumbnail_url"]


assistant_assets_service = AssistantAssetsService()

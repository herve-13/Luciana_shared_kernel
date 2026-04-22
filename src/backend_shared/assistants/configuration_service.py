from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend_shared.core.config import settings
from backend_shared.platform.assistant_repository import assistant_configuration_repository
from backend_shared.system_config.inheritance_service import runtime_inheritance_service
from backend_shared.system_config.service import system_configuration_service
from backend_shared.storage.paths import workspace_paths

_CONFIG_KEY = "assistant_configuration"
_CONFIG_SCHEMA_VERSION = 1
_GLOBAL_GENERATION_MODEL_PARAM_KEYS = {"temperature", "top_p", "max_tokens", "num_predict"}
_SUPPORTED_THEME_VARIANTS = {"pink", "blue", "composer"}
_MAX_THEME_PALETTES = 4
_DEFAULT_THEME_PRIMARY_COLORS = {
    "pink": "#ec4899",
    "blue": "#2563eb",
    "composer": "#b88a2e",
}
_SUPPORTED_SELLABLE_MEDIA_TYPES = ("photo", "video", "audio")
_DEFAULT_SELLABLE_MEDIA_TYPES = {"photo": True, "video": True, "audio": False}
_DEFAULT_PERSISTENT_MEMORY_ENABLED = True
_DEFAULT_VOICE_SERVICE_ENABLED = True


class AssistantConfigurationService:
    @staticmethod
    def normalize_assistant_type(value: Any) -> str:
        normalized = str(value or "").strip().lower()
        if normalized in {"coach", "coatch"}:
            return "coach"
        if normalized in {"relationship", "friend", "friends", "girlfriend", "boyfriend", "companion"}:
            return "relationship"
        return "relationship"

    @staticmethod
    def _filter_runtime_model_params(
        *,
        model_params: dict[str, Any],
        model_controls: dict[str, Any],
    ) -> dict[str, Any]:
        filtered = dict(model_params or {})
        if not bool(model_controls.get("temperature_editable")):
            filtered.pop("temperature", None)
        if not bool(model_controls.get("max_tokens_editable")):
            filtered.pop("max_tokens", None)
            filtered.pop("num_predict", None)
        if not bool(model_controls.get("fallback_allowed")):
            filtered.pop("fallback_model", None)
            filtered.pop("fallback_models", None)
        return filtered

    @staticmethod
    def _normalize_model_params(value: Any) -> dict[str, Any]:
        if not isinstance(value, dict):
            return {}
        out: dict[str, Any] = {}
        for key in ("temperature", "top_p", "top_k", "max_tokens", "num_predict", "repetition_penalty"):
            raw = value.get(key)
            if raw is None or raw == "":
                continue
            out[key] = raw
        return out

    @staticmethod
    def _normalize_prompt_mapping(value: Any) -> dict[str, str]:
        if not isinstance(value, dict):
            return {}
        out: dict[str, str] = {}
        for raw_level, raw_prompt in value.items():
            try:
                level = int(raw_level)
            except Exception:
                continue
            if level < 1:
                continue
            prompt = str(raw_prompt or "").strip()
            if prompt:
                out[str(level)] = prompt
        return out

    @staticmethod
    def _drop_global_generation_model_params(model_params: dict[str, Any]) -> dict[str, Any]:
        return {
            str(key): value
            for key, value in dict(model_params or {}).items()
            if str(key) not in _GLOBAL_GENERATION_MODEL_PARAM_KEYS
        }

    @staticmethod
    def normalize_theme_variant(value: Any, fallback: str | None = None) -> str | None:
        normalized = str(value or "").strip().lower()
        if normalized in _SUPPORTED_THEME_VARIANTS:
            return normalized
        normalized_fallback = str(fallback or "").strip().lower()
        if normalized_fallback in _SUPPORTED_THEME_VARIANTS:
            return normalized_fallback
        return None

    @staticmethod
    def normalize_theme_primary_color(value: Any, fallback: str | None = None) -> str | None:
        for candidate in (value, fallback):
            cleaned = str(candidate or "").strip().lower()
            if cleaned.startswith("#") and len(cleaned) == 7:
                hex_part = cleaned[1:]
                if all(ch in "0123456789abcdef" for ch in hex_part):
                    return f"#{hex_part}"
        return None

    def normalize_theme_palettes(
        self,
        value: Any,
        *,
        fallback: Any = None,
    ) -> list[dict[str, str]]:
        source = value if isinstance(value, list) else fallback if isinstance(fallback, list) else []
        out: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for item in source:
            if not isinstance(item, dict):
                continue
            variant = self.normalize_theme_variant(item.get("theme_variant"))
            if not variant:
                continue
            primary_color = self.normalize_theme_primary_color(
                item.get("theme_primary_color"),
                _DEFAULT_THEME_PRIMARY_COLORS.get(variant),
            )
            if not primary_color or primary_color == _DEFAULT_THEME_PRIMARY_COLORS.get(variant):
                continue
            key = (variant, primary_color)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "theme_variant": variant,
                    "theme_primary_color": primary_color,
                }
            )
            if len(out) >= _MAX_THEME_PALETTES:
                break
        return out

    @staticmethod
    def normalize_sellable_media_types(
        value: Any,
        fallback: dict[str, Any] | None = None,
    ) -> dict[str, bool]:
        base = dict(_DEFAULT_SELLABLE_MEDIA_TYPES)
        for source in (fallback, value):
            if not isinstance(source, dict):
                continue
            for media_kind in _SUPPORTED_SELLABLE_MEDIA_TYPES:
                if media_kind in source:
                    base[media_kind] = bool(source.get(media_kind))
        return {media_kind: bool(base.get(media_kind)) for media_kind in _SUPPORTED_SELLABLE_MEDIA_TYPES}

    @staticmethod
    def normalize_persistent_memory_enabled(
        value: Any,
        *,
        fallback: bool | None = None,
    ) -> bool:
        if isinstance(value, bool):
            return value
        if value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "on"}:
                return True
            if normalized in {"false", "0", "no", "off"}:
                return False
        if isinstance(fallback, bool):
            return fallback
        return _DEFAULT_PERSISTENT_MEMORY_ENABLED

    @staticmethod
    def normalize_voice_service_enabled(
        value: Any,
        *,
        fallback: bool | None = None,
    ) -> bool:
        if isinstance(value, bool):
            return value
        if value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "on"}:
                return True
            if normalized in {"false", "0", "no", "off"}:
                return False
        if isinstance(fallback, bool):
            return fallback
        return _DEFAULT_VOICE_SERVICE_ENABLED

    @staticmethod
    def _normalize_string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        out: list[str] = []
        seen: set[str] = set()
        for item in value:
            cleaned = str(item or "").strip()
            if not cleaned or cleaned in seen:
                continue
            seen.add(cleaned)
            out.append(cleaned)
        return out

    @staticmethod
    def _normalize_prompt_template_age(value: Any, fallback: Any = None) -> int | None:
        for candidate in (value, fallback):
            if candidate in (None, ""):
                continue
            try:
                age = int(candidate)
            except Exception:
                continue
            if 0 <= age <= 120:
                return age
        return None

    @staticmethod
    def _normalize_sync_percentage(value: Any, fallback: int = 85) -> int:
        try:
            return max(0, min(100, int(value)))
        except Exception:
            return max(0, min(100, int(fallback)))

    @staticmethod
    def _read_json_file(path: Path) -> dict[str, Any]:
        if not path.exists() or not path.is_file():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return {}
        return dict(payload) if isinstance(payload, dict) else {}

    @staticmethod
    def _load_prompt_text(raw_value: Any, *, profile_dir: Path) -> str:
        text = str(raw_value or "").strip()
        if not text:
            return ""
        looks_like_path = (
            "\n" not in text
            and "\r" not in text
            and ("/" in text or "\\" in text or text.endswith((".md", ".txt")))
        )
        if not looks_like_path:
            return text
        candidate = profile_dir / text
        try:
            if candidate.exists() and candidate.is_file():
                return candidate.read_text(encoding="utf-8").strip()
        except Exception:
            return text
        return text

    @classmethod
    def _load_prompt_mapping_from_metadata(cls, metadata: dict[str, Any], *, profile_dir: Path) -> dict[str, str]:
        raw_mapping = metadata.get("system_prompts_by_level") or {}
        if not isinstance(raw_mapping, dict):
            return {}
        out: dict[str, str] = {}
        for raw_level, raw_prompt in raw_mapping.items():
            try:
                level = int(raw_level)
            except Exception:
                continue
            if level < 1:
                continue
            prompt_text = cls._load_prompt_text(raw_prompt, profile_dir=profile_dir)
            if prompt_text:
                out[str(level)] = prompt_text
        return out

    def _load_legacy_runtime_payload(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any]:
        profile_dir = workspace_paths.resolve_assistant_runtime_dir(
            assistant_id,
            tenant_id=str(tenant_id or "").strip() or None,
            migrate=True,
        )
        if profile_dir is None:
            return {}

        metadata = self._read_json_file(profile_dir / "metadata.json")
        profile_ui = self._read_json_file(profile_dir / "profile.json")
        identity = metadata.get("identity") if isinstance(metadata.get("identity"), dict) else {}
        behavior_profile = metadata.get("behavior_profile") if isinstance(metadata.get("behavior_profile"), dict) else {}

        system_prompt = self._load_prompt_text(
            metadata.get("system_prompt_file") or metadata.get("system_prompt"),
            profile_dir=profile_dir,
        )
        avatar_asset_ref = str(
            profile_ui.get("avatar_file")
            or metadata.get("avatar_file")
            or ("avatar.png" if (profile_dir / "avatar.png").exists() else "")
            or ""
        ).strip()
        legacy_bio = str(
            identity.get("bio")
            or metadata.get("bio")
            or ""
        ).strip()
        return {
            "display_name": str(identity.get("name") or metadata.get("name") or assistant_id).strip(),
            "tagline": str(identity.get("tagline") or metadata.get("tagline") or "").strip(),
            "bio": legacy_bio,
            "description": legacy_bio,
            "avatar_asset_ref": avatar_asset_ref,
            "gallery_asset_refs": self._normalize_string_list(profile_ui.get("gallery") or metadata.get("gallery")),
            "personality_traits": self._normalize_string_list(
                profile_ui.get("personality_traits") or metadata.get("personality_traits")
            ),
            "interests": self._normalize_string_list(profile_ui.get("interests") or metadata.get("interests")),
            "sync_percentage": self._normalize_sync_percentage(
                profile_ui.get("sync_percentage") or metadata.get("sync_percentage") or 85
            ),
            "character_style": str(
                profile_ui.get("character_style") or metadata.get("character_style") or ""
            ).strip(),
            "assistant_type": self.normalize_assistant_type(
                metadata.get("assistant_type")
                or behavior_profile.get("assistant_type")
                or metadata.get("assistant_mode")
                or behavior_profile.get("assistant_mode")
            ),
            "system_prompt": system_prompt,
            "system_prompts_by_level": self._load_prompt_mapping_from_metadata(metadata, profile_dir=profile_dir),
            "verbosity_target_words": behavior_profile.get("verbosity_target_words"),
            "model_params": metadata.get("llm_base_config") or metadata.get("chat_params") or {},
        }

    @staticmethod
    def _assistant_profile_json_path(
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> Path | None:
        resolved_tenant_id = str(tenant_id or "").strip()
        clean_assistant_id = str(assistant_id or "").strip().lower()
        if not resolved_tenant_id or not clean_assistant_id:
            return None
        profile_dir = workspace_paths.resolve_assistant_runtime_dir(
            clean_assistant_id,
            tenant_id=resolved_tenant_id,
            migrate=True,
        )
        if profile_dir is None:
            return None
        return profile_dir / "profile.json"

    def _load_assistant_manifest_payload(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any]:
        profile_dir = workspace_paths.resolve_assistant_runtime_dir(
            str(assistant_id or "").strip().lower(),
            tenant_id=str(tenant_id or "").strip() or None,
            migrate=True,
        )
        if profile_dir is None:
            return {}
        return self._read_json_file(profile_dir / "assistant.json")

    def _ensure_assistant_row_exists(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any] | None:
        resolved_tenant_id = str(tenant_id or "").strip()
        clean_assistant_id = str(assistant_id or "").strip().lower()
        if not resolved_tenant_id or not clean_assistant_id:
            return None

        existing = assistant_configuration_repository.get_assistant_row(
            tenant_id=resolved_tenant_id,
            assistant_id=clean_assistant_id,
        )
        if existing:
            return existing

        profile_dir = workspace_paths.resolve_assistant_runtime_dir(
            clean_assistant_id,
            tenant_id=resolved_tenant_id,
            migrate=True,
        )
        if profile_dir is None or not profile_dir.exists():
            return None

        legacy_runtime = self._load_legacy_runtime_payload(
            tenant_id=resolved_tenant_id,
            assistant_id=clean_assistant_id,
        )
        assistant_manifest = self._load_assistant_manifest_payload(
            tenant_id=resolved_tenant_id,
            assistant_id=clean_assistant_id,
        )
        display_name = self._first_non_empty(
            legacy_runtime.get("display_name"),
            assistant_manifest.get("label"),
            assistant_manifest.get("name"),
            clean_assistant_id.replace("_", " ").title(),
        )
        description = self._first_non_empty(
            legacy_runtime.get("bio"),
        )
        try:
            created = assistant_configuration_repository.create_assistant(
                tenant_id=resolved_tenant_id,
                assistant_id=clean_assistant_id,
                name=str(display_name or clean_assistant_id.replace("_", " ").title()).strip()
                    or clean_assistant_id.replace("_", " ").title(),
                description=str(description or "").strip() or None,
                config_json={},
                meta_json={},
            )
        except Exception:
            created = assistant_configuration_repository.get_assistant_row(
                tenant_id=resolved_tenant_id,
                assistant_id=clean_assistant_id,
            )
        return created or None

    def _delete_legacy_assistant_profile_json(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> bool:
        profile_path = self._assistant_profile_json_path(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if profile_path is None or not profile_path.exists() or not profile_path.is_file():
            return False
        try:
            profile_path.unlink()
        except FileNotFoundError:
            return False
        except Exception:
            return False
        return True

    @staticmethod
    def _first_non_empty(*values: Any) -> str:
        for value in values:
            cleaned = str(value or "").strip()
            if cleaned:
                return cleaned
        return ""

    def _normalize_prompt_template_inputs(
        self,
        value: Any,
        *,
        fallback: dict[str, Any] | None = None,
        fallback_display_name: str = "",
        fallback_traits: Any = None,
        fallback_interests: Any = None,
    ) -> dict[str, Any]:
        source = value if isinstance(value, dict) else {}
        base = fallback if isinstance(fallback, dict) else {}
        return {
            "display_name": self._first_non_empty(
                source.get("display_name"),
                base.get("display_name"),
                fallback_display_name,
            ),
            "age": self._normalize_prompt_template_age(source.get("age"), base.get("age")),
            "birth_city": self._first_non_empty(
                source.get("birth_city"),
                base.get("birth_city"),
            ),
            "current_city": self._first_non_empty(
                source.get("current_city"),
                base.get("current_city"),
            ),
            "job": self._first_non_empty(
                source.get("job"),
                base.get("job"),
            ),
            "traits": self._normalize_string_list(
                source.get("traits") or base.get("traits") or fallback_traits
            ),
            "interests": self._normalize_string_list(
                source.get("interests") or base.get("interests") or fallback_interests
            ),
            "life_facts": self._normalize_string_list(
                source.get("life_facts") or base.get("life_facts")
            ),
            "relationship_style": self._normalize_string_list(
                source.get("relationship_style") or base.get("relationship_style")
            ),
        }

    def normalize_config_document(
        self,
        raw: Any,
        *,
        assistant_id: str,
        row: dict[str, Any] | None = None,
        fallback_document: dict[str, Any] | None = None,
        legacy_flat: dict[str, Any] | None = None,
        legacy_runtime: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        source = raw if isinstance(raw, dict) else {}
        base_document = fallback_document if isinstance(fallback_document, dict) else {}
        legacy_flat_document = legacy_flat if isinstance(legacy_flat, dict) else {}
        legacy_runtime_document = legacy_runtime if isinstance(legacy_runtime, dict) else {}
        current_row = row if isinstance(row, dict) else {}

        merged_fields: dict[str, Any] = {}
        merged_fields.update(legacy_flat_document)
        merged_fields.update(base_document)
        merged_fields.update(source)
        normalized_fields = self.normalize_configuration(merged_fields)

        display_name = self._first_non_empty(
            source.get("display_name"),
            source.get("name"),
            base_document.get("display_name"),
            legacy_flat_document.get("display_name"),
            current_row.get("name"),
            legacy_runtime_document.get("display_name"),
            assistant_id.replace("_", " ").title(),
        )
        bio = self._first_non_empty(
            source.get("bio"),
            base_document.get("bio"),
            legacy_flat_document.get("bio"),
            legacy_runtime_document.get("bio"),
        )
        tagline = self._first_non_empty(
            source.get("tagline"),
            base_document.get("tagline"),
            legacy_flat_document.get("tagline"),
            legacy_runtime_document.get("tagline"),
        )
        avatar_asset_ref = self._first_non_empty(
            source.get("avatar_asset_ref"),
            source.get("avatar_file"),
            base_document.get("avatar_asset_ref"),
            legacy_flat_document.get("avatar_asset_ref"),
            legacy_flat_document.get("avatar_file"),
            legacy_runtime_document.get("avatar_asset_ref"),
        )
        gallery_asset_refs = self._normalize_string_list(
            source.get("gallery_asset_refs")
            or source.get("gallery")
            or base_document.get("gallery_asset_refs")
            or legacy_flat_document.get("gallery_asset_refs")
            or legacy_flat_document.get("gallery")
            or legacy_runtime_document.get("gallery_asset_refs")
        )
        personality_traits = self._normalize_string_list(
            source.get("personality_traits")
            or base_document.get("personality_traits")
            or legacy_flat_document.get("personality_traits")
            or legacy_runtime_document.get("personality_traits")
        )
        interests = self._normalize_string_list(
            source.get("interests")
            or base_document.get("interests")
            or legacy_flat_document.get("interests")
            or legacy_runtime_document.get("interests")
        )
        character_style = self._first_non_empty(
            source.get("character_style"),
            base_document.get("character_style"),
            legacy_flat_document.get("character_style"),
            legacy_runtime_document.get("character_style"),
        )
        sync_percentage = self._normalize_sync_percentage(
            source.get("sync_percentage")
            or base_document.get("sync_percentage")
            or legacy_flat_document.get("sync_percentage")
            or legacy_runtime_document.get("sync_percentage")
            or 85
        )
        prompt_template_inputs = self._normalize_prompt_template_inputs(
            source.get("prompt_template_inputs"),
            fallback=base_document.get("prompt_template_inputs") or legacy_flat_document.get("prompt_template_inputs"),
            fallback_display_name=display_name,
            fallback_traits=personality_traits,
            fallback_interests=interests,
        )

        return {
            "schema_version": _CONFIG_SCHEMA_VERSION,
            "display_name": display_name,
            "tagline": tagline,
            "bio": bio,
            "description": bio,
            "avatar_asset_ref": avatar_asset_ref,
            "gallery_asset_refs": gallery_asset_refs,
            "personality_traits": personality_traits,
            "interests": interests,
            "sync_percentage": sync_percentage,
            "character_style": character_style,
            "prompt_template_inputs": prompt_template_inputs,
            **normalized_fields,
        }

    def ensure_canonical_configuration(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        row: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]] | tuple[None, None]:
        current_row = row or self._ensure_assistant_row_exists(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if not current_row:
            return None, None
        current_document = dict(current_row.get("config_json") or {})
        current_meta = dict(current_row.get("meta_json") or {})
        legacy_flat = current_meta.get(_CONFIG_KEY) if isinstance(current_meta.get(_CONFIG_KEY), dict) else {}
        legacy_runtime = self._load_legacy_runtime_payload(tenant_id=tenant_id, assistant_id=assistant_id)
        canonical_document = self.normalize_config_document(
            current_document,
            assistant_id=assistant_id,
            row=current_row,
            fallback_document=current_document,
            legacy_flat=legacy_flat,
            legacy_runtime=legacy_runtime,
        )
        next_meta = dict(current_meta)
        next_meta.pop(_CONFIG_KEY, None)
        current_name = str(current_row.get("name") or "").strip()
        current_description = str(current_row.get("description") or "").strip()
        if (
            current_document != canonical_document
            or current_meta != next_meta
            or current_name != str(canonical_document.get("display_name") or "").strip()
            or current_description != str(canonical_document.get("description") or "").strip()
        ):
            try:
                updated = assistant_configuration_repository.update_assistant(
                    tenant_id=str(tenant_id or current_row.get("tenant_id") or "").strip(),
                    assistant_id=assistant_id,
                    name=str(canonical_document.get("display_name") or current_name or assistant_id).strip(),
                    description=str(canonical_document.get("description") or "").strip(),
                    config_json=canonical_document,
                    meta_json=next_meta,
                )
            except Exception:
                updated = None
            if updated:
                current_row = updated
        self._delete_legacy_assistant_profile_json(
            tenant_id=str(tenant_id or current_row.get("tenant_id") or "").strip() or None,
            assistant_id=assistant_id,
        )
        return current_row, canonical_document

    def migrate_all_assistants(self, *, tenant_id: str | None = None) -> dict[str, Any]:
        migrated = 0
        scanned = 0
        offset = 0
        while True:
            rows = assistant_configuration_repository.list_assistants(
                tenant_id=tenant_id,
                limit=200,
                offset=offset,
            )
            if not rows:
                break
            for row in rows:
                scanned += 1
                before_document = dict(row.get("config_json") or {})
                before_meta = dict(row.get("meta_json") or {})
                before_name = str(row.get("name") or "").strip()
                before_description = str(row.get("description") or "").strip()
                profile_path = self._assistant_profile_json_path(
                    tenant_id=row.get("tenant_id"),
                    assistant_id=str(row.get("assistant_id") or ""),
                )
                had_legacy_profile = bool(profile_path and profile_path.exists())
                _, canonical_document = self.ensure_canonical_configuration(
                    tenant_id=row.get("tenant_id"),
                    assistant_id=str(row.get("assistant_id") or ""),
                    row=row,
                )
                if canonical_document is None:
                    continue
                has_mirrored_name_change = before_name != str(canonical_document.get("display_name") or "").strip()
                has_mirrored_description_change = before_description != str(canonical_document.get("description") or "").strip()
                profile_deleted = bool(profile_path and had_legacy_profile and not profile_path.exists())
                if (
                    before_document != canonical_document
                    or _CONFIG_KEY in before_meta
                    or has_mirrored_name_change
                    or has_mirrored_description_change
                    or profile_deleted
                ):
                    migrated += 1
            offset += len(rows)
        return {"scanned": scanned, "migrated": migrated}

    def normalize_configuration(
        self,
        raw: Any,
        *,
        fallback_assistant_type: str | None = None,
        fallback_theme_variant: str | None = None,
        fallback_theme_primary_color: str | None = None,
        fallback_theme_palettes: list[dict[str, Any]] | None = None,
        fallback_sellable_media_types: dict[str, Any] | None = None,
        fallback_voice_service_enabled: bool | None = None,
        fallback_persistent_memory_enabled: bool | None = None,
    ) -> dict[str, Any]:
        config = raw if isinstance(raw, dict) else {}
        system_prompt = str(config.get("system_prompt") or "").strip()
        verbosity = config.get("verbosity_target_words")
        try:
            verbosity_target_words = max(20, int(verbosity)) if verbosity not in (None, "") else None
        except Exception:
            verbosity_target_words = None
        assistant_type = self.normalize_assistant_type(config.get("assistant_type") or fallback_assistant_type)
        system_prompts_by_level = self._normalize_prompt_mapping(config.get("system_prompts_by_level"))
        if assistant_type != "relationship":
            system_prompts_by_level = {}
        normalized_theme_variant = self.normalize_theme_variant(
            config.get("theme_variant"),
            fallback_theme_variant,
        )
        normalized_theme_primary_color = self.normalize_theme_primary_color(
            config.get("theme_primary_color"),
            fallback_theme_primary_color
            or _DEFAULT_THEME_PRIMARY_COLORS.get(normalized_theme_variant or "")
            or None,
        )
        normalized_theme_palettes = self.normalize_theme_palettes(
            config.get("theme_palettes"),
            fallback=fallback_theme_palettes,
        )
        normalized_prompt_template_inputs = self._normalize_prompt_template_inputs(
            config.get("prompt_template_inputs"),
            fallback_display_name=str(config.get("display_name") or "").strip(),
            fallback_traits=config.get("personality_traits"),
            fallback_interests=config.get("interests"),
        )
        out = {
            "assistant_type": assistant_type,
            "theme_palettes": normalized_theme_palettes,
            "system_prompt": system_prompt,
            "system_prompts_by_level": system_prompts_by_level,
            "verbosity_target_words": verbosity_target_words,
            "model_params": self._normalize_model_params(config.get("model_params")),
            "prompt_template_inputs": normalized_prompt_template_inputs,
            "sellable_media_types": self.normalize_sellable_media_types(
                config.get("sellable_media_types"),
                fallback=fallback_sellable_media_types,
            ),
            "voice_service_enabled": self.normalize_voice_service_enabled(
                config.get("voice_service_enabled"),
                fallback=fallback_voice_service_enabled,
            ),
            "persistent_memory_enabled": self.normalize_persistent_memory_enabled(
                config.get("persistent_memory_enabled"),
                fallback=fallback_persistent_memory_enabled,
            ),
        }
        if normalized_theme_variant:
            out["theme_variant"] = normalized_theme_variant
        if normalized_theme_primary_color:
            out["theme_primary_color"] = normalized_theme_primary_color
        return out

    def get_stored_configuration(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any] | None:
        row, canonical_document = self.ensure_canonical_configuration(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if not row or canonical_document is None:
            return None
        return self.normalize_configuration(canonical_document)

    def get_stored_config_document(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any] | None:
        _, canonical_document = self.ensure_canonical_configuration(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if canonical_document is None:
            return None
        return dict(canonical_document)

    def get_stored_theme_variant(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        default: str | None = None,
    ) -> str | None:
        stored = self.get_stored_configuration(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        return self.normalize_theme_variant(stored.get("theme_variant"), default)

    def get_stored_theme_primary_color(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        default: str | None = None,
    ) -> str | None:
        stored = self.get_stored_configuration(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        fallback_variant = self.normalize_theme_variant(stored.get("theme_variant"), "pink") or "pink"
        return self.normalize_theme_primary_color(
            stored.get("theme_primary_color"),
            default or _DEFAULT_THEME_PRIMARY_COLORS.get(fallback_variant),
        )

    def get_sellable_media_types(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, bool]:
        stored = self.get_stored_configuration(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        return self.normalize_sellable_media_types(stored.get("sellable_media_types"))

    def get_persistent_memory_enabled(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        default: bool = _DEFAULT_PERSISTENT_MEMORY_ENABLED,
    ) -> bool:
        stored = self.get_stored_configuration(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        return self.normalize_persistent_memory_enabled(
            stored.get("persistent_memory_enabled"),
            fallback=default,
        )

    def get_voice_service_enabled(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        default: bool = _DEFAULT_VOICE_SERVICE_ENABLED,
    ) -> bool:
        stored = self.get_stored_configuration(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        return self.normalize_voice_service_enabled(
            stored.get("voice_service_enabled"),
            fallback=default,
        )

    def get_runtime_overrides(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any]:
        stored = self.get_stored_configuration(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        model_params = dict(stored.get("model_params") or {})
        stored_assistant_type = str(stored.get("assistant_type") or "").strip()
        out = {
            "assistant_type": self.normalize_assistant_type(stored_assistant_type) if stored_assistant_type else "",
            "system_prompt": str(stored.get("system_prompt") or "").strip(),
            "system_prompts_by_level": dict(stored.get("system_prompts_by_level") or {}),
            "verbosity_target_words": stored.get("verbosity_target_words"),
            "model_params": model_params,
            "sellable_media_types": self.normalize_sellable_media_types(stored.get("sellable_media_types")),
            "voice_service_enabled": self.normalize_voice_service_enabled(
                stored.get("voice_service_enabled")
            ),
            "persistent_memory_enabled": self.normalize_persistent_memory_enabled(
                stored.get("persistent_memory_enabled")
            ),
        }
        stored_theme_variant = self.normalize_theme_variant(stored.get("theme_variant"))
        if stored_theme_variant:
            out["theme_variant"] = stored_theme_variant
        stored_theme_primary_color = self.normalize_theme_primary_color(
            stored.get("theme_primary_color"),
            _DEFAULT_THEME_PRIMARY_COLORS.get(stored_theme_variant or "pink"),
        )
        if stored_theme_primary_color:
            out["theme_primary_color"] = stored_theme_primary_color
        return out

    def get_avatar_asset_ref(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> str:
        stored = self.get_stored_config_document(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        return str(stored.get("avatar_asset_ref") or "").strip()

    def get_gallery_asset_refs(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> list[str]:
        stored = self.get_stored_config_document(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        return self._normalize_string_list(stored.get("gallery_asset_refs"))

    def get_identity_projection(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any]:
        stored = self.get_stored_config_document(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        bio = str(stored.get("bio") or "").strip()
        return {
            "display_name": str(stored.get("display_name") or "").strip(),
            "tagline": str(stored.get("tagline") or "").strip(),
            "bio": bio,
            "description": bio,
            "personality_traits": self._normalize_string_list(stored.get("personality_traits")),
            "interests": self._normalize_string_list(stored.get("interests")),
            "sync_percentage": self._normalize_sync_percentage(stored.get("sync_percentage") or 85),
            "character_style": str(stored.get("character_style") or "").strip(),
        }

    def get_catalog_projection(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any]:
        resolved_tenant_id = str(tenant_id or "").strip()
        clean_assistant_id = str(assistant_id or "").strip().lower()
        if not resolved_tenant_id:
            raise ValueError("tenant_id is required")
        if not clean_assistant_id:
            raise ValueError("assistant_id is required")

        row, canonical_document = self.ensure_canonical_configuration(
            tenant_id=resolved_tenant_id,
            assistant_id=clean_assistant_id,
        )
        row = row or {}
        stored_document = dict(canonical_document or {})
        normalized_config = self.normalize_configuration(stored_document)
        fallback_theme_variant = self.normalize_theme_variant(
            normalized_config.get("theme_variant"),
            None,
        ) or "pink"
        if not normalized_config.get("theme_variant"):
            fallback_theme_variant = self.get_stored_theme_variant(
                tenant_id=resolved_tenant_id,
                assistant_id=clean_assistant_id,
                default="pink",
            ) or fallback_theme_variant
        fallback_theme_primary_color = self.normalize_theme_primary_color(
            normalized_config.get("theme_primary_color"),
            None,
        )
        if not fallback_theme_primary_color:
            fallback_theme_primary_color = self.get_stored_theme_primary_color(
                tenant_id=resolved_tenant_id,
                assistant_id=clean_assistant_id,
                default=_DEFAULT_THEME_PRIMARY_COLORS.get(fallback_theme_variant),
            )
        fallback_sellable_media_types = self.normalize_sellable_media_types(
            normalized_config.get("sellable_media_types"),
            fallback=None,
        )
        if not normalized_config.get("sellable_media_types"):
            fallback_sellable_media_types = self.get_sellable_media_types(
                tenant_id=resolved_tenant_id,
                assistant_id=clean_assistant_id,
            )
        fallback_voice_service_enabled = self.normalize_voice_service_enabled(
            normalized_config.get("voice_service_enabled"),
            fallback=None,
        )
        if "voice_service_enabled" not in normalized_config:
            fallback_voice_service_enabled = self.get_voice_service_enabled(
                tenant_id=resolved_tenant_id,
                assistant_id=clean_assistant_id,
                default=_DEFAULT_VOICE_SERVICE_ENABLED,
            )

        bio = str(stored_document.get("bio") or "").strip()
        return {
            "display_name": str(
                stored_document.get("display_name")
                or row.get("name")
                or clean_assistant_id.replace("_", " ").title()
            ).strip() or clean_assistant_id.replace("_", " ").title(),
            "tagline": str(stored_document.get("tagline") or "").strip(),
            "bio": bio,
            "description": bio,
            "assistant_type": self.normalize_assistant_type(
                normalized_config.get("assistant_type")
            ),
            "theme_variant": self.normalize_theme_variant(
                normalized_config.get("theme_variant"),
                fallback_theme_variant,
            ),
            "theme_primary_color": fallback_theme_primary_color,
            "sellable_media_types": fallback_sellable_media_types,
            "voice_service_enabled": fallback_voice_service_enabled,
            "avatar_asset_ref": str(stored_document.get("avatar_asset_ref") or "").strip(),
        }

    def update_avatar_asset_ref(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        avatar_asset_ref: str | None,
    ) -> dict[str, Any]:
        row, current_document = self.ensure_canonical_configuration(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if not row or current_document is None:
            raise ValueError(f"Assistant '{assistant_id}' non trouve")
        next_document = self.normalize_config_document(
            {"avatar_asset_ref": str(avatar_asset_ref or "").strip()},
            assistant_id=assistant_id,
            row=row,
            fallback_document=current_document,
        )
        meta_json = dict(row.get("meta_json") or {})
        meta_json.pop(_CONFIG_KEY, None)
        updated = assistant_configuration_repository.update_assistant(
            tenant_id=str(tenant_id or row.get("tenant_id") or "").strip(),
            assistant_id=assistant_id,
            name=str(next_document.get("display_name") or row.get("name") or assistant_id).strip(),
            description=str(next_document.get("description") or "").strip(),
            config_json=next_document,
            meta_json=meta_json,
        )
        if not updated:
            raise ValueError(f"Assistant '{assistant_id}' non trouve")
        return next_document

    def get_effective_configuration(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        fallback_profile: Any | None = None,
        tenant_meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        runtime = self.get_runtime_overrides(tenant_id=tenant_id, assistant_id=assistant_id)
        canonical_document = self.get_stored_config_document(tenant_id=tenant_id, assistant_id=assistant_id) or {}
        has_canonical_document = bool(canonical_document)
        runtime_resolution = runtime_inheritance_service.resolve_tenant_runtime(meta_json=tenant_meta_json)
        generation_defaults = system_configuration_service.get_generation_defaults()
        profile = fallback_profile
        assistant_type = self.normalize_assistant_type(
            runtime.get("assistant_type") or (None if has_canonical_document else getattr(profile, "assistant_type", None))
        )
        base_model_params = self._drop_global_generation_model_params(
            {} if has_canonical_document else dict(getattr(profile, "model_params", {}) or {})
        )
        merged_model_params = dict(base_model_params)
        merged_model_params.update(
            self._drop_global_generation_model_params(
                self._filter_runtime_model_params(
                    model_params=dict(runtime.get("model_params") or {}),
                    model_controls=dict(runtime_resolution.get("model_controls") or {}),
                )
            )
        )
        merged_model_params.update(
            dict(generation_defaults.get("model_params") or {})
        )
        chat_model = str(
            (runtime_resolution.get("effective_runtime") or {}).get("chat_model")
            or system_configuration_service.get_default_chat_model()
            or settings.openai_final_response_model
        ).strip()
        if chat_model:
            merged_model_params["model"] = chat_model
        base_prompts: dict[str, str] = {}
        if assistant_type == "relationship":
            base_prompts = {
                str(level): str(prompt or "").strip()
                for level, prompt in (
                    {}
                    if has_canonical_document
                    else dict(getattr(profile, "system_prompts_by_level", {}) or {})
                ).items()
                if str(prompt or "").strip()
            }
            override_prompts = dict(runtime.get("system_prompts_by_level") or {})
            base_prompts.update(override_prompts)
        effective_theme_variant = self.normalize_theme_variant(runtime.get("theme_variant"), "pink") or "pink"
        effective_theme_primary_color = self.normalize_theme_primary_color(
            runtime.get("theme_primary_color"),
            _DEFAULT_THEME_PRIMARY_COLORS.get(effective_theme_variant),
        )
        return {
            "assistant_type": assistant_type,
            "chat_model": chat_model,
            "system_prompt": str(
                runtime.get("system_prompt") or ("" if has_canonical_document else getattr(profile, "system_prompt", "")) or ""
            ).strip(),
            "system_prompts_by_level": base_prompts,
            "verbosity_target_words": int(
                generation_defaults.get("verbosity_target_words")
                or 60
            ),
            "model_params": merged_model_params,
            "theme_variant": effective_theme_variant,
            "theme_primary_color": effective_theme_primary_color,
            "sellable_media_types": self.normalize_sellable_media_types(runtime.get("sellable_media_types")),
            "voice_service_enabled": self.normalize_voice_service_enabled(
                runtime.get("voice_service_enabled")
            ),
            "persistent_memory_enabled": self.normalize_persistent_memory_enabled(
                runtime.get("persistent_memory_enabled")
            ),
        }

    def get_configuration_payload(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        fallback_profile: Any | None = None,
        tenant_meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        row, canonical_document = self.ensure_canonical_configuration(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if not row or canonical_document is None:
            raise ValueError(f"Assistant '{assistant_id}' non trouve")
        effective = self.get_effective_configuration(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
            fallback_profile=fallback_profile,
            tenant_meta_json=tenant_meta_json,
        )
        runtime_resolution = runtime_inheritance_service.resolve_tenant_runtime(meta_json=tenant_meta_json)
        inherited_runtime = dict(runtime_resolution.get("effective_runtime") or {})
        inherited_chat_provider = str(inherited_runtime.get("chat_provider") or "").strip()
        inherited_chat_model = str(inherited_runtime.get("chat_model") or "").strip()
        avatar_asset_ref = str(canonical_document.get("avatar_asset_ref") or "").strip() or None
        admin_configuration = dict(effective)
        admin_configuration["theme_palettes"] = self.normalize_theme_palettes(canonical_document.get("theme_palettes"))
        admin_configuration["prompt_template_inputs"] = self._normalize_prompt_template_inputs(
            canonical_document.get("prompt_template_inputs"),
            fallback_display_name=str(canonical_document.get("display_name") or assistant_id).strip(),
            fallback_traits=canonical_document.get("personality_traits"),
            fallback_interests=canonical_document.get("interests"),
        )
        return {
            "tenant_id": row.get("tenant_id"),
            "assistant_id": row.get("assistant_id"),
            "name": canonical_document.get("display_name") or row.get("name"),
            "bio": canonical_document.get("bio") or "",
            "description": canonical_document.get("description") or "",
            "avatar_asset_ref": avatar_asset_ref,
            "avatar_url": row.get("avatar_url") or getattr(fallback_profile, "avatar_url", None),
            "status": row.get("status"),
            "runtime_policy": dict(runtime_resolution.get("runtime_policy") or {}),
            "runtime_inheritance": {
                "policy_source": runtime_resolution.get("policy_source"),
                "available_provider_ids": list(runtime_resolution.get("available_provider_ids") or []),
                "available_models": list(runtime_resolution.get("available_models") or []),
                "available_model_catalog": list(runtime_resolution.get("available_model_catalog") or []),
                "effective_runtime": inherited_runtime,
                "inherited_safety": dict(runtime_resolution.get("inherited_safety") or {}),
            },
            "model_controls": dict(runtime_resolution.get("model_controls") or {}),
            "inherited_runtime": inherited_runtime,
            "inherited_chat_model_catalog_entry": next(
                (
                    item
                    for item in runtime_resolution.get("available_model_catalog") or []
                    if str(item.get("provider_id") or "").strip().lower() == inherited_chat_provider
                    and str(item.get("model_id") or "").strip() == inherited_chat_model
                ),
                system_configuration_service.get_default_chat_model_catalog_entry(),
            ),
            "inherited_tts_model_catalog_entry": system_configuration_service.get_default_tts_model_catalog_entry(),
            "available_models": list(runtime_resolution.get("available_models") or []),
            "available_model_catalog": list(runtime_resolution.get("available_model_catalog") or []),
            "configuration": admin_configuration,
            "updated_at": row.get("updated_at"),
        }

    def update_configuration(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        row, current_document = self.ensure_canonical_configuration(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if not row or current_document is None:
            raise ValueError(f"Assistant '{assistant_id}' non trouve")
        next_document = self.normalize_config_document(
            payload,
            assistant_id=assistant_id,
            row=row,
            fallback_document=current_document,
        )
        meta_json = dict(row.get("meta_json") or {})
        meta_json.pop(_CONFIG_KEY, None)
        updated = assistant_configuration_repository.update_assistant(
            tenant_id=str(tenant_id or row.get("tenant_id") or "").strip(),
            assistant_id=assistant_id,
            name=str(next_document.get("display_name") or row.get("name") or assistant_id).strip(),
            description=str(next_document.get("description") or "").strip(),
            config_json=next_document,
            meta_json=meta_json,
        )
        if not updated:
            raise ValueError(f"Assistant '{assistant_id}' non trouve")
        return {
            "tenant_id": updated.get("tenant_id"),
            "assistant_id": updated.get("assistant_id"),
            "name": updated.get("name"),
            "description": updated.get("description"),
            "status": updated.get("status"),
            "updated_at": updated.get("updated_at"),
        }


assistant_configuration_service = AssistantConfigurationService()

"""
Service de gestion des profils assistant.
Charge les profils depuis les fichiers locaux metadata.json du runtime.
"""

import logging
import json
from pathlib import Path
from typing import Dict, List, Optional
import re
from types import SimpleNamespace

from backend_shared.assistants.configuration_service import assistant_configuration_service
from backend_shared.assets.service import assistant_assets_service
from backend_shared.media.image_variants import is_image_file
from backend_shared.media.media_paths import asset_urls
from backend_shared.models.dto import AIProfileDTO, ProfileBoundaries
from backend_shared.storage.paths import workspace_paths

logger = logging.getLogger(__name__)


class ProfileService:
    """Service de gestion des profils assistant (stockage runtime local)."""

    def __init__(self):
        pass

    @staticmethod
    def _require_tenant_id(tenant_id: str | None) -> str:
        resolved_tenant_id = str(tenant_id or "").strip()
        if not resolved_tenant_id:
            raise ValueError("tenant_id is required")
        return resolved_tenant_id

    def _profile_dir_for(self, assistant_id: str, *, tenant_id: str | None = None) -> Optional[Path]:
        if not assistant_id:
            return None
        return workspace_paths.resolve_assistant_runtime_dir(
            assistant_id,
            tenant_id=self._require_tenant_id(tenant_id),
            migrate=True,
        )

    @staticmethod
    def _load_prompt_text(raw_value: object, *, profile_dir: Path) -> str:
        text = str(raw_value or "").strip()
        if not text:
            return ""
        candidate = profile_dir / text
        if candidate.exists() and candidate.is_file():
            try:
                return candidate.read_text(encoding="utf-8").strip()
            except Exception as exc:
                logger.warning("Error loading prompt file %s: %s", candidate, exc)
        return text

    @staticmethod
    def _load_prompt_file(raw_value: object, *, profile_dir: Path) -> str:
        text = str(raw_value or "").strip()
        if not text:
            return ""
        candidate = profile_dir / text
        if not candidate.exists() or not candidate.is_file():
            logger.warning("Prompt file not found for profile: %s", candidate)
            return ""
        try:
            return candidate.read_text(encoding="utf-8").strip()
        except Exception as exc:
            logger.warning("Error loading prompt file %s: %s", candidate, exc)
            return ""

    def _load_system_prompts_by_level(self, metadata: dict, *, profile_dir: Path) -> Dict[int, str]:
        raw_mapping = metadata.get("system_prompts_by_level") or {}
        if not isinstance(raw_mapping, dict):
            return {}
        prompts_by_level: Dict[int, str] = {}
        for raw_level, raw_prompt in raw_mapping.items():
            try:
                level = int(raw_level)
            except Exception:
                continue
            if level < 1:
                continue
            prompt_text = self._load_prompt_text(raw_prompt, profile_dir=profile_dir)
            if prompt_text:
                prompts_by_level[level] = prompt_text
        return prompts_by_level

    def _from_local_metadata(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        tenant_meta_json: dict | None = None,
    ) -> Optional[AIProfileDTO]:
        resolved_tenant_id = self._require_tenant_id(tenant_id)
        profile_dir = self._profile_dir_for(assistant_id, tenant_id=resolved_tenant_id)
        if not profile_dir:
            return None
        
        meta_file = profile_dir / "metadata.json"
        if not meta_file.exists():
            return None

        try:
            with open(meta_file, 'r', encoding='utf-8-sig') as f:
                metadata = json.load(f)
        except Exception as e:
            logger.error(f"Error loading metadata for {assistant_id}: {e}")
            return None

        details = asset_urls(profile_dir, assistant_id, tenant_id=resolved_tenant_id)
        projection = assistant_configuration_service.get_identity_projection(
            tenant_id=resolved_tenant_id,
            assistant_id=assistant_id.lower(),
        )
        name = str(projection.get("display_name") or assistant_id).strip() or assistant_id
        tagline = str(projection.get("tagline") or "").strip()
        bio = str(projection.get("bio") or "").strip()
        avatar_asset_ref = assistant_configuration_service.get_avatar_asset_ref(
            tenant_id=resolved_tenant_id,
            assistant_id=assistant_id.lower(),
        )
        gallery = assistant_configuration_service.get_gallery_asset_refs(
            tenant_id=resolved_tenant_id,
            assistant_id=assistant_id.lower(),
        )
        personality_traits = list(projection.get("personality_traits") or [])
        interests = list(projection.get("interests") or [])
        sync_percentage = int(projection.get("sync_percentage") or 85)
        character_style = str(projection.get("character_style") or "").strip()

        # LLM core config is technical, so metadata is the source of truth.
        model_params = metadata.get("llm_base_config") or metadata.get("chat_params") or {}
        system_prompt = self._load_prompt_file(
            metadata.get("system_prompt_file") or "",
            profile_dir=profile_dir,
        ) or str(metadata.get("system_prompt") or "").strip()
        system_prompts_by_level = self._load_system_prompts_by_level(metadata, profile_dir=profile_dir)
        behavior_profile = metadata.get("behavior_profile") or {}
        assistant_type = assistant_configuration_service.normalize_assistant_type(
            metadata.get("assistant_type")
            or behavior_profile.get("assistant_type")
            or metadata.get("assistant_mode")
            or behavior_profile.get("assistant_mode")
        )
        verbosity_target_words = int(behavior_profile.get("verbosity_target_words") or 60)

        try:
            effective_configuration = assistant_configuration_service.get_effective_configuration(
                tenant_id=resolved_tenant_id,
                assistant_id=assistant_id.lower(),
                tenant_meta_json=tenant_meta_json,
                fallback_profile=SimpleNamespace(
                    system_prompt=system_prompt,
                    system_prompts_by_level=system_prompts_by_level,
                    verbosity_target_words=verbosity_target_words,
                    model_params=model_params,
                    assistant_type=assistant_type,
                ),
            )
        except Exception as exc:
            logger.warning("Assistant configuration DB override unavailable for %s: %s", assistant_id, exc)
            effective_configuration = {
                "assistant_type": assistant_type,
                "system_prompt": system_prompt,
                "system_prompts_by_level": system_prompts_by_level,
                "verbosity_target_words": verbosity_target_words,
                "model_params": dict(model_params or {}),
            }

        model_params = dict(effective_configuration.get("model_params") or {})
        assistant_type = assistant_configuration_service.normalize_assistant_type(
            effective_configuration.get("assistant_type") or assistant_type
        )
        system_prompt = str(effective_configuration.get("system_prompt") or system_prompt or "").strip()
        system_prompts_by_level = {
            int(level): str(prompt or "").strip()
            for level, prompt in dict(effective_configuration.get("system_prompts_by_level") or {}).items()
            if str(prompt or "").strip()
        }
        try:
            verbosity_target_words = max(
                20,
                int(effective_configuration.get("verbosity_target_words") or verbosity_target_words or 60),
            )
        except Exception:
            verbosity_target_words = max(20, int(verbosity_target_words or 60))

        return AIProfileDTO(
            assistant_id=assistant_id.lower(),
            name=name,
            tagline=tagline,
            bio=bio,
            assistant_type=assistant_type,
            avatar=avatar_asset_ref,
            gallery=gallery,
            personality_traits=personality_traits,
            interests=interests,
            system_prompt=system_prompt,
            system_prompts_by_level=system_prompts_by_level,
            sync_percentage=sync_percentage,
            model_params=model_params,
            verbosity_target_words=verbosity_target_words,
            character_style=character_style,
            boundaries=ProfileBoundaries(
                nsfw=True,  # Default for standalone assistant runtimes if not specified
                allowed_content=[],
                forbidden_content=[]
            ),
            avatar_url=details["avatar_url"],
            gallery_urls=details["gallery_urls"],
        )

    def get_all_profiles(self, *, tenant_id: str) -> List[AIProfileDTO]:
        """Retourne tous les profils trouves localement."""
        resolved_tenant_id = self._require_tenant_id(tenant_id)
        out: List[AIProfileDTO] = []
        seen: set[str] = set()
        for d in workspace_paths.iter_assistant_runtime_dirs(tenant_id=resolved_tenant_id):
            assistant_id = d.name.lower()
            if assistant_id in seen:
                continue
            seen.add(assistant_id)
            profile = self._from_local_metadata(assistant_id, tenant_id=resolved_tenant_id)
            if profile:
                out.append(profile)
        return out

    def get_profile_by_id(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        tenant_meta_json: dict | None = None,
    ) -> Optional[AIProfileDTO]:
        return self._from_local_metadata(
            assistant_id,
            tenant_id=tenant_id,
            tenant_meta_json=tenant_meta_json,
        )

    @staticmethod
    def resolve_system_prompt(profile: AIProfileDTO, *, relationship_level: int | None = None) -> str:
        base_prompt = str(profile.system_prompt or "").strip()
        if assistant_configuration_service.normalize_assistant_type(getattr(profile, "assistant_type", None)) != "relationship":
            return base_prompt
        level = max(1, int(relationship_level or 1))
        prompts_by_level = {
            int(lvl): str(prompt or "").strip()
            for lvl, prompt in dict(profile.system_prompts_by_level or {}).items()
            if str(prompt or "").strip()
        }
        if prompts_by_level:
            eligible_levels = sorted(lvl for lvl in prompts_by_level.keys() if lvl <= level)
            if eligible_levels:
                level_prompt = str(prompts_by_level[eligible_levels[-1]] or "").strip()
                if base_prompt and level_prompt:
                    return f"{base_prompt}\n\n{level_prompt}"
                if level_prompt:
                    return level_prompt
        return base_prompt

    def get_profile_dir(self, assistant_id: str, *, tenant_id: str | None = None) -> Optional[Path]:
        return self._profile_dir_for(assistant_id, tenant_id=tenant_id)

    def get_avatar_path(self, assistant_id: str, *, tenant_id: str | None = None) -> Optional[Path]:
        avatar_asset_ref = assistant_configuration_service.get_avatar_asset_ref(
            tenant_id=tenant_id,
            assistant_id=assistant_id,
        )
        if avatar_asset_ref:
            avatar_path = self._resolve_avatar_asset_ref_path(
                assistant_id,
                tenant_id=tenant_id,
                avatar_asset_ref=avatar_asset_ref,
            )
            if avatar_path and avatar_path.exists() and avatar_path.is_file():
                return avatar_path
        return None

    def _resolve_avatar_asset_ref_path(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        avatar_asset_ref: str | None = None,
    ) -> Path | None:
        normalized_avatar_asset_ref = str(avatar_asset_ref or "").strip()
        if not normalized_avatar_asset_ref:
            return None
        avatar_path = assistant_assets_service.resolve_asset_ref_to_path(
            normalized_avatar_asset_ref,
            assistant_id=assistant_id,
            tenant_id=tenant_id,
        )
        if avatar_path is not None:
            return avatar_path
        if "/" in normalized_avatar_asset_ref:
            return None
        profile_dir = self.get_profile_dir(assistant_id, tenant_id=tenant_id)
        if profile_dir is None:
            return None
        candidate = profile_dir / normalized_avatar_asset_ref
        if candidate.exists() and candidate.is_file():
            return candidate
        return None

    def update_avatar_asset_ref(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        avatar_asset_ref: str | None = None,
    ) -> str | None:
        resolved_tenant_id = self._require_tenant_id(tenant_id)
        normalized_avatar_asset_ref = str(avatar_asset_ref or "").strip()
        if normalized_avatar_asset_ref:
            avatar_path = self._resolve_avatar_asset_ref_path(
                assistant_id,
                tenant_id=resolved_tenant_id,
                avatar_asset_ref=normalized_avatar_asset_ref,
            )
            if avatar_path is None or not avatar_path.exists() or not avatar_path.is_file():
                raise ValueError("assistant_avatar_source_not_found")
            if not is_image_file(avatar_path):
                raise ValueError("assistant_avatar_must_be_image")
        assistant_configuration_service.update_avatar_asset_ref(
            tenant_id=resolved_tenant_id,
            assistant_id=assistant_id,
            avatar_asset_ref=normalized_avatar_asset_ref or None,
        )
        return normalized_avatar_asset_ref or None

    def update_avatar_file(
        self,
        assistant_id: str,
        *,
        tenant_id: str | None = None,
        avatar_file: str | None = None,
    ) -> str | None:
        return self.update_avatar_asset_ref(
            assistant_id,
            tenant_id=tenant_id,
            avatar_asset_ref=avatar_file,
        )

    def persona_canonical_text(self, profile: AIProfileDTO) -> str:
        """Retourne le texte canonique du persona pour le filtre anti-persona.
        Combine le system_prompt, le bio et les traits de personnalité."""
        parts = []
        if profile.system_prompt:
            parts.append(profile.system_prompt)
        if profile.bio:
            parts.append(profile.bio)
        if profile.personality_traits:
            parts.append(" ".join(profile.personality_traits))
        return "\n".join(parts)

    def reload_profiles(self) -> None:
        return None


# Instance singleton
ia_service = ProfileService()

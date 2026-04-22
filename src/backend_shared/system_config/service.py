from __future__ import annotations

from typing import Any

from backend_shared.core.config import settings
from backend_shared.system_config.defaults import (
    build_default_generation_defaults,
    build_default_model_catalog,
    build_default_provider_configs,
    build_default_system_configuration_payload,
)
from backend_shared.system_config.normalization import (
    normalize_generation_defaults,
    normalize_model_catalog,
    normalize_models,
    normalize_pricing,
    normalize_provider_config,
    normalize_system_configuration_payload,
    summarize_from_catalog,
)
from backend_shared.system_config.provider_catalog import sync_provider_catalog
from backend_shared.system_config.repository import system_configuration_repository


class SystemConfigurationService:
    @staticmethod
    def _default_model_catalog() -> dict[str, list[dict[str, Any]]]:
        return build_default_model_catalog()

    @staticmethod
    def _default_generation_defaults() -> dict[str, Any]:
        return build_default_generation_defaults()

    @classmethod
    def _default_provider_configs(cls) -> list[dict[str, Any]]:
        return build_default_provider_configs()

    @classmethod
    def _default_payload(cls) -> dict[str, Any]:
        return build_default_system_configuration_payload()

    @staticmethod
    def _normalize_pricing(value: Any) -> dict[str, float]:
        return normalize_pricing(value)

    @staticmethod
    def _normalize_generation_defaults(value: Any) -> dict[str, Any]:
        return normalize_generation_defaults(value)

    @staticmethod
    def _normalize_models(values: Any) -> list[str]:
        return normalize_models(values)

    @classmethod
    def _normalize_model_catalog(cls, values: Any) -> list[dict[str, Any]]:
        return normalize_model_catalog(values)

    @classmethod
    def _summary_from_catalog(
        cls,
        *,
        default_chat_model: str,
        default_tts_model: str,
        model_catalog: list[dict[str, Any]],
    ) -> dict[str, float]:
        return summarize_from_catalog(
            default_chat_model=default_chat_model,
            default_tts_model=default_tts_model,
            model_catalog=model_catalog,
        )

    @classmethod
    def _normalize_provider_config(cls, value: Any) -> dict[str, Any] | None:
        return normalize_provider_config(value)

    @classmethod
    def normalize_payload(cls, raw: Any) -> dict[str, Any]:
        return normalize_system_configuration_payload(raw)

    def ensure_bootstrap(self) -> dict[str, Any]:
        system_configuration_repository.ensure_schema()
        existing = system_configuration_repository.get_configuration()
        if existing:
            return {
                "configuration": self.normalize_payload(existing.get("payload_json")),
                "updated_at": existing.get("updated_at"),
                "created_at": existing.get("created_at"),
            }
        created = system_configuration_repository.upsert_configuration(payload_json=self._default_payload())
        return {
            "configuration": self.normalize_payload(created.get("payload_json")),
            "updated_at": created.get("updated_at"),
            "created_at": created.get("created_at"),
        }

    def get_configuration_payload(self) -> dict[str, Any]:
        current = self.ensure_bootstrap()
        return {
            "configuration": current["configuration"],
            "available_provider_ids": [
                str(item.get("provider_id") or "")
                for item in current["configuration"]["providers"]["provider_configs"]
                if str(item.get("provider_id") or "")
            ],
            "updated_at": current.get("updated_at"),
            "created_at": current.get("created_at"),
        }

    def get_generation_defaults(self) -> dict[str, Any]:
        payload = self.get_configuration_payload()["configuration"]
        return self._normalize_generation_defaults(payload.get("generation_defaults"))

    def update_configuration(self, *, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = self.normalize_payload(payload)
        updated = system_configuration_repository.upsert_configuration(payload_json=normalized)
        return {
            "configuration": self.normalize_payload(updated.get("payload_json")),
            "available_provider_ids": [
                str(item.get("provider_id") or "")
                for item in normalized["providers"]["provider_configs"]
                if str(item.get("provider_id") or "")
            ],
            "updated_at": updated.get("updated_at"),
            "created_at": updated.get("created_at"),
        }

    def refresh_provider_catalogs(self, *, provider_ids: list[str] | None = None) -> dict[str, Any]:
        current = self.get_configuration_payload()["configuration"]
        target_ids = {
            str(item or "").strip().lower()
            for item in (provider_ids or [])
            if str(item or "").strip()
        }
        provider_configs: list[dict[str, Any]] = []
        sync_results: list[dict[str, Any]] = []
        for provider in current["providers"]["provider_configs"]:
            provider_id = str(provider.get("provider_id") or "").strip().lower()
            updated_provider = dict(provider)
            if not target_ids or provider_id in target_ids:
                sync_result = sync_provider_catalog(provider_id, provider)
                updated_provider.update(
                    {
                        "available_models": sync_result.chat_models,
                        "model_catalog": sync_result.model_catalog,
                        "default_chat_model": sync_result.default_chat_model or updated_provider.get("default_chat_model", ""),
                        "default_small_model": sync_result.default_small_model or updated_provider.get("default_small_model", ""),
                        "default_tts_model": sync_result.default_tts_model or updated_provider.get("default_tts_model", ""),
                        "pricing": sync_result.pricing_summary,
                        "catalog_source": sync_result.catalog_source,
                        "catalog_synced_at": sync_result.catalog_synced_at,
                        "catalog_error": sync_result.catalog_error,
                    }
                )
                sync_results.append(
                    {
                        "provider_id": provider_id,
                        "catalog_source": sync_result.catalog_source,
                        "catalog_synced_at": sync_result.catalog_synced_at,
                        "catalog_error": sync_result.catalog_error,
                        "model_count": len(sync_result.model_catalog),
                    }
                )
            provider_configs.append(updated_provider)

        payload = {
            **current,
            "providers": {
                **current["providers"],
                "provider_configs": provider_configs,
            },
        }
        updated = self.update_configuration(payload=payload)
        updated["sync_results"] = sync_results
        return updated

    def list_available_chat_models(self) -> list[str]:
        payload = self.get_configuration_payload()["configuration"]
        out: list[str] = []
        for provider in payload["providers"]["provider_configs"]:
            if not bool(provider.get("enabled")):
                continue
            model_catalog = provider.get("model_catalog") if isinstance(provider.get("model_catalog"), list) else []
            if model_catalog:
                for item in model_catalog:
                    if str(item.get("modality") or "").strip().lower() != "chat":
                        continue
                    clean = str(item.get("model_id") or "").strip()
                    if clean and clean not in out:
                        out.append(clean)
                continue
            for model in provider.get("available_models") or []:
                clean = str(model or "").strip()
                if clean and clean not in out:
                    out.append(clean)
        if not out:
            out.extend(self._default_provider_configs()[0]["available_models"])
        return out

    def list_available_chat_model_catalog(self) -> list[dict[str, Any]]:
        payload = self.get_configuration_payload()["configuration"]
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for provider in payload["providers"]["provider_configs"]:
            if not bool(provider.get("enabled")):
                continue
            for item in provider.get("model_catalog") or []:
                if not isinstance(item, dict):
                    continue
                if str(item.get("modality") or "").strip().lower() != "chat":
                    continue
                model_id = str(item.get("model_id") or "").strip()
                if not model_id or model_id in seen:
                    continue
                seen.add(model_id)
                out.append(
                    {
                        **item,
                        "provider_id": str(provider.get("provider_id") or "").strip(),
                        "provider_label": str(provider.get("label") or provider.get("provider_id") or "").strip(),
                    }
                )
        if out:
            return out
        return [
            {
                **item,
                "provider_id": "openai",
                "provider_label": "OpenAI",
            }
            for item in self._default_model_catalog()["openai"]
            if item.get("modality") == "chat"
        ]

    def get_default_chat_model(self) -> str:
        payload = self.get_configuration_payload()["configuration"]
        default_provider = str(payload["providers"].get("default_chat_provider") or "").strip().lower()
        for provider in payload["providers"]["provider_configs"]:
            if str(provider.get("provider_id") or "").strip().lower() == default_provider:
                default_model = str(provider.get("default_chat_model") or "").strip()
                if default_model:
                    return default_model
        for provider in payload["providers"]["provider_configs"]:
            default_model = str(provider.get("default_chat_model") or "").strip()
            if bool(provider.get("enabled")) and default_model:
                return default_model
        return settings.openai_final_response_model

    def get_default_chat_provider(self) -> str:
        payload = self.get_configuration_payload()["configuration"]
        default_provider = str(payload["providers"].get("default_chat_provider") or "").strip().lower()
        if default_provider:
            return default_provider
        for provider in payload["providers"]["provider_configs"]:
            if bool(provider.get("enabled")) and str(provider.get("default_chat_model") or "").strip():
                return str(provider.get("provider_id") or "").strip().lower()
        return "openai"

    def get_default_tts_provider(self) -> str:
        payload = self.get_configuration_payload()["configuration"]
        default_provider = str(payload["providers"].get("default_tts_provider") or "").strip().lower()
        if default_provider:
            return default_provider
        for provider in payload["providers"]["provider_configs"]:
            if bool(provider.get("enabled")) and str(provider.get("default_tts_model") or "").strip():
                return str(provider.get("provider_id") or "").strip().lower()
        return "mistral"

    def get_default_tts_model(self) -> str:
        payload = self.get_configuration_payload()["configuration"]
        default_provider = self.get_default_tts_provider()
        for provider in payload["providers"]["provider_configs"]:
            if str(provider.get("provider_id") or "").strip().lower() == default_provider:
                default_model = str(provider.get("default_tts_model") or "").strip()
                if default_model:
                    return default_model
        for provider in payload["providers"]["provider_configs"]:
            default_model = str(provider.get("default_tts_model") or "").strip()
            if bool(provider.get("enabled")) and default_model:
                return default_model
        return settings.mistral_tts_model

    def get_default_chat_model_catalog_entry(self) -> dict[str, Any] | None:
        payload = self.get_configuration_payload()["configuration"]
        return self._find_model_catalog_entry(
            payload=payload,
            provider_id=self.get_default_chat_provider(),
            model_id=self.get_default_chat_model(),
            modality="chat",
        )

    def get_default_tts_model_catalog_entry(self) -> dict[str, Any] | None:
        payload = self.get_configuration_payload()["configuration"]
        return self._find_model_catalog_entry(
            payload=payload,
            provider_id=self.get_default_tts_provider(),
            model_id=self.get_default_tts_model(),
            modality="tts",
        )

    @staticmethod
    def _find_model_catalog_entry(
        *,
        payload: dict[str, Any],
        provider_id: str,
        model_id: str,
        modality: str,
    ) -> dict[str, Any] | None:
        for provider in payload["providers"]["provider_configs"]:
            if str(provider.get("provider_id") or "").strip().lower() != str(provider_id or "").strip().lower():
                continue
            for item in provider.get("model_catalog") or []:
                if not isinstance(item, dict):
                    continue
                if str(item.get("modality") or "").strip().lower() != str(modality or "").strip().lower():
                    continue
                if str(item.get("model_id") or "").strip() != str(model_id or "").strip():
                    continue
                return {
                    **item,
                    "provider_id": str(provider.get("provider_id") or "").strip(),
                    "provider_label": str(provider.get("label") or provider.get("provider_id") or "").strip(),
                }
        return None

    def build_runtime_safety_prompt_block(self) -> str:
        payload = self.get_configuration_payload()["configuration"]
        safety = payload.get("safety") if isinstance(payload.get("safety"), dict) else {}
        blocks = [
            str(safety.get("root_prompt") or "").strip(),
            str(safety.get("refusal_prompt") or "").strip(),
            str(safety.get("sensitive_topics_prompt") or "").strip(),
        ]
        return "\n\n".join(block for block in blocks if block).strip()


system_configuration_service = SystemConfigurationService()

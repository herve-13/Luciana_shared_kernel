from __future__ import annotations

from typing import Any

from backend_shared.system_config.service import system_configuration_service


class RuntimeInheritanceService:
    _TENANT_POLICY_KEY = "runtime_policy"
    _LEGACY_POLICY_KEYS = (
        "allowed_providers",
        "model_controls",
    )

    @staticmethod
    def _normalize_string_list(values: Any, *, lower: bool = False) -> list[str]:
        raw_items = values if isinstance(values, list) else []
        out: list[str] = []
        for raw in raw_items:
            item = str(raw or "").strip()
            if lower:
                item = item.lower()
            if item and item not in out:
                out.append(item)
        return out

    @classmethod
    def _normalize_model_controls(cls, value: Any) -> dict[str, bool]:
        controls = value if isinstance(value, dict) else {}
        defaults = {
            "fallback_allowed": False,
            "temperature_editable": False,
            "max_tokens_editable": False,
        }
        defaults.update({str(key): bool(raw) for key, raw in controls.items()})
        return defaults

    @classmethod
    def normalize_tenant_policy(cls, raw: Any) -> dict[str, Any]:
        payload = raw if isinstance(raw, dict) else {}
        return {
            "allowed_providers": cls._normalize_string_list(payload.get("allowed_providers"), lower=True),
            "allowed_chat_models": cls._normalize_string_list(payload.get("allowed_chat_models")),
            "default_chat_provider": str(payload.get("default_chat_provider") or "").strip().lower(),
            "default_chat_model": str(payload.get("default_chat_model") or "").strip(),
            "model_controls": cls._normalize_model_controls(payload.get("model_controls")),
        }

    def tenant_policy_from_meta(self, meta_json: dict[str, Any] | None) -> dict[str, Any]:
        meta = dict(meta_json or {}) if isinstance(meta_json, dict) else {}
        raw_policy = meta.get(self._TENANT_POLICY_KEY)
        if isinstance(raw_policy, dict):
            return {
                "policy_source": "runtime_policy",
                "runtime_policy": self.normalize_tenant_policy(raw_policy),
            }

        return {
            "policy_source": "system_defaults",
            "runtime_policy": self.normalize_tenant_policy({}),
        }

    def merge_tenant_policy_patch(
        self,
        *,
        current_policy: dict[str, Any],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        merged = self.normalize_tenant_policy(current_policy)
        payload = payload if isinstance(payload, dict) else {}

        runtime_policy_patch = payload.get("runtime_policy")
        if "runtime_policy" in payload:
            if isinstance(runtime_policy_patch, dict) and runtime_policy_patch:
                patch_payload = dict(runtime_policy_patch)
                if isinstance(patch_payload.get("model_controls"), dict):
                    patch_payload["model_controls"] = {
                        **dict(merged.get("model_controls") or {}),
                        **dict(patch_payload.get("model_controls") or {}),
                    }
                merged = self.normalize_tenant_policy({**merged, **patch_payload})
            else:
                merged = self.normalize_tenant_policy({})

        for source_key, target_key in (
            ("allowed_providers", "allowed_providers"),
            ("allowed_chat_models", "allowed_chat_models"),
            ("default_chat_provider", "default_chat_provider"),
            ("default_chat_model", "default_chat_model"),
        ):
            if source_key in payload:
                merged[target_key] = payload.get(source_key)

        if "model_controls" in payload:
            merged["model_controls"] = payload.get("model_controls")

        return self.normalize_tenant_policy(merged)

    def apply_tenant_policy_to_meta(
        self,
        *,
        current_meta_json: dict[str, Any] | None,
        runtime_policy: dict[str, Any],
    ) -> dict[str, Any]:
        next_meta = dict(current_meta_json or {}) if isinstance(current_meta_json, dict) else {}
        for key in self._LEGACY_POLICY_KEYS:
            next_meta.pop(key, None)
        next_meta[self._TENANT_POLICY_KEY] = self.normalize_tenant_policy(runtime_policy)
        return next_meta

    @staticmethod
    def _provider_chat_catalog(provider: dict[str, Any]) -> list[dict[str, Any]]:
        provider_id = str(provider.get("provider_id") or "").strip().lower()
        provider_label = str(provider.get("label") or provider_id or "").strip()
        catalog = provider.get("model_catalog") if isinstance(provider.get("model_catalog"), list) else []
        out: list[dict[str, Any]] = []
        seen_model_ids: set[str] = set()

        for item in catalog:
            if not isinstance(item, dict):
                continue
            if str(item.get("modality") or "").strip().lower() != "chat":
                continue
            model_id = str(item.get("model_id") or "").strip()
            if not model_id or model_id in seen_model_ids:
                continue
            seen_model_ids.add(model_id)
            out.append(
                {
                    **item,
                    "provider_id": provider_id,
                    "provider_label": provider_label,
                }
            )

        if out:
            return out

        for raw_model in provider.get("available_models") or []:
            model_id = str(raw_model or "").strip()
            if not model_id or model_id in seen_model_ids:
                continue
            seen_model_ids.add(model_id)
            out.append(
                {
                    "model_id": model_id,
                    "label": model_id,
                    "modality": "chat",
                    "input_usd_per_1m_tokens": None,
                    "output_usd_per_1m_tokens": None,
                    "tts_usd_per_1k_chars": None,
                    "notes": "",
                    "provider_id": provider_id,
                    "provider_label": provider_label,
                }
            )
        return out

    def resolve_tenant_runtime(self, *, meta_json: dict[str, Any] | None) -> dict[str, Any]:
        policy_state = self.tenant_policy_from_meta(meta_json)
        runtime_policy = policy_state["runtime_policy"]
        configuration = system_configuration_service.get_configuration_payload()["configuration"]
        providers = configuration["providers"]["provider_configs"]
        enabled_providers = [
            dict(provider)
            for provider in providers
            if bool(provider.get("enabled")) and str(provider.get("provider_id") or "").strip()
        ]
        enabled_provider_ids = [
            str(provider.get("provider_id") or "").strip().lower()
            for provider in enabled_providers
        ]

        requested_provider_ids = [
            provider_id
            for provider_id in runtime_policy["allowed_providers"]
            if provider_id in enabled_provider_ids
        ]
        active_provider_ids = requested_provider_ids or enabled_provider_ids
        active_providers = [
            provider
            for provider in enabled_providers
            if str(provider.get("provider_id") or "").strip().lower() in active_provider_ids
        ]

        unfiltered_catalog: list[dict[str, Any]] = []
        for provider in active_providers:
            unfiltered_catalog.extend(self._provider_chat_catalog(provider))

        requested_model_ids = set(runtime_policy["allowed_chat_models"])
        filtered_catalog = [
            item for item in unfiltered_catalog if str(item.get("model_id") or "").strip() in requested_model_ids
        ]
        active_catalog = filtered_catalog or unfiltered_catalog

        available_provider_ids = []
        for item in active_catalog:
            provider_id = str(item.get("provider_id") or "").strip().lower()
            if provider_id and provider_id not in available_provider_ids:
                available_provider_ids.append(provider_id)
        if not available_provider_ids:
            available_provider_ids = list(active_provider_ids)

        catalog_by_provider: dict[str, list[dict[str, Any]]] = {}
        catalog_by_model: dict[str, dict[str, Any]] = {}
        for item in active_catalog:
            provider_id = str(item.get("provider_id") or "").strip().lower()
            model_id = str(item.get("model_id") or "").strip()
            if not provider_id or not model_id:
                continue
            catalog_by_provider.setdefault(provider_id, []).append(item)
            catalog_by_model.setdefault(model_id, item)

        system_default_provider = system_configuration_service.get_default_chat_provider()
        system_default_model = system_configuration_service.get_default_chat_model()
        preferred_provider = str(runtime_policy.get("default_chat_provider") or "").strip().lower()
        if preferred_provider not in available_provider_ids:
            preferred_provider = (
                system_default_provider
                if system_default_provider in available_provider_ids
                else (available_provider_ids[0] if available_provider_ids else system_default_provider)
            )

        selected_entry = None
        requested_default_model = str(runtime_policy.get("default_chat_model") or "").strip()
        if requested_default_model:
            selected_entry = catalog_by_model.get(requested_default_model)

        if selected_entry is None:
            provider_entries = catalog_by_provider.get(preferred_provider, [])
            if system_default_model and provider_entries:
                for item in provider_entries:
                    if str(item.get("model_id") or "").strip() == system_default_model:
                        selected_entry = item
                        break
            if selected_entry is None and provider_entries:
                selected_entry = provider_entries[0]

        if selected_entry is None and system_default_model:
            selected_entry = catalog_by_model.get(system_default_model)
        if selected_entry is None and active_catalog:
            selected_entry = active_catalog[0]

        effective_chat_provider = str(
            (selected_entry or {}).get("provider_id") or preferred_provider or system_default_provider
        ).strip().lower()
        effective_chat_model = str(
            (selected_entry or {}).get("model_id") or system_default_model
        ).strip()

        available_models = []
        for item in active_catalog:
            model_id = str(item.get("model_id") or "").strip()
            if model_id and model_id not in available_models:
                available_models.append(model_id)

        return {
            "policy_source": policy_state["policy_source"],
            "runtime_policy": runtime_policy,
            "model_controls": dict(runtime_policy["model_controls"]),
            "available_provider_ids": available_provider_ids,
            "available_models": available_models,
            "available_model_catalog": active_catalog,
            "effective_runtime": {
                "chat_provider": effective_chat_provider,
                "chat_model": effective_chat_model,
                "tts_provider": system_configuration_service.get_default_tts_provider(),
                "tts_model": system_configuration_service.get_default_tts_model(),
            },
            "inherited_safety": {
                "source": "system",
                "tenant_override_allowed": False,
                "assistant_override_allowed": False,
            },
        }


runtime_inheritance_service = RuntimeInheritanceService()

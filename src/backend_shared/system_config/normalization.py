from __future__ import annotations

from typing import Any

from backend_shared.system_config.defaults import build_default_generation_defaults, build_default_provider_configs


def normalize_pricing(value: Any) -> dict[str, float]:
    pricing = value if isinstance(value, dict) else {}
    out: dict[str, float] = {}
    for key in ("input_usd_per_1m_tokens", "output_usd_per_1m_tokens", "tts_usd_per_1k_chars"):
        raw = pricing.get(key)
        try:
            number = max(0.0, float(raw)) if raw not in (None, "") else 0.0
        except Exception:
            number = 0.0
        out[key] = round(number, 6)
    return out


def normalize_generation_defaults(value: Any) -> dict[str, Any]:
    payload = value if isinstance(value, dict) else {}
    defaults = build_default_generation_defaults()
    try:
        verbosity_target_words = int(payload.get("verbosity_target_words"))
    except Exception:
        verbosity_target_words = int(defaults["verbosity_target_words"])
    verbosity_target_words = max(20, verbosity_target_words)

    raw_model_params = payload.get("model_params") if isinstance(payload.get("model_params"), dict) else {}
    normalized_model_params = dict(defaults["model_params"])

    for key in ("temperature", "top_p"):
        raw = raw_model_params.get(key)
        if raw in (None, ""):
            continue
        try:
            normalized_model_params[key] = round(max(0.0, float(raw)), 6)
        except Exception:
            continue

    raw_max_tokens = raw_model_params.get("max_tokens")
    try:
        max_tokens = int(raw_max_tokens) if raw_max_tokens not in (None, "") else int(normalized_model_params["max_tokens"])
    except Exception:
        max_tokens = int(normalized_model_params["max_tokens"])
    max_tokens = max(32, max_tokens)
    normalized_model_params["max_tokens"] = max_tokens
    normalized_model_params["num_predict"] = max_tokens

    return {
        "verbosity_target_words": verbosity_target_words,
        "model_params": normalized_model_params,
    }


def normalize_models(values: Any) -> list[str]:
    raw_items = values if isinstance(values, list) else []
    out: list[str] = []
    for raw in raw_items:
        item = str(raw or "").strip()
        if item and item not in out:
            out.append(item)
    return out


def normalize_model_catalog(values: Any) -> list[dict[str, Any]]:
    raw_items = values if isinstance(values, list) else []
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for raw in raw_items:
        item = raw if isinstance(raw, dict) else {}
        model_id = str(item.get("model_id") or "").strip()
        modality = str(item.get("modality") or "chat").strip().lower() or "chat"
        if not model_id or (model_id, modality) in seen:
            continue
        seen.add((model_id, modality))

        def _read_number(key: str) -> float | None:
            value = item.get(key)
            if value in (None, ""):
                return None
            try:
                return round(max(0.0, float(value)), 6)
            except Exception:
                return None

        out.append(
            {
                "model_id": model_id,
                "label": str(item.get("label") or model_id).strip() or model_id,
                "modality": modality,
                "input_usd_per_1m_tokens": _read_number("input_usd_per_1m_tokens"),
                "output_usd_per_1m_tokens": _read_number("output_usd_per_1m_tokens"),
                "tts_usd_per_1k_chars": _read_number("tts_usd_per_1k_chars"),
                "notes": str(item.get("notes") or "").strip(),
            }
        )
    return out


def summarize_from_catalog(
    *,
    default_chat_model: str,
    default_tts_model: str,
    model_catalog: list[dict[str, Any]],
) -> dict[str, float]:
    pricing = {
        "input_usd_per_1m_tokens": 0.0,
        "output_usd_per_1m_tokens": 0.0,
        "tts_usd_per_1k_chars": 0.0,
    }
    by_id = {str(item.get("model_id") or ""): item for item in model_catalog}
    chat_entry = by_id.get(default_chat_model)
    if isinstance(chat_entry, dict):
        pricing["input_usd_per_1m_tokens"] = float(chat_entry.get("input_usd_per_1m_tokens") or 0.0)
        pricing["output_usd_per_1m_tokens"] = float(chat_entry.get("output_usd_per_1m_tokens") or 0.0)
    tts_entry = by_id.get(default_tts_model)
    if isinstance(tts_entry, dict):
        pricing["tts_usd_per_1k_chars"] = float(tts_entry.get("tts_usd_per_1k_chars") or 0.0)
    return pricing


def normalize_provider_config(value: Any) -> dict[str, Any] | None:
    payload = value if isinstance(value, dict) else {}
    provider_id = str(payload.get("provider_id") or "").strip().lower()
    if not provider_id:
        return None
    model_catalog = normalize_model_catalog(payload.get("model_catalog"))
    available_models = normalize_models(payload.get("available_models"))
    if not available_models and model_catalog:
        available_models = [
            str(item.get("model_id") or "")
            for item in model_catalog
            if str(item.get("modality") or "").strip().lower() == "chat"
        ]
    default_chat_model = str(payload.get("default_chat_model") or "").strip()
    default_tts_model = str(payload.get("default_tts_model") or "").strip()
    normalized_pricing = normalize_pricing(payload.get("pricing"))
    if model_catalog:
        normalized_pricing = summarize_from_catalog(
            default_chat_model=default_chat_model,
            default_tts_model=default_tts_model,
            model_catalog=model_catalog,
        )
    return {
        "provider_id": provider_id,
        "label": str(payload.get("label") or provider_id.title()).strip() or provider_id.title(),
        "enabled": bool(payload.get("enabled", True)),
        "api_base_url": str(payload.get("api_base_url") or "").strip(),
        "default_chat_model": default_chat_model,
        "default_small_model": str(payload.get("default_small_model") or "").strip(),
        "default_tts_model": default_tts_model,
        "available_models": available_models,
        "model_catalog": model_catalog,
        "catalog_source": str(payload.get("catalog_source") or "").strip(),
        "catalog_synced_at": str(payload.get("catalog_synced_at") or "").strip() or None,
        "catalog_error": str(payload.get("catalog_error") or "").strip(),
        "pricing": normalized_pricing,
        "notes": str(payload.get("notes") or "").strip(),
    }


def normalize_system_configuration_payload(raw: Any) -> dict[str, Any]:
    payload = raw if isinstance(raw, dict) else {}
    safety = payload.get("safety") if isinstance(payload.get("safety"), dict) else {}
    providers = payload.get("providers") if isinstance(payload.get("providers"), dict) else {}
    normalized_provider_configs: list[dict[str, Any]] = []
    seen_provider_ids: set[str] = set()
    for item in providers.get("provider_configs") if isinstance(providers.get("provider_configs"), list) else []:
        normalized = normalize_provider_config(item)
        if not normalized:
            continue
        provider_id = str(normalized.get("provider_id") or "")
        if provider_id in seen_provider_ids:
            continue
        seen_provider_ids.add(provider_id)
        normalized_provider_configs.append(normalized)

    if not normalized_provider_configs:
        normalized_provider_configs = build_default_provider_configs()

    return {
        "generation_defaults": normalize_generation_defaults(payload.get("generation_defaults")),
        "safety": {
            "root_prompt": str(safety.get("root_prompt") or "").strip(),
            "refusal_prompt": str(safety.get("refusal_prompt") or "").strip(),
            "sensitive_topics_prompt": str(safety.get("sensitive_topics_prompt") or "").strip(),
        },
        "providers": {
            "default_chat_provider": str(providers.get("default_chat_provider") or "openai").strip().lower() or "openai",
            "default_tts_provider": str(providers.get("default_tts_provider") or "mistral").strip().lower() or "mistral",
            "provider_configs": normalized_provider_configs,
        },
    }

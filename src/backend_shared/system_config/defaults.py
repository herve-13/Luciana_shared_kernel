from __future__ import annotations

from typing import Any

from backend_shared.core.config import settings


def build_default_generation_defaults() -> dict[str, Any]:
    max_tokens = 320
    return {
        "verbosity_target_words": 60,
        "model_params": {
            "temperature": 0.7,
            "top_p": 0.9,
            "max_tokens": max_tokens,
            "num_predict": max_tokens,
        },
    }


def build_default_model_catalog() -> dict[str, list[dict[str, Any]]]:
    return {
        "openai": [
            {
                "model_id": "gpt-5-nano",
                "label": "gpt-5-nano",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.05,
                "output_usd_per_1m_tokens": 0.4,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "gpt-5-mini",
                "label": "gpt-5-mini",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.25,
                "output_usd_per_1m_tokens": 2.0,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "gpt-4.1-mini",
                "label": "gpt-4.1-mini",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.4,
                "output_usd_per_1m_tokens": 1.6,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "gpt-4.1",
                "label": "gpt-4.1",
                "modality": "chat",
                "input_usd_per_1m_tokens": 2.0,
                "output_usd_per_1m_tokens": 8.0,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "gpt-4o-mini",
                "label": "gpt-4o-mini",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.15,
                "output_usd_per_1m_tokens": 0.6,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
        ],
        "mistral": [
            {
                "model_id": "mistral-small-latest",
                "label": "mistral-small-latest",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.15,
                "output_usd_per_1m_tokens": 0.6,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "mistral-medium-latest",
                "label": "mistral-medium-latest",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.4,
                "output_usd_per_1m_tokens": 2.0,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "mistral-large-latest",
                "label": "mistral-large-latest",
                "modality": "chat",
                "input_usd_per_1m_tokens": 0.5,
                "output_usd_per_1m_tokens": 1.5,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": settings.mistral_tts_model,
                "label": settings.mistral_tts_model,
                "modality": "tts",
                "input_usd_per_1m_tokens": None,
                "output_usd_per_1m_tokens": None,
                "tts_usd_per_1k_chars": 0.016,
                "notes": "",
            },
        ],
        "anthropic": [
            {
                "model_id": "claude-opus-4-6",
                "label": "claude-opus-4-6",
                "modality": "chat",
                "input_usd_per_1m_tokens": 5.0,
                "output_usd_per_1m_tokens": 25.0,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "claude-sonnet-4-6",
                "label": "claude-sonnet-4-6",
                "modality": "chat",
                "input_usd_per_1m_tokens": 3.0,
                "output_usd_per_1m_tokens": 15.0,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
            {
                "model_id": "claude-haiku-4-5",
                "label": "claude-haiku-4-5",
                "modality": "chat",
                "input_usd_per_1m_tokens": 1.0,
                "output_usd_per_1m_tokens": 5.0,
                "tts_usd_per_1k_chars": None,
                "notes": "",
            },
        ],
    }


def build_default_provider_configs() -> list[dict[str, Any]]:
    default_catalog = build_default_model_catalog()
    return [
        {
            "provider_id": "openai",
            "label": "OpenAI",
            "enabled": True,
            "api_base_url": "https://api.openai.com/v1",
            "default_chat_model": settings.openai_final_response_model,
            "default_small_model": settings.openai_query_prep_model,
            "default_tts_model": "",
            "available_models": [item["model_id"] for item in default_catalog["openai"] if item["modality"] == "chat"],
            "model_catalog": default_catalog["openai"],
            "catalog_source": "defaults",
            "catalog_synced_at": None,
            "catalog_error": "",
            "pricing": {
                "input_usd_per_1m_tokens": 0.15,
                "output_usd_per_1m_tokens": 0.6,
                "tts_usd_per_1k_chars": 0.0,
            },
            "notes": "",
        },
        {
            "provider_id": "mistral",
            "label": "Mistral",
            "enabled": True,
            "api_base_url": "https://api.mistral.ai/v1",
            "default_chat_model": "mistral-small-latest",
            "default_small_model": "mistral-small-latest",
            "default_tts_model": settings.mistral_tts_model,
            "available_models": [item["model_id"] for item in default_catalog["mistral"] if item["modality"] == "chat"],
            "model_catalog": default_catalog["mistral"],
            "catalog_source": "defaults",
            "catalog_synced_at": None,
            "catalog_error": "",
            "pricing": {
                "input_usd_per_1m_tokens": 0.15,
                "output_usd_per_1m_tokens": 0.6,
                "tts_usd_per_1k_chars": 0.016,
            },
            "notes": "",
        },
        {
            "provider_id": "anthropic",
            "label": "Anthropic",
            "enabled": False,
            "api_base_url": "https://api.anthropic.com",
            "default_chat_model": "claude-sonnet-4-6",
            "default_small_model": "claude-haiku-4-5",
            "default_tts_model": "",
            "available_models": [item["model_id"] for item in default_catalog["anthropic"] if item["modality"] == "chat"],
            "model_catalog": default_catalog["anthropic"],
            "catalog_source": "defaults",
            "catalog_synced_at": None,
            "catalog_error": "",
            "pricing": {
                "input_usd_per_1m_tokens": 3.0,
                "output_usd_per_1m_tokens": 15.0,
                "tts_usd_per_1k_chars": 0.0,
            },
            "notes": "",
        },
    ]


def build_default_system_configuration_payload() -> dict[str, Any]:
    return {
        "generation_defaults": build_default_generation_defaults(),
        "safety": {
            "root_prompt": (
                "Tu appliques toujours les garde-fous plateforme. "
                "Tu refuses les demandes illegales, abusives, manipulatoires ou non conformes."
            ),
            "refusal_prompt": (
                "En cas de refus, reste breve, calme, polie et propose une alternative acceptable."
            ),
            "sensitive_topics_prompt": (
                "N'encourage jamais les sujets interdits par la plateforme "
                "(mineurs, coercition, auto-mutilation, fraude, violence explicite, medical, legal, financier)."
            ),
        },
        "providers": {
            "default_chat_provider": "openai",
            "default_tts_provider": "mistral",
            "provider_configs": build_default_provider_configs(),
        },
    }

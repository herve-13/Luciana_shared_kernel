from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx

from backend_shared.core.config import settings

_USER_AGENT = "ChatFriendsPlatformSystemConfig/1.0 (+https://127.0.0.1)"
_REQUEST_TIMEOUT = 30


@dataclass(slots=True)
class ProviderCatalogSyncResult:
    provider_id: str
    model_catalog: list[dict[str, Any]]
    chat_models: list[str]
    default_chat_model: str
    default_small_model: str
    default_tts_model: str
    pricing_summary: dict[str, float]
    catalog_source: str
    catalog_synced_at: str
    catalog_error: str


def sync_provider_catalog(provider_id: str, existing: dict[str, Any]) -> ProviderCatalogSyncResult:
    provider_key = str(provider_id or "").strip().lower()
    if provider_key == "openai":
        return _sync_openai_catalog(existing)
    if provider_key == "anthropic":
        return _sync_anthropic_catalog(existing)
    if provider_key == "mistral":
        return _sync_mistral_catalog(existing)
    raise ValueError(f"unsupported_provider: {provider_key}")


def _sync_openai_catalog(existing: dict[str, Any]) -> ProviderCatalogSyncResult:
    pricing_map = _fetch_openai_pricing_map()
    api_models, api_error = _fetch_openai_model_ids()
    doc_model_ids = list(pricing_map.keys())
    chat_model_ids = _merge_model_ids(api_models or [], doc_model_ids)
    catalog: list[dict[str, Any]] = []
    for model_id in chat_model_ids:
        if not _is_openai_chat_model(model_id):
            continue
        pricing = pricing_map.get(model_id) or {}
        catalog.append(
            _build_catalog_entry(
                model_id=model_id,
                label=model_id,
                modality="chat",
                input_price=pricing.get("input_usd_per_1m_tokens"),
                output_price=pricing.get("output_usd_per_1m_tokens"),
                tts_price=None,
                notes="",
            )
        )
    catalog = _dedupe_catalog(catalog)
    defaults = _resolve_defaults(
        existing=existing,
        catalog=catalog,
        small_matchers=("nano", "mini"),
        tts_matchers=("tts",),
    )
    return ProviderCatalogSyncResult(
        provider_id="openai",
        model_catalog=catalog,
        chat_models=[item["model_id"] for item in catalog if item.get("modality") == "chat"],
        default_chat_model=defaults["default_chat_model"],
        default_small_model=defaults["default_small_model"],
        default_tts_model=defaults["default_tts_model"],
        pricing_summary=_build_pricing_summary(defaults, catalog),
        catalog_source="api+official_docs" if api_models else "official_docs",
        catalog_synced_at=_utc_now_iso(),
        catalog_error=api_error,
    )


def _sync_anthropic_catalog(existing: dict[str, Any]) -> ProviderCatalogSyncResult:
    pricing_map = _fetch_anthropic_pricing_map()
    api_models, api_error = _fetch_anthropic_model_ids()
    doc_model_ids = list(pricing_map.keys())
    chat_model_ids = _merge_model_ids(api_models or [], doc_model_ids)
    catalog: list[dict[str, Any]] = []
    for model_id in chat_model_ids:
        if not model_id.startswith("claude-"):
            continue
        pricing = _lookup_anthropic_pricing(pricing_map, model_id)
        catalog.append(
            _build_catalog_entry(
                model_id=model_id,
                label=model_id,
                modality="chat",
                input_price=pricing.get("input_usd_per_1m_tokens"),
                output_price=pricing.get("output_usd_per_1m_tokens"),
                tts_price=None,
                notes="",
            )
        )
    catalog = _dedupe_catalog(catalog)
    defaults = _resolve_defaults(
        existing=existing,
        catalog=catalog,
        small_matchers=("haiku",),
        tts_matchers=("tts",),
    )
    return ProviderCatalogSyncResult(
        provider_id="anthropic",
        model_catalog=catalog,
        chat_models=[item["model_id"] for item in catalog if item.get("modality") == "chat"],
        default_chat_model=defaults["default_chat_model"],
        default_small_model=defaults["default_small_model"],
        default_tts_model=defaults["default_tts_model"],
        pricing_summary=_build_pricing_summary(defaults, catalog),
        catalog_source="api+official_docs" if api_models else "official_docs",
        catalog_synced_at=_utc_now_iso(),
        catalog_error=api_error,
    )


def _sync_mistral_catalog(existing: dict[str, Any]) -> ProviderCatalogSyncResult:
    pricing_catalog = _fetch_mistral_pricing_catalog()
    api_models, api_error = _fetch_mistral_models()
    api_chat_models = [item for item in api_models if item.get("completion_chat")]
    seen_ids: set[str] = set()
    catalog: list[dict[str, Any]] = []

    for item in api_chat_models:
        model_id = str(item.get("id") or "").strip()
        if not model_id or model_id in seen_ids or not _is_mistral_chat_model(model_id):
            continue
        seen_ids.add(model_id)
        pricing = pricing_catalog.get(model_id) or {}
        catalog.append(
            _build_catalog_entry(
                model_id=model_id,
                label=model_id,
                modality="chat",
                input_price=pricing.get("input_usd_per_1m_tokens"),
                output_price=pricing.get("output_usd_per_1m_tokens"),
                tts_price=None,
                notes="",
            )
        )

    for model_id, pricing in pricing_catalog.items():
        clean_id = str(model_id or "").strip()
        if not clean_id or clean_id in seen_ids:
            continue
        modality = "tts" if pricing.get("tts_usd_per_1k_chars") else ("chat" if pricing.get("input_usd_per_1m_tokens") is not None else "other")
        if modality == "chat" and not _is_mistral_chat_model(clean_id):
            continue
        if modality not in {"chat", "tts"}:
            continue
        seen_ids.add(clean_id)
        catalog.append(
            _build_catalog_entry(
                model_id=clean_id,
                label=clean_id,
                modality=modality,
                input_price=pricing.get("input_usd_per_1m_tokens"),
                output_price=pricing.get("output_usd_per_1m_tokens"),
                tts_price=pricing.get("tts_usd_per_1k_chars"),
                notes="",
            )
        )

    catalog = _dedupe_catalog(catalog)
    defaults = _resolve_defaults(
        existing=existing,
        catalog=catalog,
        small_matchers=("small", "mini"),
        tts_matchers=("tts", "voxtral"),
    )
    return ProviderCatalogSyncResult(
        provider_id="mistral",
        model_catalog=catalog,
        chat_models=[item["model_id"] for item in catalog if item.get("modality") == "chat"],
        default_chat_model=defaults["default_chat_model"],
        default_small_model=defaults["default_small_model"],
        default_tts_model=defaults["default_tts_model"],
        pricing_summary=_build_pricing_summary(defaults, catalog),
        catalog_source="api+official_docs" if api_chat_models else "official_docs",
        catalog_synced_at=_utc_now_iso(),
        catalog_error=api_error,
    )


def _build_catalog_entry(
    *,
    model_id: str,
    label: str,
    modality: str,
    input_price: float | None,
    output_price: float | None,
    tts_price: float | None,
    notes: str,
) -> dict[str, Any]:
    return {
        "model_id": str(model_id or "").strip(),
        "label": str(label or model_id or "").strip() or str(model_id or "").strip(),
        "modality": str(modality or "chat").strip().lower() or "chat",
        "input_usd_per_1m_tokens": _clean_optional_float(input_price),
        "output_usd_per_1m_tokens": _clean_optional_float(output_price),
        "tts_usd_per_1k_chars": _clean_optional_float(tts_price),
        "notes": str(notes or "").strip(),
    }


def _fetch_json(url: str, *, headers: dict[str, str] | None = None) -> Any:
    with httpx.Client(timeout=_REQUEST_TIMEOUT, follow_redirects=True) as client:
        response = client.get(
            url,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "application/json",
                **(headers or {}),
            },
        )
        response.raise_for_status()
        return response.json()


def _fetch_text(url: str) -> str:
    with httpx.Client(timeout=_REQUEST_TIMEOUT, follow_redirects=True) as client:
        response = client.get(
            url,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
            },
        )
        response.raise_for_status()
        return response.text


def _fetch_openai_model_ids() -> tuple[list[str], str]:
    api_key = str(settings.openai_api_key or "").strip()
    if not api_key:
        return [], "OPENAI_API_KEY manquante"
    try:
        payload = _fetch_json(
            "https://api.openai.com/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
        )
        rows = payload.get("data") if isinstance(payload, dict) else []
        model_ids = [str(item.get("id") or "").strip() for item in rows if isinstance(item, dict)]
        return [item for item in model_ids if item], ""
    except Exception as exc:
        return [], str(exc)


def _fetch_anthropic_model_ids() -> tuple[list[str], str]:
    api_key = str(getattr(settings, "anthropic_api_key", "") or "").strip()
    if not api_key:
        return [], "ANTHROPIC_API_KEY manquante"
    try:
        payload = _fetch_json(
            "https://api.anthropic.com/v1/models",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        rows = payload.get("data") if isinstance(payload, dict) else []
        model_ids = [str(item.get("id") or "").strip() for item in rows if isinstance(item, dict)]
        return [item for item in model_ids if item], ""
    except Exception as exc:
        return [], str(exc)


def _fetch_mistral_models() -> tuple[list[dict[str, Any]], str]:
    api_key = str(settings.mistral_api_key or "").strip()
    if not api_key:
        return [], "MISTRAL_API_KEY manquante"
    try:
        payload = _fetch_json(
            "https://api.mistral.ai/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
        )
        rows = payload if isinstance(payload, list) else []
        normalized: list[dict[str, Any]] = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            capabilities = item.get("capabilities") if isinstance(item.get("capabilities"), dict) else {}
            normalized.append(
                {
                    "id": str(item.get("id") or "").strip(),
                    "completion_chat": bool(capabilities.get("completion_chat")),
                }
            )
        return [item for item in normalized if item.get("id")], ""
    except Exception as exc:
        return [], str(exc)


def _fetch_openai_pricing_map() -> dict[str, dict[str, float]]:
    html_source = html.unescape(_fetch_text("https://developers.openai.com/api/docs/pricing"))
    rows = re.findall(
        r'\[1,\[\[0,"([^"]+)"\],\[0,([0-9.]+)\],\[0,([^\]]*?)\],\[0,([0-9.]+|null|""|"-")\]\]\]',
        html_source,
    )
    pricing_map: dict[str, dict[str, float]] = {}
    for raw_model, raw_input, _cached, raw_output in rows:
        model_id = _clean_openai_model_id(raw_model)
        if not model_id or not _is_openai_chat_model(model_id):
            continue
        if model_id in pricing_map:
            continue
        pricing_map[model_id] = {
            "input_usd_per_1m_tokens": _parse_float(raw_input) or 0.0,
            "output_usd_per_1m_tokens": _parse_float(raw_output) or 0.0,
        }
    return pricing_map


def _fetch_anthropic_pricing_map() -> dict[str, dict[str, float]]:
    html_source = _fetch_text("https://platform.claude.com/docs/en/about-claude/pricing")
    rows = re.findall(
        r'<tr[^>]*>\s*<td[^>]*>(Claude [^<]+)</td><td[^>]*>\$([0-9.]+) / MTok</td><td[^>]*>\$([0-9.]+) / MTok</td><td[^>]*>\$([0-9.]+) / MTok</td><td[^>]*>\$([0-9.]+) / MTok</td><td[^>]*>\$([0-9.]+) / MTok</td>',
        html_source,
    )
    pricing_map: dict[str, dict[str, float]] = {}
    for display_name, raw_input, _cache5, _cache60, _cache_read, raw_output in rows:
        model_id = _normalize_anthropic_display_name_to_model_id(display_name)
        if not model_id:
            continue
        pricing_map[model_id] = {
            "input_usd_per_1m_tokens": _parse_float(raw_input) or 0.0,
            "output_usd_per_1m_tokens": _parse_float(raw_output) or 0.0,
        }
    return pricing_map


def _fetch_mistral_pricing_catalog() -> dict[str, dict[str, float]]:
    html_source = _fetch_text("https://mistral.ai/pricing")
    matches = re.findall(
        r'\\"(?:api|api_endpoint)\\":\\"([^\\"]+)\\".*?\\"price\\":\[(.*?)\](?:(?:,\\"locale\\":\\"en\\")|(?:,\\"api_model_id\\":))',
        html_source,
    )
    catalog: dict[str, dict[str, float]] = {}
    for model_id, raw_block in matches:
        clean_id = str(model_id or "").strip()
        if not clean_id:
            continue
        block = str(raw_block or "")
        if clean_id not in catalog:
            catalog[clean_id] = {}
        for raw_value, raw_price in re.findall(r'\\"value\\":\\"([^\\"]+)\\",\\"price_dollar\\":\\"(.*?)\\"', block):
            label = _strip_htmlish(raw_value).lower()
            price = _extract_first_dollar_number(raw_price)
            if price is None:
                continue
            if "input" in label:
                catalog[clean_id]["input_usd_per_1m_tokens"] = price
            elif "output" in label:
                catalog[clean_id]["output_usd_per_1m_tokens"] = price
            elif "audio generation" in label:
                catalog[clean_id]["tts_usd_per_1k_chars"] = price
    return catalog


def _merge_model_ids(primary: list[str], secondary: list[str]) -> list[str]:
    out: list[str] = []
    for candidate in [*primary, *secondary]:
        clean = str(candidate or "").strip()
        if clean and clean not in out:
            out.append(clean)
    return out


def _resolve_defaults(
    *,
    existing: dict[str, Any],
    catalog: list[dict[str, Any]],
    small_matchers: tuple[str, ...],
    tts_matchers: tuple[str, ...],
) -> dict[str, str]:
    chat_models = [item["model_id"] for item in catalog if item.get("modality") == "chat"]
    tts_models = [item["model_id"] for item in catalog if item.get("modality") == "tts"]
    default_chat_model = _pick_existing_or_first(
        preferred=str(existing.get("default_chat_model") or "").strip(),
        choices=chat_models,
    )
    default_small_model = _pick_existing_or_first(
        preferred=str(existing.get("default_small_model") or "").strip(),
        choices=[item for item in chat_models if any(marker in item for marker in small_matchers)] or chat_models,
    )
    default_tts_model = _pick_existing_or_first(
        preferred=str(existing.get("default_tts_model") or "").strip(),
        choices=[item for item in tts_models if any(marker in item for marker in tts_matchers)] or tts_models,
    )
    return {
        "default_chat_model": default_chat_model,
        "default_small_model": default_small_model,
        "default_tts_model": default_tts_model,
    }


def _build_pricing_summary(defaults: dict[str, str], catalog: list[dict[str, Any]]) -> dict[str, float]:
    pricing = {
        "input_usd_per_1m_tokens": 0.0,
        "output_usd_per_1m_tokens": 0.0,
        "tts_usd_per_1k_chars": 0.0,
    }
    by_id = {str(item.get("model_id") or ""): item for item in catalog}
    chat_entry = by_id.get(defaults.get("default_chat_model") or "")
    if isinstance(chat_entry, dict):
        pricing["input_usd_per_1m_tokens"] = float(chat_entry.get("input_usd_per_1m_tokens") or 0.0)
        pricing["output_usd_per_1m_tokens"] = float(chat_entry.get("output_usd_per_1m_tokens") or 0.0)
    tts_entry = by_id.get(defaults.get("default_tts_model") or "")
    if isinstance(tts_entry, dict):
        pricing["tts_usd_per_1k_chars"] = float(tts_entry.get("tts_usd_per_1k_chars") or 0.0)
    return pricing


def _pick_existing_or_first(*, preferred: str, choices: list[str]) -> str:
    clean_choices = [str(item or "").strip() for item in choices if str(item or "").strip()]
    if preferred and preferred in clean_choices:
        return preferred
    return clean_choices[0] if clean_choices else ""


def _dedupe_catalog(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        model_id = str(item.get("model_id") or "").strip()
        modality = str(item.get("modality") or "").strip()
        key = (model_id, modality)
        if not model_id or key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _lookup_anthropic_pricing(
    pricing_map: dict[str, dict[str, float]],
    model_id: str,
) -> dict[str, float]:
    if model_id in pricing_map:
        return pricing_map[model_id]
    for alias, pricing in pricing_map.items():
        if model_id.startswith(alias):
            return pricing
    return {}


def _normalize_anthropic_display_name_to_model_id(value: str) -> str:
    name = str(value or "").strip().lower()
    if not name.startswith("claude "):
        return ""
    name = name.replace("claude ", "claude-", 1)
    name = name.replace(" ", "-").replace(".", "-")
    name = re.sub(r"-+", "-", name).strip("-")
    return name


def _clean_openai_model_id(value: str) -> str:
    model_id = str(value or "").strip()
    model_id = re.sub(r"\s*\(.*?\)\s*", "", model_id).strip()
    return model_id


def _is_openai_chat_model(model_id: str) -> bool:
    value = str(model_id or "").strip().lower()
    if not value:
        return False
    blocked = (
        "realtime",
        "transcribe",
        "tts",
        "image",
        "embedding",
        "moderation",
        "computer-use",
        "deep-research",
        "search-preview",
        "search-api",
        "codex",
        "whisper",
        "dall",
    )
    if any(token in value for token in blocked):
        return False
    if value.startswith("gpt-audio"):
        return False
    if any(token in value for token in ("preview", "turbo", "instruct", "davinci", "babbage", "gpt-3.5")):
        return False
    if re.search(r"\d{4}-\d{2}-\d{2}", value):
        return False
    if re.search(r"-20\d{2}", value):
        return False
    allowed_prefixes = ("gpt-5", "gpt-4.1", "gpt-4o", "chatgpt-4o", "o1", "o3", "o4")
    return value.startswith(allowed_prefixes)


def _is_mistral_chat_model(model_id: str) -> bool:
    value = str(model_id or "").strip().lower()
    if not value:
        return False
    if any(token in value for token in ("embed", "moderation", "ocr")):
        return False
    return True


def _extract_first_dollar_number(value: str) -> float | None:
    clean = _strip_htmlish(value)
    match = re.search(r"\$([0-9]+(?:\.[0-9]+)?)", clean)
    if not match:
        return None
    return _parse_float(match.group(1))


def _strip_htmlish(value: str) -> str:
    text = str(value or "")
    text = html.unescape(text)
    text = text.replace("\\u003c", "<").replace("\\u003e", ">").replace("\\/", "/")
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\\n", " ").replace('\\"', '"')
    return re.sub(r"\s+", " ", text).strip()


def _parse_float(value: Any) -> float | None:
    raw = str(value or "").strip().strip('"')
    if raw.lower() in {"", "null", "-", '""'}:
        return None
    try:
        return round(float(raw), 6)
    except Exception:
        return None


def _clean_optional_float(value: Any) -> float | None:
    parsed = _parse_float(value)
    if parsed is None:
        return None
    return max(0.0, parsed)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

from __future__ import annotations

from backend_shared.core.config import settings

SERVICE_TOKEN_HEADER = "x-backoffice-service-token"


def expected_runtime_service_token() -> str:
    return str(settings.backoffice_runtime_service_token or "").strip()


def verify_runtime_service_token(value: str | None) -> bool:
    expected = expected_runtime_service_token()
    candidate = str(value or "").strip()
    return bool(expected) and candidate == expected

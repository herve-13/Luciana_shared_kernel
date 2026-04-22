from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Any


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    text = str(raw or "").strip()
    if not text:
        raise ValueError("token invalide")
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _sign(payload_b64: str, *, secret: str) -> str:
    signature = hmac.new(str(secret or "").encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return _b64url_encode(signature)


def iso_from_unix(exp_ts: int) -> str:
    return datetime.fromtimestamp(int(exp_ts), tz=timezone.utc).isoformat().replace("+00:00", "Z")


def issue_token(*, payload: dict[str, Any], secret: str) -> str:
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(payload_json)
    return f"{payload_b64}.{_sign(payload_b64, secret=secret)}"


def verify_token(token: str, *, secret: str) -> dict[str, Any]:
    raw = str(token or "").strip()
    if "." not in raw:
        raise ValueError("token invalide")
    payload_b64, signature_b64 = raw.split(".", 1)
    if not hmac.compare_digest(signature_b64, _sign(payload_b64, secret=secret)):
        raise ValueError("signature token invalide")
    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError("payload token invalide") from exc
    if not isinstance(payload, dict):
        raise ValueError("payload token invalide")
    exp = int(payload.get("exp") or 0)
    if int(time.time()) >= exp:
        raise ValueError("token expire")
    return payload

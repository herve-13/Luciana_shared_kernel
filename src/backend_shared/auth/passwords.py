from __future__ import annotations

import hashlib
import hmac
import os

_PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        str(password or "").encode("utf-8"),
        bytes.fromhex(salt),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iter_s, salt, digest = str(stored or "").split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iters = int(iter_s)
        calc = hashlib.pbkdf2_hmac(
            "sha256",
            str(password or "").encode("utf-8"),
            bytes.fromhex(salt),
            iters,
        ).hex()
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False

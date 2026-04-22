from __future__ import annotations

import json
from typing import Any

from backend_shared.core.db import connect_dict


class SystemConfigurationRepository:
    _CONFIG_KEY = "global_system_configuration"

    def _connect(self):
        return connect_dict(autocommit=True)

    def ensure_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS system_settings (
                        setting_key VARCHAR(64) NOT NULL,
                        payload_json JSON NOT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        PRIMARY KEY (setting_key)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
        finally:
            conn.close()

    @staticmethod
    def _parse_json(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return dict(value)
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except Exception:
                return {}
            if isinstance(parsed, dict):
                return parsed
        return {}

    def get_configuration(self) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT setting_key, payload_json, created_at, updated_at
                    FROM system_settings
                    WHERE setting_key=%s
                    LIMIT 1
                    """,
                    (self._CONFIG_KEY,),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        if not row:
            return None
        return {
            "setting_key": str(row.get("setting_key") or self._CONFIG_KEY),
            "payload_json": self._parse_json(row.get("payload_json")),
            "created_at": row.get("created_at"),
            "updated_at": row.get("updated_at"),
        }

    def upsert_configuration(self, *, payload_json: dict[str, Any]) -> dict[str, Any]:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO system_settings (setting_key, payload_json)
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE
                        payload_json=VALUES(payload_json)
                    """,
                    (
                        self._CONFIG_KEY,
                        json.dumps(payload_json, ensure_ascii=False),
                    ),
                )
        finally:
            conn.close()
        return self.get_configuration() or {
            "setting_key": self._CONFIG_KEY,
            "payload_json": dict(payload_json),
            "created_at": None,
            "updated_at": None,
        }


system_configuration_repository = SystemConfigurationRepository()

from __future__ import annotations

from typing import Any

from backend_shared.core.config import settings


def connect_dict(*, autocommit: bool = True):
    try:
        import pymysql  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("pymysql is required for backend_shared repositories.") from exc

    return pymysql.connect(
        host=settings.memory_db_host,
        port=int(settings.memory_db_port),
        user=settings.memory_db_user,
        password=settings.memory_db_password,
        database=settings.memory_db_name,
        charset="utf8mb4",
        autocommit=autocommit,
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=int(settings.memory_db_connect_timeout),
    )


def table_exists(cur: Any, *, table: str) -> bool:
    cur.execute(
        """
        SELECT 1
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
        LIMIT 1
        """,
        (table,),
    )
    return bool(cur.fetchone())


def column_exists(cur: Any, *, table: str, column: str) -> bool:
    cur.execute(
        """
        SELECT 1
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
        LIMIT 1
        """,
        (table, column),
    )
    return bool(cur.fetchone())


def index_exists(cur: Any, *, table: str, index_name: str) -> bool:
    cur.execute(
        """
        SELECT 1
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND INDEX_NAME = %s
        LIMIT 1
        """,
        (table, index_name),
    )
    return bool(cur.fetchone())

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.types.json import Jsonb


class PostgresStore:
    """PostgreSQL adapter for replay protection, audit, outbox, and HITL state."""

    def __init__(self, database_url: str | None = None) -> None:
        dsn = database_url or os.getenv("DATABASE_URL")
        if not dsn:
            raise ValueError("DATABASE_URL is required when DB_ADAPTER=postgres")
        self.conn = psycopg.connect(dsn, autocommit=True)

    def consume_jti(
        self, tenant_id: str, jti: str, expires_at_epoch: int | None = None
    ) -> bool:
        expires_at = (
            datetime.fromtimestamp(expires_at_epoch, tz=timezone.utc)
            if expires_at_epoch is not None
            else None
        )
        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO replay_jti (tenant_id, jti, expires_at)
                VALUES (%s, %s, COALESCE(%s::timestamptz, 'infinity'::timestamptz))
                ON CONFLICT (tenant_id, jti) DO UPDATE
                    SET expires_at = EXCLUDED.expires_at
                    WHERE replay_jti.expires_at <= now()
                RETURNING jti
                """,
                (tenant_id, jti, expires_at),
            )
            return cursor.fetchone() is not None

    def record_audit(self, record: dict[str, Any]) -> None:
        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_log (tenant_id, sub, tool_name, decision)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    record["tenant_id"],
                    record["sub"],
                    record["tool_name"],
                    Jsonb(record),
                ),
            )

    def enqueue_outbox(self, event: dict[str, Any]) -> None:
        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO outbox (tenant_id, event_type, payload)
                VALUES (%s, %s, %s)
                """,
                (
                    event["tenant_id"],
                    event["event_type"],
                    Jsonb(event["payload"]),
                ),
            )

    def enqueue_hitl(self, item: dict[str, Any]) -> dict[str, Any]:
        pending_item = {**item, "status": "pending"}
        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO hitl_queue (hitl_id, tenant_id, status, item)
                VALUES (%s, %s, 'pending', %s)
                ON CONFLICT (hitl_id) DO UPDATE
                    SET tenant_id = EXCLUDED.tenant_id,
                        status = 'pending',
                        item = EXCLUDED.item,
                        updated_at = now()
                RETURNING item
                """,
                (
                    pending_item["hitl_id"],
                    pending_item["tenant_id"],
                    Jsonb(pending_item),
                ),
            )
            row = cursor.fetchone()
        return row[0]

    def list_hitl(self, tenant_id: str | None = None) -> list[dict[str, Any]]:
        if tenant_id is None:
            query = "SELECT item FROM hitl_queue ORDER BY created_at, hitl_id"
            params: tuple[Any, ...] = ()
        else:
            query = (
                "SELECT item FROM hitl_queue WHERE tenant_id = %s "
                "ORDER BY created_at, hitl_id"
            )
            params = (tenant_id,)
        with self.conn.cursor() as cursor:
            cursor.execute(query, params)
            return [row[0] for row in cursor.fetchall()]

    def decide_hitl(
        self, hitl_id: str, approved: bool, reviewer: str
    ) -> dict[str, Any] | None:
        status = "approved" if approved else "rejected"
        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE hitl_queue
                SET status = %s,
                    item = item || jsonb_build_object('status', %s, 'reviewer', %s),
                    updated_at = now()
                WHERE hitl_id = %s AND status = 'pending'
                RETURNING item
                """,
                (status, status, reviewer, hitl_id),
            )
            row = cursor.fetchone()
        return row[0] if row else None

    def close(self) -> None:
        self.conn.close()

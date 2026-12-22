from __future__ import annotations

import sqlite3
import threading
import time
from typing import Optional


class SQLiteReplayStore:
    """Thread-safe, TTL-aware single-use JTI store for local/CI verification."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS consumed_jtis (
                    jti TEXT PRIMARY KEY,
                    expires_at_epoch INTEGER NOT NULL,
                    consumed_at_epoch INTEGER NOT NULL
                )
                """
            )

    def consume_jti(self, jti: str, expires_at_epoch: int, now_epoch: Optional[int] = None) -> bool:
        if not jti:
            return False
        now = now_epoch if now_epoch is not None else int(time.time())
        with self._lock:
            with self._conn:
                self._conn.execute("DELETE FROM consumed_jtis WHERE expires_at_epoch <= ?", (now,))
                cur = self._conn.execute(
                    """
                    INSERT OR IGNORE INTO consumed_jtis (jti, expires_at_epoch, consumed_at_epoch)
                    VALUES (?, ?, ?)
                    """,
                    (jti, expires_at_epoch, now),
                )
                return cur.rowcount == 1

    def close(self) -> None:
        with self._lock:
            self._conn.close()

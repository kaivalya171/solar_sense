"""Tiny SQL access layer shared by the SQLite and Postgres stores.

Queries are written with `?` placeholders and portable SQL (ON CONFLICT upserts); the Postgres
adapter converts placeholders to `%s`.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Protocol


class Db(Protocol):
    def execute(self, sql: str, params: Sequence = ()) -> list[tuple]: ...
    def rowcount(self, sql: str, params: Sequence = ()) -> int: ...
    @contextmanager
    def tx(self) -> Iterator[None]: ...


class SqliteDb:
    def __init__(self, path: str = ":memory:"):
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._depth = 0

    def execute(self, sql: str, params: Sequence = ()) -> list[tuple]:
        with self._lock:
            return self._conn.execute(sql, tuple(params)).fetchall()

    def rowcount(self, sql: str, params: Sequence = ()) -> int:
        with self._lock:
            return self._conn.execute(sql, tuple(params)).rowcount

    def script(self, sql: str) -> None:
        with self._lock:
            self._conn.executescript(sql)

    @contextmanager
    def tx(self) -> Iterator[None]:
        with self._lock:
            outer = self._depth == 0
            if outer:
                self._conn.execute("BEGIN IMMEDIATE")
            self._depth += 1
            try:
                yield
            except BaseException:
                self._depth -= 1
                if outer:
                    self._conn.execute("ROLLBACK")
                raise
            self._depth -= 1
            if outer:
                self._conn.execute("COMMIT")


class PostgresDb:
    """Pooled Postgres connections; a transaction pins one connection for its duration."""

    def __init__(self, url: str):
        from psycopg_pool import ConnectionPool

        self._pool = ConnectionPool(url, min_size=1, max_size=5, kwargs={"autocommit": True}, open=True,
                                    check=ConnectionPool.check_connection)
        self._local = threading.local()

    @staticmethod
    def _pg(sql: str) -> str:
        return sql.replace("?", "%s")

    @contextmanager
    def _conn(self):
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            yield conn
            return
        with self._pool.connection() as conn:
            yield conn

    def execute(self, sql: str, params: Sequence = ()) -> list[tuple]:
        with self._conn() as conn:
            cur = conn.execute(self._pg(sql), tuple(params))
            return cur.fetchall() if cur.description else []

    def rowcount(self, sql: str, params: Sequence = ()) -> int:
        with self._conn() as conn:
            return conn.execute(self._pg(sql), tuple(params)).rowcount

    def script(self, sql: str) -> None:
        with self._conn() as conn:
            for stmt in filter(None, (s.strip() for s in sql.split(";"))):
                conn.execute(stmt)

    @contextmanager
    def tx(self) -> Iterator[None]:
        if getattr(self._local, "conn", None) is not None:
            yield
            return
        with self._pool.connection() as conn, conn.transaction():
            self._local.conn = conn
            try:
                yield
            finally:
                self._local.conn = None

    def close(self) -> None:
        self._pool.close()

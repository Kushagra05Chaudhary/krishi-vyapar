"""PostgreSQL access layer (NFR-MNT-002).

All application SQL goes through these helpers. Connections are opened lazily per
thread and re-opened if broken, which suits stateless serverless invocations.
Every query uses bound parameters (never string formatting) to prevent injection.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager

import psycopg
from django.conf import settings
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

_local = threading.local()


class DatabaseUnavailable(Exception):
    """Raised when the Supabase PostgreSQL database cannot be reached (NFR-AVL-001)."""


def _dsn() -> str:
    dsn = getattr(settings, "APP_DATABASE_URL", "")
    if not dsn:
        raise DatabaseUnavailable("DATABASE_URL is not configured")
    return dsn


def get_conn() -> psycopg.Connection:
    conn = getattr(_local, "conn", None)
    if conn is None or conn.closed or conn.broken:
        kwargs = {
            "row_factory": dict_row,
            "autocommit": True,
            "connect_timeout": getattr(settings, "DB_CONNECT_TIMEOUT", 10),
            "prepare_threshold": getattr(settings, "DB_PREPARE_THRESHOLD", None),
        }
        opts = getattr(settings, "DB_CONNECTION_OPTIONS", "-c search_path=app,public")
        if opts:
            kwargs["options"] = opts
        try:
            conn = psycopg.connect(_dsn(), **kwargs)
        except (psycopg.OperationalError, psycopg.InterfaceError) as exc:
            raise DatabaseUnavailable(str(exc)) from exc
        _local.conn = conn
    return conn


def close_conn():
    conn = getattr(_local, "conn", None)
    if conn is not None and not conn.closed:
        try:
            conn.close()
        except psycopg.Error:
            pass
    _local.conn = None


@contextmanager
def transaction():
    """Atomic block. Nested calls create savepoints."""
    try:
        conn = get_conn()
        with conn.transaction():
            yield conn
    except (psycopg.OperationalError, psycopg.InterfaceError) as exc:
        close_conn()
        raise DatabaseUnavailable(str(exc)) from exc


def _run(sql, params=None):
    try:
        conn = get_conn()
        return conn.execute(sql) if params is None else conn.execute(sql, params)
    except (psycopg.OperationalError, psycopg.InterfaceError) as exc:
        close_conn()
        raise DatabaseUnavailable(str(exc)) from exc


def fetch_one(sql, params=None):
    return _run(sql, params).fetchone()


def fetch_all(sql, params=None):
    return _run(sql, params).fetchall()


def fetch_val(sql, params=None):
    row = fetch_one(sql, params)
    return None if row is None else next(iter(row.values()))


def execute(sql, params=None) -> int:
    return _run(sql, params).rowcount


def json(value):
    return Jsonb(value)


IntegrityError = psycopg.errors.IntegrityError
UniqueViolation = psycopg.errors.UniqueViolation

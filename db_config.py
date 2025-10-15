from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session


def _get_env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.getenv(name, default)
    return value


def _build_mysql_url() -> str:
    host = _get_env("DB_HOST", "localhost")
    port = _get_env("DB_PORT", "3306")
    db = _get_env("DB_NAME", "sample_planner")
    user = _get_env("DB_USER", "readonly")
    pw = _get_env("DB_PASSWORD", "")
    return f"mysql+pymysql://{user}:{pw}@{host}:{port}/{db}"


def get_engine() -> Engine:
    """
    Create and return a SQLAlchemy Engine for MySQL (PyMySQL driver).

    - Uses pool_pre_ping to avoid stale connections
    - Reasonable default pool sizing for Streamlit: small pool, limited overflow
    - Optional SSL mode via DB_SSL_MODE env (e.g., 'VERIFY_IDENTITY')
    """
    url = _build_mysql_url()

    # SSL options (RDS): set DB_SSL_MODE to one of MySQLdb/PyMySQL ssl_modes or custom
    ssl_mode = _get_env("DB_SSL_MODE")
    connect_args = {}
    if ssl_mode:
        # PyMySQL expects an ssl dict; if you set SSL mode, we pass an empty dict which
        # enables TLS. For VERIFY_IDENTITY you should configure system CA store.
        connect_args["ssl"] = {}

    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_size=int(_get_env("DB_POOL_SIZE", "3")),
        max_overflow=int(_get_env("DB_MAX_OVERFLOW", "2")),
        pool_recycle=int(_get_env("DB_POOL_RECYCLE_SECS", "1800")),  # 30 min
        connect_args=connect_args,
    )
    return engine


@contextmanager
def get_session(engine: Optional[Engine] = None) -> Iterator[Session]:
    """Context manager yielding a SQLAlchemy ORM Session bound to the engine."""
    eng = engine or get_engine()
    SessionLocal = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    session: Session = SessionLocal()
    try:
        yield session
    finally:
        session.close()



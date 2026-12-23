import ssl

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.db_connection import is_neon_url, prepare_async_connection
from app.services import approved_index

NEON = "postgresql://test:fake@ep-example.us-west-2.aws.neon.tech/smartpyq_db"


def test_neon_url_normalizes_and_verifies_tls():
    url, args = prepare_async_connection(NEON+"?sslmode=require&channel_binding=require")
    assert url.drivername == "postgresql+asyncpg"
    assert not url.query
    assert args["ssl"].verify_mode == ssl.CERT_REQUIRED
    assert args["ssl"].check_hostname
    assert args["ssl"].minimum_version == ssl.TLSVersion.TLSv1_2
    assert args["timeout"] == 30
    engine = create_async_engine(url, connect_args=args, pool_size=3, max_overflow=2, hide_parameters=True)
    assert engine.pool.size() == 3
    assert engine.sync_engine.hide_parameters


@pytest.mark.parametrize("suffix", ["?sslmode=disable", "?sslmode=prefer", "?host=unexpected"])
def test_neon_fails_closed(suffix):
    with pytest.raises(ValueError):
        prepare_async_connection(NEON+suffix)


def test_pooled_url_rejected():
    with pytest.raises(ValueError, match="direct"):
        prepare_async_connection(NEON.replace("ep-example.", "ep-example-pooler."))


def test_render_and_sqlite_unchanged():
    url, args = prepare_async_connection("postgresql://user:fake@dpg-local/db")
    assert url.drivername == "postgresql+asyncpg"
    assert args == {}
    assert not is_neon_url(url)
    sqlite, args = prepare_async_connection("sqlite+aiosqlite:///./test.db")
    assert sqlite.drivername == "sqlite+aiosqlite" and args == {}


def test_neon_recovery_sweep_less_frequent(monkeypatch):
    monkeypatch.setattr(approved_index.settings, "DATABASE_URL", NEON)
    assert approved_index.sweep_interval() == 1800
    monkeypatch.setattr(approved_index.settings, "DATABASE_URL", "sqlite+aiosqlite:///./test.db")
    assert approved_index.sweep_interval() == 120

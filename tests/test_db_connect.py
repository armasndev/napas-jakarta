import sys
from types import SimpleNamespace

import pytest

from app import db


class FakeOperationalError(Exception):
    pass


def fake_psycopg(monkeypatch, failures: int):
    calls = []

    def connect(dsn, **kwargs):
        calls.append(kwargs)
        if len(calls) <= failures:
            raise FakeOperationalError("waking up")
        return "connection"

    monkeypatch.setitem(
        sys.modules,
        "psycopg",
        SimpleNamespace(connect=connect, OperationalError=FakeOperationalError),
    )
    monkeypatch.setattr(db.time, "sleep", lambda _seconds: None)
    return calls


def test_connect_retries_until_database_wakes(monkeypatch):
    calls = fake_psycopg(monkeypatch, failures=2)
    assert db.connect("postgres://example") == "connection"
    assert len(calls) == 3
    assert calls[0] == {"connect_timeout": db.CONNECT_TIMEOUT_SECONDS}


def test_connect_healthy_database_is_single_attempt(monkeypatch):
    calls = fake_psycopg(monkeypatch, failures=0)
    db.connect("postgres://example")
    assert len(calls) == 1


def test_connect_gives_up_after_attempts(monkeypatch):
    calls = fake_psycopg(monkeypatch, failures=5)
    with pytest.raises(FakeOperationalError):
        db.connect("postgres://example")
    assert len(calls) == db.CONNECT_ATTEMPTS

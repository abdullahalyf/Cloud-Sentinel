"""The busy-timeout helper must report a failure, not die with a NameError that hides it."""
import logging

from brain.__main__ import tighten_the_write_timeout


class _BrokenConn:
    def execute(self, *_a, **_k):
        raise RuntimeError("database is locked")


class _Store:
    _conn = _BrokenConn()


def test_a_failing_pragma_is_logged_and_does_not_raise(caplog):
    with caplog.at_level(logging.WARNING, logger="brain"):
        tighten_the_write_timeout(_Store())   # used to raise NameError: name 'log' is not defined
    assert "could not tighten the busy timeout" in caplog.text
    assert "database is locked" in caplog.text


def test_a_store_without_a_sqlite_connection_is_left_alone():
    class _NoConn:
        pass
    tighten_the_write_timeout(_NoConn())   # Supabase store: nothing to tighten, no error

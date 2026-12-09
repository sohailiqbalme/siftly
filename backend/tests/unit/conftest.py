"""Unit-suite fixtures: repair logging state polluted by in-process migrations.

Alembic's `env.py` calls `logging.config.fileConfig(alembic.ini)`, and
`fileConfig` disables every logger that already exists
(`disable_existing_loggers=True`, the default). Any test that runs
`command.upgrade` in-process therefore leaves every previously imported
module's logger with `disabled=True` for the rest of the process — a later
test that asserts on `caplog` (e.g. the m4 engine fault-isolation test)
then sees no log records at all, even though the code under test logged.

This autouse fixture snapshots every logger's `disabled` flag before each
test and restores it afterwards, so a migration run in one test can never
silence logging in another. It deliberately does not touch the m4 test or
any test assertion; the pollution is repaired at the polluting boundary.
"""

import logging
from collections.abc import Generator

import pytest


def _all_loggers() -> list[logging.Logger]:
    """Every live logger, including the root logger."""
    loggers: list[logging.Logger] = [logging.getLogger()]
    for entry in logging.getLogger().manager.loggerDict.values():
        if isinstance(entry, logging.Logger):
            loggers.append(entry)
    return loggers


@pytest.fixture(autouse=True)
def _restore_logger_disabled_flags() -> Generator[None, None, None]:
    """Snapshot logger `disabled` flags; restore them after the test."""
    before = {logger.name: logger.disabled for logger in _all_loggers()}
    yield
    for logger in _all_loggers():
        if logger.name in before:
            logger.disabled = before[logger.name]
        else:
            # A logger created during the test was never disabled by an
            # earlier fileConfig; leave it enabled unless the test itself
            # disabled it — only fileConfig-disabled loggers need repair,
            # and those all existed before the test started.
            if logger.disabled:
                logger.disabled = False

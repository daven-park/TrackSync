from __future__ import annotations

import logging
import sys
from collections.abc import Iterator

import pytest

from setlister.api import log_setup

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def restore_app_logger() -> Iterator[None]:
    logger = logging.getLogger("setlister")
    level, handlers, propagate = logger.level, list(logger.handlers), logger.propagate
    for handler in handlers:
        logger.removeHandler(handler)
    try:
        yield
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            if handler not in handlers:
                handler.close()
        for handler in handlers:
            logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = propagate


@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR"])
def test_configure_logging_sets_level_and_one_stderr_handler(level: str) -> None:
    logger = logging.getLogger("setlister")
    other = logging.NullHandler()
    logger.addHandler(other)
    logger.propagate = False
    log_setup.configure_logging({"SETLISTER_LOG_LEVEL": level})
    handlers = [handler for handler in logger.handlers if handler.name == "setlister-stderr"]
    assert len(handlers) == 1
    handler = handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    assert handler.stream is sys.stderr
    assert handler.formatter is not None
    assert handler.formatter._fmt == "%(levelname)s: %(name)s: %(message)s"
    assert (
        handler.format(
            logging.LogRecord("setlister.fixture", logging.INFO, "fixture.py", 1, "ready %d", (2,), None)
        )
        == "INFO: setlister.fixture: ready 2"
    )
    assert logger.level == logging.getLevelNamesMapping()[level]
    assert logger.propagate is False
    log_setup.configure_logging({"SETLISTER_LOG_LEVEL": "INFO"})
    assert logger.handlers == [other, handler]
    assert logger.level == logging.INFO


@pytest.mark.parametrize("environ", [{}, {"SETLISTER_LOG_LEVEL": ""}])
def test_configure_logging_without_a_value_changes_nothing(environ: dict[str, str]) -> None:
    logger = logging.getLogger("setlister")
    logger.setLevel(logging.ERROR)
    logger.propagate = False
    handler = logging.NullHandler()
    logger.addHandler(handler)
    log_setup.configure_logging(environ)
    assert logger.level == logging.ERROR
    assert logger.handlers == [handler]
    assert logger.propagate is False


def test_configure_logging_rejects_an_unknown_level() -> None:
    logger = logging.getLogger("setlister")
    before = logger.level, list(logger.handlers), logger.propagate
    with pytest.raises(ValueError) as error:
        log_setup.configure_logging({"SETLISTER_LOG_LEVEL": "LOUD"})
    assert str(error.value) == ("SETLISTER_LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, got 'LOUD'")
    assert (logger.level, logger.handlers, logger.propagate) == before

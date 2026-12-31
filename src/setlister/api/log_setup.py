from __future__ import annotations

import logging
from collections.abc import Mapping

LOG_LEVEL_ENV = "SETLISTER_LOG_LEVEL"
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
HANDLER_NAME = "setlister-stderr"
LOG_FORMAT = "%(levelname)s: %(name)s: %(message)s"


def configure_logging(environ: Mapping[str, str]) -> None:
    value = environ.get(LOG_LEVEL_ENV)
    if not value:
        return
    if value not in LOG_LEVELS:
        raise ValueError(f"{LOG_LEVEL_ENV} must be one of DEBUG, INFO, WARNING, ERROR, got {value!r}")
    logger = logging.getLogger("setlister")
    logger.setLevel(value)
    if not any(handler.name == HANDLER_NAME for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        handler.set_name(HANDLER_NAME)
        logger.addHandler(handler)

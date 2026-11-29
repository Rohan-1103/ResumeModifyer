"""Allowlisted structured logs; exclude exception text and request data."""

import json
import logging
import sys
from datetime import UTC, datetime

LOGGER = logging.getLogger("resume_modifier")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, str | int | float] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "event": str(getattr(record, "event", "application_event")),
        }
        for key in ("request_id", "method", "status_code", "duration_ms", "error_code"):
            value = getattr(record, key, None)
            if isinstance(value, (str, int, float)):
                data[key] = value
        return json.dumps(data)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    LOGGER.handlers = [handler]
    LOGGER.setLevel(level)
    LOGGER.propagate = False

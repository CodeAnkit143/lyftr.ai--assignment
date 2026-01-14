import json
import logging
import sys
from config import settings


class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "message": record.getMessage()
        }

        # Add extra fields if present
        if hasattr(record, 'extra_fields'):
            log_data.update(record.extra_fields)

        return json.dumps(log_data)


def setup_logger():
    logger = logging.getLogger("app")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL))

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    logger.addHandler(handler)

    return logger


def log_request(data: dict):
    logger = logging.getLogger("app")
    record = logger.makeRecord(
        logger.name, logging.INFO, "", 0, "", (), None
    )
    record.extra_fields = data
    logger.handle(record)
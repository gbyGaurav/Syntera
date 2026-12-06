import json
import logging
import sys
from typing import Any


class StructuredFormatter(logging.Formatter):
    """Custom formatter producing structured log entries with metadata masking."""

    MASKED_KEYS = {"api_key", "password", "secret", "token", "authorization"}

    def format(self, record: logging.LogRecord) -> str:
        log_data: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Attach custom metadata if present in extra
        for key in ["dataset_id", "version_id", "agent_name", "execution_id", "operation", "duration_ms", "status"]:
            if hasattr(record, key):
                val = getattr(record, key)
                if key.lower() in self.MASKED_KEYS and isinstance(val, str):
                    log_data[key] = "***MASKED***"
                else:
                    log_data[key] = val

        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data)


def setup_logging(log_level: str = "INFO") -> None:
    """Configures structured JSON logging for the entire application."""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Remove existing handlers
    root_logger.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredFormatter())
    root_logger.addHandler(handler)

    # Suppress verbose noisy third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Obtains a configured logger instance."""
    return logging.getLogger(name)

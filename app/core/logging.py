"""Logging configuration for the application.

Provides structured logging with proper formatting, handlers, and integration with Sentry.
"""

import logging
import logging.config
import sys
import re
from typing import Dict, Any

from app.core.config import settings


def redact_secrets(message: str) -> str:
    """Mask configured credentials and common URL/header secret formats."""
    for name in ("GEMINI_API_KEY", "OPENAI_API_KEY", "SUPABASE_SERVICE_ROLE_KEY",
                 "SUPABASE_SECRET_KEY", "AWS_SECRET_ACCESS_KEY", "JWT_SECRET",
                 "SMTP_PASSWORD"):
        value = getattr(settings, name, None)
        if value:
            message = message.replace(str(value), "[REDACTED]")
    message = re.sub(r"(?i)([?&](?:key|api_key|apikey|token|access_token|signature)=)[^\s&\"']+",
                     r"\1[REDACTED]", message)
    message = re.sub(r"(?i)(postgres(?:ql)?(?:\+asyncpg)?://[^:/\s]+:)[^@\s]+@",
                     r"\1[REDACTED]@", message)
    message = re.sub(r"(?i)((?:authorization|x-goog-api-key|apikey|api-key)[\"']?\s*[:=]\s*[\"']?(?:bearer\s+)?)[^\s,;\"'}]+",
                     r"\1[REDACTED]", message)
    return message


class SecretSafeFormatter(logging.Formatter):
    """Redact after formatting, including tracebacks and exception messages."""
    def format(self, record: logging.LogRecord) -> str:
        return redact_secrets(super().format(record))


class SecretSafeFilter(logging.Filter):
    """Sanitize message arguments before records reach file/console handlers."""
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_secrets(record.getMessage())
        record.args = ()
        return True


def setup_logging() -> None:
    """Setup application logging configuration."""
    
    # Logging configuration
    config: Dict[str, Any] = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "()": "app.core.logging.SecretSafeFormatter",
                "fmt": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S"
            },
            "detailed": {
                "()": "app.core.logging.SecretSafeFormatter",
                "fmt": "%(asctime)s - %(name)s - %(levelname)s - %(pathname)s:%(lineno)d - %(funcName)s - %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S"
            },
            "json": {
                "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
                "format": "%(asctime)s %(name)s %(levelname)s %(pathname)s %(lineno)d %(funcName)s %(message)s"
            }
        },
        "filters": {"secrets": {"()": "app.core.logging.SecretSafeFilter"}},
        "handlers": {
            "console": {
                "filters": ["secrets"],
                "class": "logging.StreamHandler",
                "level": "INFO",
                "formatter": "default",
                "stream": sys.stdout
            },
            "file": {
                "filters": ["secrets"],
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "detailed",
                "filename": "logs/app.log",
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5
            },
            "error_file": {
                "filters": ["secrets"],
                "class": "logging.handlers.RotatingFileHandler",
                "level": "ERROR",
                "formatter": "detailed",
                "filename": "logs/error.log",
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5
            }
        },
        "loggers": {
            # HTTP client INFO logs may contain signed URLs or query credentials.
            "httpx": {"level": "WARNING"},
            "httpcore": {"level": "WARNING"},
            "app": {
                "level": "DEBUG" if settings.DEBUG else "INFO",
                "handlers": ["console", "file", "error_file"],
                "propagate": False
            },
            "sqlalchemy.engine": {
                "level": "INFO" if settings.DEBUG else "WARNING",
                "handlers": ["console"],
                "propagate": False
            },
            "uvicorn": {
                "level": "INFO",
                "handlers": ["console"],
                "propagate": False
            },
            "celery": {
                "level": "INFO",
                "handlers": ["console", "file"],
                "propagate": False
            }
        },
        "root": {
            "level": "INFO",
            "handlers": ["console"]
        }
    }
    
    # Create logs directory if it doesn't exist
    import os
    os.makedirs("logs", exist_ok=True)
    
    # Apply logging configuration
    logging.config.dictConfig(config)
    
    # Setup Sentry integration if configured
    if settings.SENTRY_DSN and settings.SENTRY_DSN.startswith("https://"):
        try:
            import sentry_sdk
            from sentry_sdk.integrations.logging import LoggingIntegration
            from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
            from sentry_sdk.integrations.fastapi import FastApiIntegration
            
            sentry_logging = LoggingIntegration(
                level=logging.INFO,
                event_level=logging.ERROR
            )
            
            sentry_sdk.init(
                dsn=settings.SENTRY_DSN,
                environment=settings.ENV,
                integrations=[
                    sentry_logging,
                    SqlalchemyIntegration(),
                    FastApiIntegration()
                ],
                traces_sample_rate=0.1 if settings.ENV == "production" else 1.0,
                send_default_pii=False
            )
            
            logging.getLogger("app").info("Sentry integration initialized")
        except ImportError:
            logging.getLogger("app").warning("Sentry SDK not installed, skipping integration")
        except Exception as e:
            logging.getLogger("app").error(f"Failed to initialize Sentry: {e}")

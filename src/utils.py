"""
Shopee Web Scraper — Utility Module
Logging setup, retry logic, and helper functions.
"""

import logging
import os
import random
import time
import functools
from pathlib import Path
from typing import Any, Callable

import yaml


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file with environment variable overrides."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    # Environment variable overrides
    env_overrides = {
        "SCRAPER_MARKETPLACE": ("scraper", "marketplace"),
        "SCRAPER_MAX_PAGES": ("scraper", "max_pages"),
        "SCRAPER_PROXY_URL": ("proxy", "url"),
        "SCRAPER_COOKIE": ("auth", "cookie"),
        "SCRAPER_OUTPUT_FORMAT": ("output", "format"),
        "SCRAPER_LOG_LEVEL": ("logging", "level"),
        "TELEGRAM_BOT_TOKEN": ("notification", "telegram", "bot_token"),
        "TELEGRAM_CHAT_ID": ("notification", "telegram", "chat_id"),
    }

    for env_key, config_keys in env_overrides.items():
        value = os.environ.get(env_key)
        if value is not None:
            # Navigate to nested config key and set value
            obj = config
            for key in config_keys[:-1]:
                obj = obj.setdefault(key, {})
            # Type coercion for known integer fields
            if config_keys[-1] in ("max_pages",):
                value = int(value)
            obj[config_keys[-1]] = value

    # If proxy enabled via env but not in config
    if os.environ.get("SCRAPER_PROXY_URL"):
        config.setdefault("proxy", {})["enabled"] = True

    return config


def setup_logging(config: dict) -> logging.Logger:
    """Configure application-wide logging."""
    log_config = config.get("logging", {})
    log_level = getattr(logging, log_config.get("level", "INFO").upper(), logging.INFO)
    log_file = log_config.get("file", "logs/scraper.log")

    # Ensure log directory exists
    log_dir = Path(log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    # Configure root logger
    logger = logging.getLogger("shopee_scraper")
    logger.setLevel(log_level)

    # Avoid duplicate handlers on re-initialization
    if logger.handlers:
        logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_fmt = logging.Formatter(
        "%(asctime)s │ %(levelname)-7s │ %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_fmt)
    logger.addHandler(console_handler)

    # File handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(log_level)
    file_fmt = logging.Formatter(
        "%(asctime)s │ %(levelname)-7s │ %(name)s │ %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_fmt)
    logger.addHandler(file_handler)

    return logger


def get_logger() -> logging.Logger:
    """Get the application logger instance."""
    return logging.getLogger("shopee_scraper")


def retry(max_retries: int = 3, base_delay: float = 2.0, backoff_factor: float = 2.0):
    """
    Decorator for retry logic with exponential backoff and jitter.

    Args:
        max_retries: Maximum number of retry attempts.
        base_delay: Initial delay between retries in seconds.
        backoff_factor: Multiplier for delay on each subsequent retry.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            logger = get_logger()
            last_exception = None

            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = base_delay * (backoff_factor ** (attempt - 1))
                        jitter = random.uniform(0.5, 1.5)
                        sleep_time = delay * jitter
                        logger.warning(
                            f"Attempt {attempt}/{max_retries} failed for "
                            f"{func.__name__}: {e}. Retrying in {sleep_time:.1f}s..."
                        )
                        time.sleep(sleep_time)
                    else:
                        logger.error(
                            f"All {max_retries} attempts failed for "
                            f"{func.__name__}: {e}"
                        )

            raise last_exception  # type: ignore

        return wrapper

    return decorator


def random_delay(base_delay: float = 3.0) -> None:
    """Sleep for a randomized duration (±50% of base_delay)."""
    delay = base_delay * random.uniform(0.5, 1.5)
    time.sleep(delay)


def get_shopee_base_url(marketplace: str) -> str:
    """Get the base URL for a Shopee marketplace."""
    marketplace_urls = {
        "id": "https://shopee.co.id",
        "sg": "https://shopee.sg",
        "my": "https://shopee.com.my",
        "th": "https://shopee.co.th",
        "vn": "https://shopee.vn",
        "ph": "https://shopee.ph",
        "tw": "https://shopee.tw",
        "br": "https://shopee.com.br",
    }
    url = marketplace_urls.get(marketplace.lower())
    if not url:
        raise ValueError(
            f"Unknown marketplace: '{marketplace}'. "
            f"Supported: {list(marketplace_urls.keys())}"
        )
    return url


def get_shopee_api_url(marketplace: str) -> str:
    """Get the API base URL for a Shopee marketplace."""
    marketplace_api_urls = {
        "id": "https://shopee.co.id/api/v4",
        "sg": "https://shopee.sg/api/v4",
        "my": "https://shopee.com.my/api/v4",
        "th": "https://shopee.co.th/api/v4",
        "vn": "https://shopee.vn/api/v4",
        "ph": "https://shopee.ph/api/v4",
        "tw": "https://shopee.tw/api/v4",
        "br": "https://shopee.com.br/api/v4",
    }
    url = marketplace_api_urls.get(marketplace.lower())
    if not url:
        raise ValueError(f"Unknown marketplace: '{marketplace}'.")
    return url

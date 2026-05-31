"""Configuration management for Rx-Isolate

Configuration priority: config.yaml > .env > code defaults
"""
import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

load_dotenv()

# Default values
_DEFAULTS = {
    "threshold_seconds": 3,
    "cache_ttl_seconds": 60,
    "log_level": "INFO",
    "enable_llm_summary": True,
    "hospital_name": "某医院",
    "llm_model": "gpt-4o-mini",
    "llm_timeout": 10,
}


def _load_yaml_config() -> dict[str, Any]:
    """Load config.yaml if it exists"""
    config_path = Path("config.yaml")
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def get_config(key: str) -> Any:
    """Get configuration value with priority: config.yaml > .env > defaults

    Args:
        key: Configuration key

    Returns:
        Configuration value
    """
    yaml_config = _load_yaml_config()

    # Map config.yaml keys to environment variable keys
    env_mapping = {
        "threshold_seconds": "SUSPICIOUS_THRESHOLD_SECONDS",
        "cache_ttl_seconds": "CACHE_TTL_SECONDS",
        "log_level": "LOG_LEVEL",
        "enable_llm_summary": "ENABLE_LLM_SUMMARY",
        "hospital_name": "HOSPITAL_NAME",
        "llm_model": "LLM_MODEL",
        "llm_timeout": "LLM_TIMEOUT",
    }

    # Priority 1: config.yaml
    if key in yaml_config:
        return yaml_config[key]

    # Priority 2: environment variable
    if key in env_mapping:
        env_val = os.getenv(env_mapping[key])
        if env_val is not None:
            # Type conversion based on key
            if key in ("threshold_seconds", "cache_ttl_seconds", "llm_timeout"):
                return int(env_val)
            elif key == "enable_llm_summary":
                return env_val.lower() in ("true", "1", "yes")
            return env_val

    # Priority 3: defaults
    return _DEFAULTS.get(key)


def get_threshold_seconds() -> int:
    """Get suspicious case threshold in seconds"""
    val = get_config("threshold_seconds")
    return max(1, int(val))  # Must be positive integer


def get_cache_ttl_seconds() -> int:
    """Get cache TTL in seconds"""
    return int(get_config("cache_ttl_seconds"))


def get_log_level() -> str:
    """Get log level"""
    return str(get_config("log_level")).upper()


def is_llm_summary_enabled() -> bool:
    """Check if LLM summary feature is enabled"""
    return bool(get_config("enable_llm_summary"))


def get_hospital_name() -> str:
    """Get hospital name"""
    return str(get_config("hospital_name"))


def get_llm_model() -> str:
    """Get LLM model name"""
    return str(get_config("llm_model"))


def get_llm_timeout() -> int:
    """Get LLM timeout in seconds"""
    return int(get_config("llm_timeout"))
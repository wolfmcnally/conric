"""Composable YAML configuration with caller-owned schemas."""

from .config import (
    Config,
    ConfigError,
    KeyPath,
    SchemaError,
    SecretRef,
    Source,
    Value,
    compose,
    load,
)

__all__ = [
    "Config",
    "ConfigError",
    "KeyPath",
    "SchemaError",
    "SecretRef",
    "Source",
    "Value",
    "compose",
    "load",
]

__version__ = "0.1.0"

"""Two leaf-owned schemas reused by an application; no provider is ever invoked."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from conric import ConfigError, SchemaError, Value, load


@dataclass(frozen=True)
class Provider:
    provider: str
    model: str
    endpoint: str
    egress: str


def provider_schema(value: Value) -> Provider:
    """Owned by a hypothetical inference leaf, reused by several parents."""
    if not isinstance(value, dict):
        raise SchemaError("expected_mapping")
    fields: dict[str, str] = {}
    for key in ("provider", "model", "endpoint", "egress"):
        item = value.get(key)
        if not isinstance(item, str) or not item:
            raise SchemaError("expected_string", path=(key,))
        fields[key] = item
    if fields["egress"] not in ("local", "cloud"):
        raise SchemaError("unknown_egress", path=("egress",))
    return Provider(**fields)


@dataclass(frozen=True)
class Reader:
    max_pages: int
    vision: Provider


def reader_schema(value: Value) -> Reader:
    """Owned by a hypothetical document leaf; it calls the inference leaf schema."""
    if not isinstance(value, dict):
        raise SchemaError("expected_mapping")
    count = value.get("max_pages")
    if type(count) is not int or count <= 0:
        raise SchemaError("expected_positive_integer", path=("max_pages",))
    try:
        vision = provider_schema(value.get("vision"))
    except SchemaError as exc:
        raise SchemaError(exc.reason, path=("vision",) + exc.path) from None
    return Reader(count, vision)


def application_schema(value: Value, *, local_only: bool) -> tuple[Provider, Reader]:
    """Application policy stays independent of any claim made in configuration data."""
    if not isinstance(value, dict):
        raise SchemaError("expected_mapping")
    try:
        primary = provider_schema(value.get("engine"))
    except SchemaError as exc:
        raise SchemaError(exc.reason, path=("engine",) + exc.path) from None
    try:
        reader = reader_schema(value.get("reader"))
    except SchemaError as exc:
        raise SchemaError(exc.reason, path=("reader",) + exc.path) from None
    selections = [(primary, ("engine", "egress")), (reader.vision, ("reader", "vision", "egress"))]
    if "fallback" in value:
        try:
            selections.append((provider_schema(value["fallback"]), ("fallback", "egress")))
        except SchemaError as exc:
            raise SchemaError(exc.reason, path=("fallback",) + exc.path) from None
    for selected, path in selections:
        if local_only and selected.egress != "local":
            raise SchemaError("cloud_forbidden", path=path)
    return primary, reader


def demonstration(directory: Path) -> dict[str, object]:
    """Write synthetic inputs and report observable composition/validation results."""
    base = directory / "defaults.yaml"
    base.write_text(
        "engine:\n  provider: chosen\n  model: small\n  endpoint: https://example.invalid/api\n"
        "  egress: cloud\nreader:\n  max_pages: 12\n  vision:\n    provider: local-engine\n"
        "    model: vision-small\n    endpoint: http://localhost:9000\n    egress: local\n"
        "credential: !env EXAMPLE_TOKEN\n",
        encoding="utf-8",
    )
    overlay = directory / "application.yaml"
    overlay.write_text(
        "include: [defaults.yaml]\nengine:\n  model: large\nlocal_only: false\n",
        encoding="utf-8",
    )
    config = load([overlay])
    primary, reader = config.validate(lambda value: application_schema(value, local_only=False))
    location = config.source(("engine", "model"))
    if location is None:
        raise RuntimeError("example model source missing")
    result: dict[str, object] = {
        "engine": asdict(primary),
        "reader": asdict(reader),
        "model_source": [location.file.name, location.line, location.column],
        "credential": config.redacted()["credential"],
    }
    try:
        config.validate(lambda value: application_schema(value, local_only=True))
    except ConfigError as exc:
        result["local_only"] = [exc.code, exc.reason, list(exc.path)]
    fallback = directory / "fallback.yaml"
    fallback.write_text(
        "engine:\n  egress: local\nfallback:\n  provider: explicit-fallback\n"
        "  model: fallback-model\n  endpoint: https://example.invalid/fallback\n  egress: cloud\n",
        encoding="utf-8",
    )
    try:
        load([overlay, fallback]).validate(lambda value: application_schema(value, local_only=True))
    except ConfigError as exc:
        result["fallback_local_only"] = [exc.code, exc.reason, list(exc.path)]
    invalid = directory / "invalid.yaml"
    invalid.write_text("reader:\n  max_pages: false\n", encoding="utf-8")
    try:
        load([overlay, invalid]).validate(reader_schema, path=("reader",))
    except ConfigError as exc:
        result["invalid"] = [exc.code, exc.reason, list(exc.path)]
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        print(json.dumps(demonstration(Path(temporary)), sort_keys=True))

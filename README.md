# Conric

Python library for composable YAML configuration. Callers own their schemas and product policy. Conric provides explicit safe loading, deterministic composition, winning-value provenance, unresolved secret references and callable validation at nested paths.

Python 3.11 or later is required. The managed development environment is defined by `pyproject.toml`, `.python-version` and `uv.lock`. PyYAML is the runtime dependency. Original code is [MIT](LICENSE); independently installed dependencies retain their own licenses. Version 1.0.1 fixes temporary storage cleanup in repository tests and keeps the public API and configuration behavior of 1.0.0. See [release preparation](RELEASE.md), [changes](CHANGELOG.md) and [provenance](PROVENANCE.md).

From this directory, run the synthetic example with the locked environment:

```sh
uv run --locked python examples/composition.py
```

```python
from conric import SchemaError, Value, load

def positive_integer(value: Value) -> int:
    if type(value) is not int or value <= 0:
        raise SchemaError("expected_positive_integer")
    return value

config = load(["settings.yaml"])
limit = config.validate(positive_integer, path=("reader", "max_pages"))
print(config.source(("reader", "max_pages")))
```

Files are UTF-8 mappings. A top-level `include` list loads relative bases before the including file; later explicit files override earlier ones. Mappings merge recursively; other values, including lists and explicit null, replace. All files must resolve within the supplied root, which defaults to the first file's parent. No ambient discovery, dotenv loading or environment interpolation occurs.

The scalar subset uses lowercase true/false/null and JSON numbers; other plain spellings, including dates, yes and empty values, remain strings. Reject duplicate/non-string keys, anchors/aliases, merge keys, unsafe tags, malformed explicit primitive tags and non-finite numeric values. Limits are 1 MiB per file, 8 MiB total, 64 file visits and collection depth 64.

`!env EXAMPLE_TOKEN` creates a `SecretRef`, never a credential value. `config.redacted()` and reference representations redact it; untagged strings are ordinary data. Leaves own credential resolution, provider selection and egress rules. Loading never calls a provider or weakens an independently supplied local-only restriction. The example demonstrates two leaf schemas reused by an application and rejection of primary/fallback cloud selection.

## Install from inspected source or wheel

From this standalone source directory:

```sh
uv pip install .
```

In an activated environment, install an inspected local wheel instead:

```sh
uv pip install ./conric-1.0.1-py3-none-any.whl
```

These examples assume uv and a selected environment already exist. They do not claim registry availability. For reproducible installation of the exact locked runtime and inspected artifacts, follow the release procedure. Run `examples/composition.py` using that environment’s Python from outside the source tree to observe provider preservation, secret-reference redaction and independent local-only refusals.

Development and release checks use the managed Python 3.11 environment with a current patch release. The runtime library’s Python floor does not establish test-tool compatibility with every earlier patch release.

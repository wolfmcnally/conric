# Prepare a release

Version 0.1.0 is the first release candidate. This procedure creates local artifacts only. The operator separately approves the exact public source surface, artifact hashes, tag and publication action. The API remains experimental; preparation does not amend the compatibility policy or claim human acceptance. No publisher credentials are required.

## Clean source and build

Use the committed managed Python 3.11 runtime, uv and lockfile. From this standalone directory, provision the existing locked environment:

```sh
uv sync --locked --managed-python
```

Create a fresh private workspace outside the source tree:

```sh
RELEASE_DIR=$(mktemp -d)
```

Export the explicit inventory in `export_public.py`. The destination must not exist; its parent must exist. Selected inputs must be regular files with no symlinks within the source root. External ancestor aliases are resolved normally. Unexpected files are excluded. The source and its private history are never modified. A write failure leaves partial output for diagnosis and must not be treated as a candidate.

```sh
uv run --locked --managed-python python export_public.py "$RELEASE_DIR/source-a"
```

Prove self-contained repeat export using the first snapshot:

```sh
uv run --locked --managed-python python "$RELEASE_DIR/source-a/export_public.py" "$RELEASE_DIR/source-b"
```

Build from both exported snapshots with the same timestamp and exact backend:

```sh
SOURCE_DATE_EPOCH=1609459200 uv build --managed-python "$RELEASE_DIR/source-a" --out-dir "$RELEASE_DIR/dist-a"
```

```sh
SOURCE_DATE_EPOCH=1609459200 uv build --managed-python "$RELEASE_DIR/source-b" --out-dir "$RELEASE_DIR/dist-b"
```

Compare both wheels and both source archives byte-for-byte. Inspect every source and archive member, including package metadata and license. The wheel contains only the package, typing marker, distribution metadata and MIT license. The source archive contains the exported product inputs and generated package metadata. Runtime/development dependencies are not bundled. The independent release test in `tests/test_package.py` guards the exact inventories; do not infer safety merely from filenames or an automated pattern scan.

Record hashes for the exact files being considered:

```sh
(cd "$RELEASE_DIR/dist-a" && shasum -a 256 conric-0.1.0-py3-none-any.whl conric-0.1.0.tar.gz > SHA256SUMS)
```

Extract the inspected source archive into a new scratch directory, build its wheel with the same epoch, and compare complete wheel bytes to the direct wheel. Reject absolute/traversing/link archive members before extraction. Record the actual commands/results, file inventories, hashes, uv/Python/backend versions and epoch in a private receipt beside the artifacts. Preserve the candidate directory for operator inspection. The repository's release test executes these checks on disposable synthetic inputs; those temporary test artifacts are separate from the retained release candidate.

## Isolated installation

Export runtime requirements with hashes from the clean source:

```sh
uv export --project "$RELEASE_DIR/source-a" --locked --no-dev --no-emit-project --output-file "$RELEASE_DIR/runtime-requirements.txt"
```

Create the environment outside both source trees:

```sh
uv venv --managed-python --python 3.11 "$RELEASE_DIR/installed"
```

Install the hash-bound dependencies separately from the exact inspected local wheel:

```sh
uv pip install --python "$RELEASE_DIR/installed/bin/python" --require-hashes -r "$RELEASE_DIR/runtime-requirements.txt"
```

```sh
uv pip install --python "$RELEASE_DIR/installed/bin/python" --no-deps "$RELEASE_DIR/dist-a/conric-0.1.0-py3-none-any.whl"
```

Run the synthetic example outside the source directories:

```sh
(cd "$RELEASE_DIR" && ./installed/bin/python -I ./source-a/examples/composition.py)
```

Expect selected provider `chosen`, model `large`, a redacted credential reference and primary/fallback cloud refusals under the independent local-only constraint. The test additionally checks literal version 0.1.0 and installed import provenance outside both original and exported trees. No network/model service is invoked by the example. Dependency provisioning may require ordinary existing package access; it grants no new credentials or publisher authority.

## Separate publication and adoption

Review the exact exported contents, notices, retained artifacts, SHA256SUMS and private receipt before publication. Keep the complete private repository and history separately retained. If the operator authorizes a fresh public repository later, initialize it from the approved clean snapshot rather than copying `.git` or pushing private history. That operation, any tag, visibility change or upload is outside this procedure. Existing Python release conventions use a wheel and matching source archive attached to a versioned GitHub release; package-registry publication is a separate decision.

Publish the dependency's approved source/artifacts before separately owned downstream packages replace private source references with the exact public revision or artifact. Rebuild and qualify those packages after that reference changes. Publication does not deploy a consumer, qualify another host, or settle outstanding human demonstrations.

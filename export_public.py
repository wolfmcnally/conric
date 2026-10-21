"""Export the exact standalone source surface; never publish or alter the source."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

# This is the sole production selector. Tests independently guard the release surface.
FILES = (
    ".gitignore",
    ".python-version",
    "CHANGELOG.md",
    "LICENSE",
    "PROVENANCE.md",
    "README.md",
    "RELEASE.md",
    "conric/__init__.py",
    "conric/config.py",
    "conric/py.typed",
    "examples/composition.py",
    "export_public.py",
    "pyproject.toml",
    "tests/test_config.py",
    "tests/test_package.py",
    "uv.lock",
)


def export(destination: Path) -> None:
    """Copy validated regular inputs byte-for-byte into a new outside directory."""
    source = Path(__file__).resolve().parent
    target = destination.parent.resolve(strict=True) / destination.name
    if target.exists() or target.is_symlink():
        raise ValueError("destination_exists")
    if target.is_relative_to(source):
        raise ValueError("destination_inside_source")
    for name in FILES:
        item = source / name
        relative = Path(name)
        for component in (relative, *relative.parents):
            if component != Path(".") and (source / component).is_symlink():
                raise ValueError(f"symlink_input: {name}")
        if not item.is_file():
            raise ValueError(f"missing_regular_input: {name}")
    target.mkdir()
    for name in FILES:
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
        output.chmod(0o644)
    print(f"Exported {len(FILES)} files to {target}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    try:
        export(arguments.destination)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"EXPORT ERROR {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

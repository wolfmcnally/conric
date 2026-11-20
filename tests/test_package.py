"""Installed-package readiness, separate from future configuration acceptance."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

# Independent synthetic composition contract shared by both installed boundaries.
EXPECTED_COMPOSITION = {
    "engine": {
        "provider": "chosen",
        "model": "large",
        "endpoint": "https://example.invalid/api",
        "egress": "cloud",
    },
    "reader": {
        "max_pages": 12,
        "vision": {
            "provider": "local-engine",
            "model": "vision-small",
            "endpoint": "http://localhost:9000",
            "egress": "local",
        },
    },
    "model_source": ["application.yaml", 3, 10],
    "credential": "<redacted>",
    "local_only": ["validation", "cloud_forbidden", ["engine", "egress"]],
    "fallback_local_only": ["validation", "cloud_forbidden", ["fallback", "egress"]],
    "invalid": ["validation", "expected_positive_integer", ["reader", "max_pages"]],
}


def test_installed_package_is_importable_outside_checkout(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import conric; from importlib.metadata import version; "
            "assert version('conric') == conric.__version__",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_wheel_dependency_typing_and_composition_outside_checkout(tmp_path):
    """One offline build/install; assert the installed artifact's actual caller behavior."""
    project = Path(__file__).resolve().parents[1]
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("wheel qualification requires the repository bootstrap manager uv")

    def run(*argv, cwd=tmp_path):
        result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            raise RuntimeError(result.stdout + result.stderr)
        return result

    wheelhouse = tmp_path / "wheels"
    run(uv, "build", "--offline", "--wheel", str(project), "--out-dir", str(wheelhouse))
    (wheel,) = wheelhouse.glob("*.whl")
    constraints = tmp_path / "runtime.txt"
    run(
        uv,
        "export",
        "--offline",
        "--project",
        str(project),
        "--locked",
        "--no-dev",
        "--no-emit-project",
        "--no-hashes",
        "--output-file",
        str(constraints),
    )
    environment = tmp_path / "installed"
    run(uv, "venv", "--offline", "--python", sys._base_executable, str(environment))
    python = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    run(
        uv,
        "pip",
        "install",
        "--offline",
        "--python",
        str(python),
        "--constraints",
        str(constraints),
        str(wheel),
    )
    probe = run(
        str(python),
        "-I",
        "-c",
        "import conric, json; from pathlib import Path; "
        "from importlib.metadata import requires; from importlib.resources import files; "
        "print(json.dumps({'outside': not Path(conric.__file__).resolve().is_relative_to("
        + repr(str(project))
        + "), 'typed': files('conric').joinpath('py.typed').is_file(), "
        "'runtime': any(r.lower().startswith('pyyaml') for r in requires('conric'))}))",
    )
    example = tmp_path / "composition.py"
    shutil.copyfile(project / "examples/composition.py", example)
    outcome = json.loads(run(str(python), "-I", str(example)).stdout)
    caller = tmp_path / "caller.py"
    valid = (
        "from conric import Config, Value\n"
        "def leaf(value: Value) -> int:\n    return 1\n"
        "def caller(config: Config) -> int:\n    return config.validate(leaf)\n"
    )
    caller.write_text(valid, encoding="utf-8")
    checker = [
        sys.executable,
        "-m",
        "mypy",
        "--strict",
        "--no-incremental",
        "--python-executable",
        str(python),
        "--cache-dir",
        str(tmp_path / "mypy"),
        str(caller),
    ]
    good = subprocess.run(checker, cwd=tmp_path, capture_output=True, text=True, timeout=120)
    caller.write_text(
        valid.replace("caller(config: Config) -> int", "caller(config: Config) -> str")
    )
    bad = subprocess.run(checker, cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert (
        json.loads(probe.stdout),
        outcome,
        good.returncode,
        bad.returncode,
        'Incompatible return value type (got "int", expected "str")' in bad.stdout,
    ) == (
        {"outside": True, "typed": True, "runtime": True},
        EXPECTED_COMPOSITION,
        0,
        1,
        True,
    ), "INSTALLED_CONTRACT\n" + good.stdout + good.stderr + bad.stdout + bad.stderr


# Independent release contract: do not derive this oracle from the exporter.
PUBLIC_FILES = {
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
}


def release_run(*argv, cwd, env=None):
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result


def release_source(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(
        Path(__file__).resolve().parents[1],
        source,
        ignore=shutil.ignore_patterns(
            ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "dist", ".kickoff"
        ),
    )
    return source


def source_bytes(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_public_export_is_an_exact_standalone_fixed_point(tmp_path):
    source = release_source(tmp_path)
    (source / "LOG.md").write_text("synthetic private operational record")
    (source / ".env").write_text("SYNTHETIC_NOT_A_CREDENTIAL=private")
    (source / "extra.py").write_text("excluded")
    before = source_bytes(source)
    alias = tmp_path / "source-alias"
    alias.symlink_to(source, target_is_directory=True)
    first, second = tmp_path / "first", tmp_path / "second"
    release_run(sys.executable, str(alias / "export_public.py"), str(first), cwd=tmp_path)
    release_run(sys.executable, str(first / "export_public.py"), str(second), cwd=tmp_path)
    actual = source_bytes(first)
    assert set(actual) == PUBLIC_FILES, "PUBLIC_SOURCE_INVENTORY"
    assert actual == source_bytes(second), "PUBLIC_EXPORT_FIXED_POINT"
    assert all(actual[name] == (source / name).read_bytes() for name in actual), "EXPORT_BYTES"
    assert source_bytes(source) == before, "SOURCE_PRESERVED"


def test_public_export_refuses_unsafe_inputs_without_output(tmp_path):
    # Four distinct guards, each attempted on a fresh scratch source.
    for case in ("missing", "file_link", "parent_link", "inside"):
        case_root = tmp_path / case
        case_root.mkdir()
        source = release_source(case_root)
        destination = case_root / "output"
        if case == "missing":
            (source / "LICENSE").unlink()
            expected = "missing_regular_input"
        elif case == "file_link":
            (source / "LICENSE").unlink()
            (source / "LICENSE").symlink_to(source / "README.md")
            expected = "symlink_input"
        elif case == "parent_link":
            (source / "conric").rename(case_root / "outside")
            (source / "conric").symlink_to(case_root / "outside", target_is_directory=True)
            expected = "symlink_input"
        else:
            alias = case_root / "alias"
            alias.symlink_to(source, target_is_directory=True)
            destination = alias / "nested"
            expected = "destination_inside_source"
        result = subprocess.run(
            [sys.executable, str(source / "export_public.py"), str(destination)],
            cwd=case_root,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert (result.returncode, expected in result.stderr, destination.exists()) == (
            1,
            True,
            False,
        ), (
            "EXPORT_REFUSAL",
            case,
            result.stdout,
            result.stderr,
        )
    source = release_source(tmp_path)
    existing = tmp_path / "existing"
    existing.mkdir()
    (existing / "keep").write_text("preserve")
    result = subprocess.run(
        [sys.executable, str(source / "export_public.py"), str(existing)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert (result.returncode, "destination_exists" in result.stderr, source_bytes(existing)) == (
        1,
        True,
        {"keep": b"preserve"},
    ), "EXISTING_DESTINATION_PRESERVED"


def test_clean_snapshot_artifacts_license_rebuild_and_install(tmp_path):
    import email.parser
    import os
    import tarfile
    import zipfile

    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("release qualification requires uv")
    original = Path(__file__).resolve().parents[1]
    first, second = tmp_path / "first", tmp_path / "second"
    release_run(sys.executable, str(original / "export_public.py"), str(first), cwd=tmp_path)
    release_run(sys.executable, str(first / "export_public.py"), str(second), cwd=tmp_path)
    environment = dict(os.environ, SOURCE_DATE_EPOCH="1609459200")
    for source, output in ((first, tmp_path / "dist-a"), (second, tmp_path / "dist-b")):
        release_run(
            uv,
            "build",
            "--offline",
            str(source),
            "--out-dir",
            str(output),
            cwd=tmp_path,
            env=environment,
        )
    artifacts = ("conric-0.1.0-py3-none-any.whl", "conric-0.1.0.tar.gz")
    assert all(
        (tmp_path / "dist-a" / n).read_bytes() == (tmp_path / "dist-b" / n).read_bytes()
        for n in artifacts
    ), "REPRODUCIBLE_ARTIFACTS"
    wheel = tmp_path / "dist-a" / artifacts[0]
    with zipfile.ZipFile(wheel) as archive:
        expected = {"conric/__init__.py", "conric/config.py", "conric/py.typed"} | {
            "conric-0.1.0.dist-info/" + n
            for n in ("METADATA", "WHEEL", "RECORD", "licenses/LICENSE")
        }
        assert set(archive.namelist()) == expected, "WHEEL_INVENTORY"
        metadata = email.parser.BytesParser().parsebytes(
            archive.read("conric-0.1.0.dist-info/METADATA")
        )
        assert (
            metadata["Name"],
            metadata["Version"],
            metadata["License-Expression"],
            metadata.get_all("License-File"),
        ) == (
            "conric",
            "0.1.0",
            "MIT",
            ["LICENSE"],
        ), "MIT_METADATA"
        assert (
            archive.read("conric-0.1.0.dist-info/licenses/LICENSE")
            == (first / "LICENSE").read_bytes()
        ), "WHEEL_LICENSE"
    extracted = tmp_path / "extracted"
    with tarfile.open(tmp_path / "dist-a" / artifacts[1]) as archive:
        members = archive.getmembers()
        assert {m.name.removeprefix("conric-0.1.0/") for m in members} == PUBLIC_FILES | {
            "PKG-INFO"
        }, "SDIST_INVENTORY"
        assert all(
            m.isfile() and not Path(m.name).is_absolute() and ".." not in Path(m.name).parts
            for m in members
        ), "SAFE_SDIST_MEMBERS"
        archive.extractall(extracted, filter="data")
    release_run(
        uv,
        "build",
        "--offline",
        "--wheel",
        str(extracted / "conric-0.1.0"),
        "--out-dir",
        str(tmp_path / "rebuilt"),
        cwd=tmp_path,
        env=environment,
    )
    assert wheel.read_bytes() == (tmp_path / "rebuilt" / artifacts[0]).read_bytes(), (
        "SDIST_WHEEL_REBUILD"
    )
    requirements = tmp_path / "requirements.txt"
    release_run(
        uv,
        "export",
        "--offline",
        "--project",
        str(first),
        "--locked",
        "--no-dev",
        "--no-emit-project",
        "--output-file",
        str(requirements),
        cwd=tmp_path,
    )
    installed = tmp_path / "installed"
    release_run(
        uv, "venv", "--offline", "--python", sys._base_executable, str(installed), cwd=tmp_path
    )
    python = installed / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    release_run(
        uv,
        "pip",
        "install",
        "--offline",
        "--python",
        str(python),
        "--require-hashes",
        "-r",
        str(requirements),
        cwd=tmp_path,
    )
    release_run(
        uv,
        "pip",
        "install",
        "--offline",
        "--python",
        str(python),
        "--no-deps",
        str(wheel),
        cwd=tmp_path,
    )
    release_run(
        str(python),
        "-I",
        "-c",
        "import conric; from pathlib import Path; from importlib.metadata import version; "
        + "assert version('conric') == '0.1.0', 'INSTALLED_VERSION'; "
        + "assert all(not Path(conric.__file__).resolve().is_relative_to(Path(p)) for p in "
        + repr([str(original), str(first), str(second)])
        + "), 'INSTALLED_PROVENANCE'",
        cwd=tmp_path,
    )
    outcome = json.loads(
        release_run(str(python), "-I", str(first / "examples/composition.py"), cwd=tmp_path).stdout
    )
    assert outcome == EXPECTED_COMPOSITION, "SNAPSHOT_EXAMPLE"

"""Public contracts with fixed local inputs and independently stated outcomes."""

import os
import socket
import traceback

import pytest
import yaml

from conric import ConfigError, SchemaError, SecretRef, compose, load


def write(directory, name, text):
    file = directory / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return file


def failure(operation):
    try:
        operation()
    except ConfigError as exc:
        return exc
    pytest.fail("configuration unexpectedly accepted")


def location(config, path):
    source = config.source(path)
    return (source.file.name, source.line) if source is not None else None


def test_ordered_merge_and_winning_provenance(tmp_path):
    base = write(tmp_path, "base.yaml", "x:\n  keep: 1\n  change: 2\nitems: [old]\nnullify: 1\n")
    overlay = write(
        tmp_path, "overlay.yaml", "---\nx:\n  change: 3\nitems: [new, tail]\nnullify: null\n"
    )
    config = load([base, overlay])
    actual = (
        config.data,
        [
            location(config, p)
            for p in [("x", "keep"), ("x", "change"), ("items", 1), ("nullify",), ("x",), ()]
        ],
        config.source(("items", 2)),
    )
    assert actual == (
        {"x": {"keep": 1, "change": 3}, "items": ["new", "tail"], "nullify": None},
        [
            ("base.yaml", 2),
            ("overlay.yaml", 3),
            ("overlay.yaml", 4),
            ("overlay.yaml", 5),
            ("overlay.yaml", 3),
            ("overlay.yaml", 1),
        ],
        None,
    ), "MERGE_PROVENANCE"


def test_replaced_subtrees_and_empty_container_provenance(tmp_path):
    first = write(tmp_path, "first.yaml", "x: {gone: 3}\nempty: {old: 1}\nlist: [one, two]\n")
    last = write(tmp_path, "last.yaml", "x: []\nempty: {}\nlist: []\n")
    config = load([first, last])
    assert (
        config.data,
        config.source(("x", "gone")),
        config.source(("list", 0)),
        [
            (config.source((key,)).file.name, config.source((key,)).line)
            for key in ("x", "empty", "list")
        ],
    ) == (
        {"x": [], "empty": {"old": 1}, "list": []},
        None,
        None,
        [("last.yaml", 1), ("last.yaml", 2), ("last.yaml", 3)],
    ), "REPLACED_PROVENANCE"


def test_repeated_execution_and_detached_data(tmp_path):
    first = write(tmp_path, "first.yaml", "a: {x: 1}\nb: [2]\n")
    last = write(tmp_path, "last.yaml", "a: {y: 3}\n")
    left, right = load([first]), load([last])
    snapshots = []
    for _ in range(2):
        for config in (load([first, last]), compose(left, right)):
            detached = config.data
            detached["a"]["x"] = 99
            detached["b"].append(9)
            snapshots.append(
                (
                    config.data,
                    list(config.data),
                    list(config.data["a"]),
                    config.source(("a", "x")).line,
                )
            )
    expected = ({"a": {"x": 1, "y": 3}, "b": [2]}, ["a", "b"], ["x", "y"], 1)
    assert (snapshots, left.data, right.data) == (
        [expected] * 4,
        {"a": {"x": 1}, "b": [2]},
        {"a": {"y": 3}},
    ), "DETERMINISTIC_DETACHED"


@pytest.mark.parametrize(
    "scalar, expected",
    [
        ("true", True),
        ("false", False),
        ("null", None),
        ("-12", -12),
        ("0", 0),
        ("1.5", 1.5),
        ("1e2", 100.0),
        ("-0.0", -0.0),
        ("yes", "yes"),
        ("on", "on"),
        ("2026-10-20", "2026-10-20"),
        ("True", "True"),
        ("NULL", "NULL"),
        ("~", "~"),
        ("007", "007"),
        ("+1", "+1"),
        ("1_000", "1_000"),
        ("0x10", "0x10"),
        (".inf", ".inf"),
        (".nan", ".nan"),
        ('"true"', "true"),
        ("", ""),
        ('!!str "12"', "12"),
        ("!!int 12", 12),
        ("!!float 2", 2.0),
        ("!!bool true", True),
    ],
)
def test_scalar_subset(tmp_path, scalar, expected):
    config = load([write(tmp_path, "value.yaml", f"x: {scalar}\n")])
    actual = config.data["x"]
    assert (type(actual), actual) == (type(expected), expected), "SCALAR_SUBSET"


_REJECTION_CASES = [
    ("x: [\n", "yaml", (), (3, 1)),
    ("", "not_mapping", (), (1, 1)),
    ("[one]\n", "not_mapping", (), (1, 1)),
    ("x: 1\n---\nx: 2\n", "yaml", (), (3, 1)),
    ("x: 1\nx: 2\n", "duplicate_key", (), (3, 1)),
    ("1: value\n", "invalid_scalar", (), (2, 1)),
    ("true: value\n", "invalid_scalar", (), (2, 1)),
    ("? [x]\n: value\n", "invalid_scalar", (), (2, 3)),
    ("x: &ref 1\n", "alias", (), (2, 4)),
    ("x: *unknown\n", "alias", (), (2, 4)),
    ("<<: {}\n", "merge_key", (), (2, 1)),
    ("x: !unknown value\n", "unsupported_tag", ("x",), (2, 4)),
    (
        "x: !!python/object/apply:os.system ['should-never-run']\n",
        "unsupported_tag",
        ("x",),
        (2, 4),
    ),
    ("x: !!set {a: null}\n", "unsupported_tag", ("x",), (2, 4)),
    ("x: !!timestamp 2026-10-20\n", "unsupported_tag", ("x",), (2, 4)),
    ("x: !!int 0x10\n", "invalid_scalar", ("x",), (2, 4)),
    ("x: !!bool yes\n", "invalid_scalar", ("x",), (2, 4)),
    ('x: !!null ""\n', "invalid_scalar", ("x",), (2, 4)),
    ("x: 1e400\n", "non_finite", ("x",), (2, 4)),
    ("x: !!float .inf\n", "non_finite", ("x",), (2, 4)),
    ("x: !env BAD-NAME\n", "invalid_scalar", ("x",), (2, 4)),
    ("include: nope\n", "include_invalid", ("include",), (2, 10)),
    ("include: [null]\n", "include_invalid", ("include", 0), (2, 11)),
    ("include: ['']\n", "include_invalid", ("include", 0), (2, 11)),
    ("include: [/outside.yaml]\n", "include_invalid", ("include", 0), (2, 11)),
]


@pytest.mark.parametrize(
    "text, code, path", [(text, code, path) for text, code, path, _point in _REJECTION_CASES]
)
def test_yaml_rejections(tmp_path, text, code, path):
    point = next(point for sample, _code, _path, point in _REJECTION_CASES if sample == text)
    file = write(tmp_path, "bad.yaml", "# preceding comment\n" + text)
    observations = []
    for _ in range(2):
        exc = failure(lambda: load([file]))
        observations.append(
            (exc.code, exc.path, exc.source.file, exc.source.line, exc.source.column)
        )
    assert observations == [(code, path, file.resolve(), *point)] * 2, "YAML_REJECTION"


def test_include_diamond_and_resolved_root(tmp_path):
    write(tmp_path, "common.yaml", "value: common\nretain: 1\n")
    write(tmp_path, "left.yaml", "include: [common.yaml]\nvalue: left\n")
    write(tmp_path, "right.yaml", "include: [common.yaml]\nright: true\n")
    file = write(tmp_path, "app.yaml", "include: [left.yaml, right.yaml]\nempty: {}\n")
    link = tmp_path / "alias"
    link.symlink_to(tmp_path, target_is_directory=True)
    config = load([link / file.name], root=link)
    assert (
        config.data,
        config.source(("value",)).file,
        config.source(("include",)),
        config.source(("include", 0)),
        config.source().file,
    ) == (
        {"value": "common", "retain": 1, "right": True, "empty": {}},
        (tmp_path / "common.yaml").resolve(),
        None,
        None,
        file.resolve(),
    ), "INCLUDE_DIAMOND"


@pytest.mark.parametrize(
    "scenario, code",
    [
        ("missing", "io"),
        ("directory", "io"),
        ("cycle", "include_cycle"),
        ("escape", "include_escape"),
        ("symlink_escape", "include_escape"),
        ("visits", "too_many_files"),
        ("utf8", "invalid_utf8"),
        ("file_bytes", "too_large"),
        ("total_bytes", "too_large"),
        ("depth", "too_deep"),
        ("extreme_depth", "too_deep"),
    ],
)
def test_include_and_input_limits(tmp_path, scenario, code):
    inside = tmp_path / "inside"
    inside.mkdir()
    file = write(inside, "app.yaml", "x: 1\n")
    expected = (file.resolve(), 1, 1)
    if scenario == "missing":
        file.write_text("# preface\ninclude: [absent.yaml]\n")
        expected = (file.resolve(), 2, 11)
    elif scenario == "directory":
        file.write_text("# preface\ninclude: [.]\n")
        expected = (file.resolve(), 2, 11)
    elif scenario == "cycle":
        file.write_text("# preface\ninclude: [app.yaml]\n")
        expected = (file.resolve(), 2, 11)
    elif scenario in ("escape", "symlink_escape"):
        write(tmp_path, "outside.yaml", "x: outside\n")
        name = "../outside.yaml"
        if scenario == "symlink_escape":
            (inside / "link.yaml").symlink_to(tmp_path / "outside.yaml")
            name = "link.yaml"
        file.write_text(f"# preface\ninclude: [{name}]\n")
        expected = (file.resolve(), 2, 11)
    elif scenario == "visits":
        write(inside, "base.yaml", "x: 1\n")
        file.write_text("include:\n" + "  - base.yaml\n" * 63)
        assert load([file]).data == {"x": 1}, "VISIT_BOUNDARY"
        file.write_text("include:\n" + "  - base.yaml\n" * 64)
        expected = (file.resolve(), 65, 5)
    elif scenario == "utf8":
        file.write_bytes(b"x: \xff\n")
    elif scenario == "file_bytes":
        file.write_bytes(b"#" * (1024 * 1024 + 1))
    elif scenario == "total_bytes":
        write(inside, "base.yaml", "#" * (1024 * 1024 - 10) + "\nx: 1\n")
        file.write_text("include: [" + ", ".join(["base.yaml"] * 9) + "]\n")
        expected = (file.resolve(), 1, 88)
    else:
        if scenario == "depth":
            file.write_text("x: " + "[" * 63 + "0" + "]" * 63)
            assert "x" in load([file]).data, "DEPTH_BOUNDARY"
        depth = 64 if scenario == "depth" else 4000
        file.write_text("x: " + "[" * depth + "0" + "]" * depth)
        expected = (file.resolve(), 1, 67)
    exc = failure(lambda: load([file]))
    source = exc.source
    actual = (source.file, source.line, source.column) if source else None
    assert (exc.code, actual) == (code, expected), "INPUT_LIMIT"


def test_explicit_files_and_invalid_api_inputs(tmp_path):
    first = write(tmp_path, "a/base.yaml", "x: 1\n")
    last = write(tmp_path, "b/override.yaml", "x: 2\n")
    root_error = failure(lambda: load([first, last]))
    invalid = [
        failure(action).code
        for action in (
            lambda: load([]),
            lambda: load("wrong"),
            lambda: compose({}),
            lambda: load([first], root=tmp_path / "missing"),
        )
    ]
    assert (root_error.code, load([first, last], root=tmp_path).data, invalid, compose().data) == (
        "include_escape",
        {"x": 2},
        ["input", "input", "input", "root"],
        {},
    ), "EXPLICIT_INPUTS"


def test_leaf_schema_reuse_and_error_location(tmp_path):
    file = write(tmp_path, "app.yaml", "a:\n  count: 2\nb:\n  count: false\n")
    config = load([file])

    def leaf(value):
        if not isinstance(value, dict) or type(value.get("count")) is not int:
            raise SchemaError("expected_integer", path=("count",))
        return value["count"] * 2

    rejected = failure(lambda: config.validate(leaf, path=("b",)))
    missing = failure(lambda: config.validate(leaf, path=("a", "absent")))
    assert (
        config.validate(leaf, path=("a",)),
        rejected.code,
        rejected.reason,
        rejected.path,
        rejected.source.line,
        rejected.source.column,
        missing.code,
        missing.source.line,
    ) == (
        4,
        "validation",
        "expected_integer",
        ("b", "count"),
        4,
        10,
        "missing_path",
        2,
    ), "LEAF_SCHEMA"


def test_redaction_and_callback_diagnostics(tmp_path):
    sentinel = "SYNTHETIC_PRIVATE_VALUE_12345"
    file = write(tmp_path, "ref.yaml", "credential: !env EXAMPLE_TOKEN\nplain: EXAMPLE_TOKEN\n")
    config = load([file])

    def reject(_value):
        raise ValueError(sentinel)

    exc = failure(lambda: config.validate(reject))
    text = "".join(traceback.format_exception(exc))
    bad = write(tmp_path, "bad.yaml", "x: [" + sentinel)
    parser = failure(lambda: load([bad]))
    parser_text = "".join(traceback.format_exception(parser))
    assert (
        config.redacted(),
        repr(config.data["credential"]),
        exc.code,
        sentinel in str(exc) + repr(exc) + text + parser_text,
        isinstance(config.data["credential"], SecretRef),
    ) == (
        {"credential": "<redacted>", "plain": "EXAMPLE_TOKEN"},
        "SecretRef(<redacted>)",
        "validation",
        False,
        True,
    ), "SAFE_DIAGNOSTICS"


def test_loading_has_no_environment_or_network_access(tmp_path, monkeypatch):
    file = write(tmp_path, "config.yaml", "token: !env EXAMPLE_TOKEN\nflag: yes\n")

    class ForbiddenEnvironment(dict):
        def get(self, *args):
            raise AssertionError("ambient environment read")

        def __getitem__(self, key):
            raise AssertionError("ambient environment read")

    def forbidden_network(*args, **kwargs):
        raise AssertionError("network attempted")

    with monkeypatch.context() as patch:
        patch.setattr(os, "environ", ForbiddenEnvironment())
        patch.setattr(socket, "socket", forbidden_network)
        config = load([file])
    assert (config.redacted(), yaml.safe_load("yes")) == (
        {"token": "<redacted>", "flag": "yes"},
        True,
    ), "NO_HIDDEN_IO"

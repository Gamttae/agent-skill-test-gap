"""Tests for test-gap: AST collection, name-reference coverage, ranking."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from test_gap import audit, collect_source, collect_test_names, is_covered  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def write(tmp_path, name, content):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def make_project(tmp_path, src_text, test_text):
    src = tmp_path / "src"
    tests = tmp_path / "tests"
    write(tmp_path, "src/mod.py", src_text)
    write(tmp_path, "tests/test_mod.py", test_text)
    return src, tests


def test_collects_functions_and_methods(tmp_path):
    src, _ = make_project(
        tmp_path,
        "def top():\n    pass\n\nclass C:\n    def method(self):\n        pass\n",
        "",
    )
    defs = collect_source(src)
    assert sorted(d["qualified"] for d in defs) == ["C.method", "top"]


def test_collects_async_and_nested(tmp_path):
    src, _ = make_project(
        tmp_path,
        "async def fetch():\n    pass\n\ndef outer():\n    def inner():\n        pass\n",
        "",
    )
    defs = collect_source(src)
    assert "fetch" in [d["name"] for d in defs]
    assert "outer.inner" in [d["qualified"] for d in defs]


def test_branch_count_counts_ifs_and_loops(tmp_path):
    src, _ = make_project(
        tmp_path,
        "def f(x):\n    if x:\n        return 1\n    for i in range(3):\n        print(i)\n    return 0\n",
        "",
    )
    defs = collect_source(src)
    assert defs[0]["branches"] == 2


def test_syntax_error_file_is_skipped(tmp_path):
    write(tmp_path, "src/broken.py", "def broken(:\n")
    write(tmp_path, "src/ok.py", "def ok():\n    pass\n")
    defs = collect_source(tmp_path / "src")
    assert [d["name"] for d in defs] == ["ok"]


def test_direct_name_reference_covers(tmp_path):
    _, tests = make_project(tmp_path, "def foo():\n    pass\n", "from mod import foo\n\ndef test_x():\n    foo()\n")
    names = collect_test_names(tests)
    assert "foo" in names


def test_attribute_reference_covers(tmp_path):
    _, tests = make_project(tmp_path, "", "def test_x():\n    obj.render()\n")
    assert "render" in collect_test_names(tests)


def test_test_function_name_covers(tmp_path):
    _, tests = make_project(tmp_path, "", "def test_render_html():\n    pass\n")
    assert "render_html" in collect_test_names(tests)


def test_class_reference_does_not_cover_methods(tmp_path):
    src, tests = make_project(
        tmp_path,
        "class C:\n    def method(self):\n        pass\n",
        "def test_x():\n    c = C()\n",
    )
    report = audit(src, tests)
    assert report["gaps"] == 1
    assert report["gap_list"][0]["qualified"] == "C.method"


def test_private_names_excluded_by_default(tmp_path):
    src, tests = make_project(
        tmp_path, "def _helper():\n    pass\n\ndef public():\n    pass\n", ""
    )
    assert audit(src, tests)["total"] == 1
    assert audit(src, tests, include_private=True)["total"] == 2


def test_gaps_ranked_public_then_branched(tmp_path):
    src, tests = make_project(
        tmp_path,
        "class C:\n    def deep(self):\n        if True:\n            if True:\n                pass\n\ndef plain():\n    pass\n",
        "",
    )
    report = audit(src, tests)
    assert [g["qualified"] for g in report["gap_list"]] == ["plain", "C.deep"]


def test_no_gaps_exits_zero(tmp_path):
    src, tests = make_project(
        tmp_path, "def foo():\n    pass\n", "def test_foo():\n    foo()\n"
    )
    report = audit(src, tests)
    assert report["gaps"] == 0
    assert report["covered"] == 1


def test_cli_text_output(tmp_path):
    src, tests = make_project(
        tmp_path, "def foo():\n    pass\n", "def test_other():\n    pass\n"
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "test_gap.py"), "--src", str(src), "--tests", str(tests)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "foo" in result.stdout
    assert "0/1 covered, 1 gap(s)" in result.stdout


def test_cli_json_output(tmp_path):
    src, tests = make_project(
        tmp_path, "def foo():\n    pass\n", "def test_foo():\n    foo()\n"
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "test_gap.py"), "--src", str(src), "--tests", str(tests), "--format", "json"],
        capture_output=True,
        text=True,
    )
    report = json.loads(result.stdout)
    assert report["gaps"] == 0
    assert result.returncode == 0


def test_cli_clean_repo_exits_zero(tmp_path):
    src, tests = make_project(
        tmp_path, "def foo():\n    pass\n", "def test_foo():\n    foo()\n"
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "test_gap.py"), "--src", str(src), "--tests", str(tests)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0


def test_cli_missing_dir_exits_one(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "test_gap.py"), "--src", str(tmp_path / "nope"), "--tests", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1


def test_is_covered_by_name_only():
    assert is_covered({"name": "foo"}, {"foo", "bar"}) is True
    assert is_covered({"name": "foo"}, {"bar"}) is False


def test_iter_definitions_direct(tmp_path):
    import ast

    from test_gap import iter_definitions

    tree = ast.parse("def outer():\n    def inner():\n        pass\n")
    defs = iter_definitions(tree)
    assert [d["qualified"] for d in defs] == ["outer", "outer.inner"]


def test_main_exits_zero_in_process(tmp_path, capsys):
    from test_gap import main

    src, tests = make_project(
        tmp_path, "def foo():\n    pass\n", "def test_foo():\n    foo()\n"
    )
    assert main(["--src", str(src), "--tests", str(tests)]) == 0
    assert "1/1 covered, 0 gap(s)" in capsys.readouterr().out

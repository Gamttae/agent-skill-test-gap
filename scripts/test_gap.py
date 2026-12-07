"""Find the code your tests never touch.

Parses the source with `ast`, lists every function and method, then reads
the test files and marks a definition covered when a test references its
name -- directly, as an attribute, or inside a `test_<name>` test
function. Anything left is a gap, ranked public-first and by branch
count, so the riskiest untested code comes first.

This is a gap finder, not a coverage tool: it cannot see indirect
coverage (a function called only through another function), dynamic
dispatch, or code exercised by an integration test that never names it.
Treat every gap as "check this", not as "this is broken".

Exit codes: 0 = no gaps, 2 = gaps found, 1 = usage error.
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

BRANCH_NODES = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.BoolOp)


def iter_definitions(tree: ast.AST) -> list[dict]:
    """Collect function/method definitions with location and branches."""
    found: list[dict] = []

    def visit(node: ast.AST, owner: str | None = None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                branches = sum(
                    isinstance(n, BRANCH_NODES) for n in ast.walk(child)
                )
                found.append(
                    {
                        "name": child.name,
                        "qualified": f"{owner}.{child.name}" if owner else child.name,
                        "line": child.lineno,
                        "branches": branches,
                        "kind": "method" if owner else "function",
                    }
                )
                visit(child, owner=child.name)
            elif isinstance(child, ast.ClassDef):
                visit(child, owner=child.name)
            else:
                visit(child, owner=owner)

    visit(tree)
    return found


def collect_source(src: pathlib.Path) -> list[dict]:
    definitions: list[dict] = []
    for path in sorted(src.rglob("*.py")):
        if any(part in {".git", "__pycache__", ".venv", "venv"} for part in path.parts):
            continue
        try:
            tree = ast.parse(path.read_text(errors="ignore"))
        except (SyntaxError, OSError):
            continue
        for definition in iter_definitions(tree):
            definitions.append({**definition, "file": str(path)})
    return definitions


def collect_test_names(tests: pathlib.Path) -> set[str]:
    """Every name a test file mentions: identifiers, attributes, test names."""
    names: set[str] = set()
    for path in sorted(tests.rglob("*.py")):
        if any(part in {".git", "__pycache__", ".venv", "venv"} for part in path.parts):
            continue
        try:
            tree = ast.parse(path.read_text(errors="ignore"))
        except (SyntaxError, OSError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                names.add(node.attr)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.add(node.name)
                if node.name.startswith("test_"):
                    names.add(node.name[5:])
    return names


def is_covered(definition: dict, test_names: set[str]) -> bool:
    # Covered only when the definition's own name appears in a test --
    # as an identifier, an attribute, or inside a test_<name> function.
    # A reference to the owning class alone does not cover its methods.
    return definition["name"] in test_names


def audit(src: pathlib.Path, tests: pathlib.Path, include_private: bool = False) -> dict:
    definitions = collect_source(src)
    if not include_private:
        definitions = [d for d in definitions if not d["name"].startswith("_")]
    test_names = collect_test_names(tests)
    gaps = [d for d in definitions if not is_covered(d, test_names)]
    covered = [d for d in definitions if is_covered(d, test_names)]
    # Public API first, then the most branched code -- the riskiest gaps.
    gaps.sort(key=lambda d: (d["kind"] != "function", -d["branches"], d["file"]))
    return {
        "total": len(definitions),
        "covered": len(covered),
        "gaps": len(gaps),
        "gap_list": gaps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="test-gap",
        description="List the functions and methods no test references.",
    )
    parser.add_argument("--src", default="src", help="source directory")
    parser.add_argument("--tests", default="tests", help="test directory")
    parser.add_argument(
        "--include-private", action="store_true", help="also audit _private names"
    )
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)

    src, tests = pathlib.Path(args.src), pathlib.Path(args.tests)
    if not src.is_dir():
        print(f"test-gap: not a directory: {args.src}", file=sys.stderr)
        return 1
    if not tests.is_dir():
        print(f"test-gap: not a directory: {args.tests}", file=sys.stderr)
        return 1
    report = audit(src, tests, include_private=args.include_private)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        for gap in report["gap_list"]:
            print(
                f"{gap['file']}:{gap['line']} {gap['qualified']} "
                f"({gap['kind']}, {gap['branches']} branches)"
            )
        print(
            f"{report['covered']}/{report['total']} covered, "
            f"{report['gaps']} gap(s)"
        )
    return 2 if report["gaps"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Validate documentation coverage against the public source surface.

Checks:
  * every public module with public definitions is referenced by an mkdocstrings
    directive (``::: module`` or ``::: module.Symbol``) somewhere under docs/;
  * every Python file under examples/ compiles;
  * every public module imports cleanly.

This does not replace ``mkdocs build --strict`` (which checks links and renders
docs); it guards the inventory so new modules cannot silently go undocumented.

Usage:
    python tools/check_docs.py
"""

from __future__ import annotations

import ast
import importlib
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DOCS = ROOT / "docs"
EXAMPLES = ROOT / "examples"
PACKAGE = "pyflayer"

SKIP_PARTS = {"_internal", "native", "__pycache__", "__main__"}


def module_name(path: Path) -> str:
    rel = path.relative_to(SRC).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def public_definitions(tree: ast.Module) -> list[str]:
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("_"):
                names.append(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and not target.id.startswith("_"):
                    names.append(target.id)
    return names


def collect_public_modules() -> dict[str, list[str]]:
    modules: dict[str, list[str]] = {}
    for path in sorted(SRC.rglob("*.py")):
        parts = set(path.relative_to(SRC).parts)
        if parts & SKIP_PARTS:
            continue
        name = module_name(path)
        if not name.startswith(PACKAGE):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        public = public_definitions(tree)
        if public:
            modules[name] = public
    return modules


def collect_directives() -> list[str]:
    found: list[str] = []
    for path in sorted(DOCS.rglob("*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("::: "):
                found.append(stripped[4:].split()[0])
    return found


def directive_modules(directives: list[str], modules: dict[str, list[str]]) -> set[str]:
    covered: set[str] = set()
    for directive in directives:
        for module in modules:
            if directive == module or directive.startswith(module + "."):
                covered.add(module)
    return covered


def check_examples() -> list[str]:
    errors: list[str] = []
    if not EXAMPLES.is_dir():
        return [f"missing examples directory: {EXAMPLES}"]
    for path in sorted(EXAMPLES.rglob("*.py")):
        try:
            py_compile.compile(str(path), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc.msg}")
    return errors


def check_imports(modules: dict[str, list[str]]) -> list[str]:
    errors: list[str] = []
    for name in modules:
        try:
            importlib.import_module(name)
        except Exception as exc:  # noqa: BLE001 - report every failure
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    return errors


def main() -> int:
    modules = collect_public_modules()
    directives = collect_directives()
    covered = directive_modules(directives, modules)
    missing = sorted(set(modules) - covered)

    problems: list[str] = []
    if missing:
        problems.append("Public modules with no mkdocstrings directive:")
        problems.extend(f"  - {name}" for name in missing)

    example_errors = check_examples()
    if example_errors:
        problems.append("Examples that do not compile:")
        problems.extend(f"  - {e}" for e in example_errors)

    import_errors = check_imports(modules)
    if import_errors:
        problems.append("Public modules that do not import:")
        problems.extend(f"  - {e}" for e in import_errors)

    print(f"public modules: {len(modules)}")
    print(f"doc directives: {len(directives)}")
    print(f"examples checked: {len(list(EXAMPLES.rglob('*.py')))}")

    if problems:
        print("\nFAILED")
        for line in problems:
            print(line)
        return 1

    print("\nOK: inventory, docs directives, examples and imports are consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Compatibilidad con Python 3.12, la versión de la imagen Docker de producción.

El desarrollo usa una versión más nueva, que evalúa las anotaciones de forma diferida. En Python 3.12 se
evalúan al definir cada método: si una clase define un método `list` y un método posterior anota
`-> list[Role]`, `list` es ese método y la API no arranca (pasó con UserService e InventoryPeriodService).
"""

import ast
import builtins
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
BUILTIN_TYPES = {name for name in dir(builtins) if isinstance(getattr(builtins, name), type)}


def _annotations(function: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.expr]:
    args = function.args
    every = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
    found = [a.annotation for a in every if a is not None and a.annotation is not None]
    return [*found, function.returns] if function.returns is not None else found


def _shadowed_annotations(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if any(isinstance(node, ast.ImportFrom) and node.module == "__future__" for node in tree.body):
        return []  # con anotaciones diferidas no se evalúan al definir la clase
    problems = []
    for cls in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        methods: set[str] = set()
        for item in cls.body:
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                for annotation in _annotations(item):
                    for name in (n.id for n in ast.walk(annotation) if isinstance(n, ast.Name)):
                        if name in methods:
                            problems.append(f"{path.relative_to(APP.parent)}:{item.lineno} {cls.name}.{item.name}")
                if item.name in BUILTIN_TYPES:
                    methods.add(item.name)
    return problems


def test_annotations_are_not_shadowed_by_methods_with_builtin_names():
    problems = [p for path in sorted(APP.rglob("*.py")) for p in _shadowed_annotations(path)]
    assert problems == [], (
        "Estas anotaciones usan un tipo con el mismo nombre que un método de la clase y fallan en Python 3.12 "
        "(agregue `from __future__ import annotations` al módulo): " + ", ".join(problems)
    )

from __future__ import annotations

import ast
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CodeSymbol:
    """A structural symbol discovered inside source code."""

    name: str
    kind: str
    line_start: int
    line_end: int | None = None
    parent: str | None = None


@dataclass(frozen=True, slots=True)
class SymbolResult:
    """Structural information extracted from one source file."""

    symbols: tuple[CodeSymbol, ...] = field(default_factory=tuple)
    imports: tuple[str, ...] = field(default_factory=tuple)


class PythonSymbolExtractor:
    """Extracts Python symbols and imports using the built-in AST."""

    @staticmethod
    def extract(source: str) -> SymbolResult:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return SymbolResult()

        symbols: list[CodeSymbol] = []
        imports: set[str] = set()

        class Visitor(ast.NodeVisitor):
            def __init__(self) -> None:
                self.parents: list[str] = []

            def visit_ClassDef(self, node: ast.ClassDef) -> None:
                symbols.append(
                    CodeSymbol(
                        name=node.name,
                        kind="class",
                        line_start=node.lineno,
                        line_end=getattr(node, "end_lineno", None),
                        parent=self._parent(),
                    )
                )

                self.parents.append(node.name)
                self.generic_visit(node)
                self.parents.pop()

            def visit_FunctionDef(
                self,
                node: ast.FunctionDef,
            ) -> None:
                self._add_function(node)
                self.parents.append(node.name)
                self.generic_visit(node)
                self.parents.pop()

            def visit_AsyncFunctionDef(
                self,
                node: ast.AsyncFunctionDef,
            ) -> None:
                self._add_function(node)
                self.parents.append(node.name)
                self.generic_visit(node)
                self.parents.pop()

            def visit_Import(self, node: ast.Import) -> None:
                for alias in node.names:
                    imports.add(alias.name)

            def visit_ImportFrom(
                self,
                node: ast.ImportFrom,
            ) -> None:
                prefix = "." * node.level
                module = node.module or ""

                imports.add(f"{prefix}{module}")

            def _add_function(
                self,
                node: ast.FunctionDef | ast.AsyncFunctionDef,
            ) -> None:
                symbols.append(
                    CodeSymbol(
                        name=node.name,
                        kind=(
                            "method"
                            if self.parents
                            else "function"
                        ),
                        line_start=node.lineno,
                        line_end=getattr(
                            node,
                            "end_lineno",
                            None,
                        ),
                        parent=self._parent(),
                    )
                )

            def _parent(self) -> str | None:
                if not self.parents:
                    return None

                return ".".join(self.parents)

        Visitor().visit(tree)

        return SymbolResult(
            symbols=tuple(symbols),
            imports=tuple(sorted(imports)),
        )


class SymbolExtractor:
    """Language-aware entry point for structural extraction."""

    @staticmethod
    def extract(
        source: str,
        language: str | None,
    ) -> SymbolResult:

        if language == "Python":
            return PythonSymbolExtractor.extract(source)

        return SymbolResult()
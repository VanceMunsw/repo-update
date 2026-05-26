from __future__ import annotations

import ast
from pathlib import Path

from doc_agent.core.models import ImportInfo, PythonFileScan, SourceSymbol
from doc_agent.scanning.file_tree import DEFAULT_IGNORED_DIRS


def scan_python_repo(repo_path: Path) -> list[PythonFileScan]:
    repo_path = repo_path.resolve()
    scans: list[PythonFileScan] = []

    for path in sorted(repo_path.rglob("*.py")):
        if any(part in DEFAULT_IGNORED_DIRS for part in path.parts):
            continue
        scans.append(scan_python_file(repo_path, path))

    return scans


def scan_python_file(repo_path: Path, path: Path) -> PythonFileScan:
    relative_path = path.relative_to(repo_path).as_posix()
    module_name = module_name_from_path(relative_path)

    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        return PythonFileScan(
            path=path,
            relative_path=relative_path,
            module_name=module_name,
            error=str(exc),
        )

    symbols = [
        SourceSymbol(
            name=module_name.split(".")[-1],
            qualified_name=module_name,
            kind="module",
            file=path,
            relative_path=relative_path,
            line_start=1,
            line_end=getattr(tree, "end_lineno", None),
            docstring=ast.get_docstring(tree),
        )
    ]
    imports = extract_imports(tree)
    explicit_all = extract_explicit_all(tree)
    re_exports = extract_re_exports(tree)

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            class_name = f"{module_name}.{node.name}"
            symbols.append(symbol_from_node(repo_path, path, relative_path, node, "class", class_name))
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qualified_name = f"{class_name}.{child.name}"
                    symbols.append(
                        symbol_from_node(repo_path, path, relative_path, child, "method", qualified_name)
                    )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qualified_name = f"{module_name}.{node.name}"
            symbols.append(
                symbol_from_node(repo_path, path, relative_path, node, "function", qualified_name)
            )

    return PythonFileScan(
        path=path,
        relative_path=relative_path,
        module_name=module_name,
        symbols=symbols,
        imports=imports,
        explicit_all=explicit_all,
        re_exports=re_exports,
    )


def module_name_from_path(relative_path: str) -> str:
    parts = Path(relative_path).with_suffix("").parts
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def extract_imports(tree: ast.AST) -> list[ImportInfo]:
    imports: list[ImportInfo] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(
                    ImportInfo(module=None, name=alias.name, alias=alias.asname, line=node.lineno)
                )
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imports.append(
                    ImportInfo(
                        module=node.module,
                        name=alias.name,
                        alias=alias.asname,
                        line=node.lineno,
                    )
                )
    return imports


def extract_explicit_all(tree: ast.AST) -> list[str]:
    names: list[str] = []
    body = tree.body if isinstance(tree, ast.Module) else []
    for node in body:
        target_names: list[str] = []
        value: ast.AST | None = None
        if isinstance(node, ast.Assign):
            target_names = [target.id for target in node.targets if isinstance(target, ast.Name)]
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_names = [node.target.id]
            value = node.value

        if "__all__" not in target_names or value is None:
            continue

        if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
            for item in value.elts:
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    names.append(item.value)
    return names


def extract_re_exports(tree: ast.AST) -> list[str]:
    exports: list[str] = []
    body = tree.body if isinstance(tree, ast.Module) else []
    for node in body:
        if not isinstance(node, ast.ImportFrom):
            continue
        for alias in node.names:
            public_name = alias.asname or alias.name
            if public_name != "*" and not public_name.startswith("_"):
                exports.append(public_name)
    return exports


def symbol_from_node(
    repo_path: Path,
    path: Path,
    relative_path: str,
    node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
    kind: str,
    qualified_name: str,
) -> SourceSymbol:
    _ = repo_path
    signature = None
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        signature = format_signature(node)

    return SourceSymbol(
        name=node.name,
        qualified_name=qualified_name,
        kind=kind,  # type: ignore[arg-type]
        file=path,
        relative_path=relative_path,
        line_start=node.lineno,
        line_end=getattr(node, "end_lineno", None),
        signature=signature,
        docstring=ast.get_docstring(node),
    )


def format_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args: list[str] = []
    positional = list(node.args.posonlyargs) + list(node.args.args)
    defaults = [None] * (len(positional) - len(node.args.defaults)) + list(node.args.defaults)

    for arg, default in zip(positional, defaults):
        text = arg.arg
        if default is not None:
            text += f"={ast.unparse(default)}"
        args.append(text)

    if node.args.vararg:
        args.append(f"*{node.args.vararg.arg}")
    elif node.args.kwonlyargs:
        args.append("*")

    for arg, default in zip(node.args.kwonlyargs, node.args.kw_defaults):
        text = arg.arg
        if default is not None:
            text += f"={ast.unparse(default)}"
        args.append(text)

    if node.args.kwarg:
        args.append(f"**{node.args.kwarg.arg}")

    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    return f"{prefix}{node.name}({', '.join(args)})"

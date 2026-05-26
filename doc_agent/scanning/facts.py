from __future__ import annotations

import ast
import tomllib
from dataclasses import dataclass
from pathlib import Path

from doc_agent.core.models import PythonFileScan, RepoFact, SourceEvidence, SourceSymbol


@dataclass(frozen=True)
class FactReport:
    facts: list[RepoFact]
    total_count: int
    omitted_count: int


@dataclass(frozen=True)
class FactSummary:
    total_count: int
    counts_by_kind: dict[str, int]


def extract_repo_facts(repo_path: Path, python_files: list[PythonFileScan]) -> list[RepoFact]:
    repo_path = repo_path.resolve()
    facts: list[RepoFact] = []
    facts.extend(extract_public_api_facts(python_files))
    facts.extend(extract_python_code_facts(repo_path, python_files))
    facts.extend(extract_pyproject_facts(repo_path))
    return sorted(facts, key=lambda fact: (fact.priority, fact.relative_path, fact.kind, fact.name))


def filter_facts(
    facts: list[RepoFact],
    *,
    kind: str | None = None,
    module: str | None = None,
    min_confidence: float | None = None,
    path_contains: str | None = None,
) -> list[RepoFact]:
    filtered = facts
    if kind is not None:
        filtered = [fact for fact in filtered if fact.kind == kind]
    if module is not None:
        filtered = [fact for fact in filtered if fact.module == module or (fact.module or "").startswith(f"{module}.")]
    if min_confidence is not None:
        filtered = [fact for fact in filtered if fact.confidence >= min_confidence]
    if path_contains is not None:
        normalized = path_contains.replace("\\", "/")
        filtered = [fact for fact in filtered if normalized in fact.relative_path]
    return filtered


def summarize_facts(facts: list[RepoFact]) -> FactSummary:
    counts: dict[str, int] = {}
    for fact in facts:
        counts[fact.kind] = counts.get(fact.kind, 0) + 1
    return FactSummary(total_count=len(facts), counts_by_kind=dict(sorted(counts.items())))


def bounded_fact_report(facts: list[RepoFact], limit: int = 80) -> FactReport:
    shown = facts[:limit]
    return FactReport(facts=shown, total_count=len(facts), omitted_count=max(0, len(facts) - len(shown)))


def extract_public_api_facts(python_files: list[PythonFileScan]) -> list[RepoFact]:
    facts: list[RepoFact] = []
    explicit_all_by_package = [
        (py_file.module_name, set(py_file.explicit_all))
        for py_file in python_files
        if py_file.relative_path.endswith("__init__.py")
    ]
    re_exports_by_package = [
        (py_file.module_name, set(py_file.re_exports))
        for py_file in python_files
        if py_file.relative_path.endswith("__init__.py")
    ]

    for py_file in python_files:
        if py_file.error:
            continue
        for symbol in py_file.symbols:
            if symbol.kind not in {"class", "function"}:
                continue
            if symbol.name.startswith("_"):
                continue
            if is_cli_handler_name(symbol.name):
                continue

            confidence, priority, reason = public_api_confidence(
                symbol,
                explicit_all_by_package,
                re_exports_by_package,
            )
            facts.append(
                RepoFact(
                    kind="public_api",
                    name=symbol.name,
                    qualified_name=symbol.qualified_name,
                    module=py_file.module_name,
                    file=symbol.file,
                    relative_path=symbol.relative_path,
                    line_start=symbol.line_start,
                    line_end=symbol.line_end,
                    signature=symbol.signature,
                    confidence=confidence,
                    priority=priority,
                    reason=reason,
                    evidence=[
                        SourceEvidence(
                            file=symbol.file,
                            relative_path=symbol.relative_path,
                            line_start=symbol.line_start,
                            line_end=symbol.line_end,
                            snippet=symbol.signature or symbol.qualified_name,
                            reason=reason,
                        )
                    ],
                )
            )
    return facts


def extract_cli_handler_facts(python_files: list[PythonFileScan]) -> list[RepoFact]:
    facts: list[RepoFact] = []
    for py_file in python_files:
        if py_file.error:
            continue
        for symbol in py_file.symbols:
            if symbol.kind != "function" or not is_cli_handler_name(symbol.name):
                continue
            command_name = command_name_from_handler(symbol.name)
            value = f"handler={symbol.qualified_name}"
            if command_name:
                value = f"command={command_name}, {value}"
            facts.append(
                RepoFact(
                    kind="cli_handler",
                    name=symbol.name,
                    qualified_name=symbol.qualified_name,
                    module=py_file.module_name,
                    file=symbol.file,
                    relative_path=symbol.relative_path,
                    line_start=symbol.line_start,
                    line_end=symbol.line_end,
                    signature=symbol.signature,
                    value=value,
                    confidence=0.72,
                    priority=2,
                    reason="function name looks like a terminal command handler",
                    evidence=[
                        SourceEvidence(
                            file=symbol.file,
                            relative_path=symbol.relative_path,
                            line_start=symbol.line_start,
                            line_end=symbol.line_end,
                            snippet=symbol.signature or symbol.qualified_name,
                            reason="command handler naming convention",
                        )
                    ],
                )
            )
    return facts


def is_cli_handler_name(name: str) -> bool:
    return name.startswith(("cmd_", "handle_")) or name in {"main", "cli"}


def command_name_from_handler(name: str) -> str | None:
    for prefix in ("cmd_", "handle_"):
        if name.startswith(prefix) and len(name) > len(prefix):
            return name[len(prefix) :].replace("_", "-")
    if name in {"main", "cli"}:
        return name
    return None


def public_api_confidence(
    symbol: SourceSymbol,
    explicit_all_by_package: list[tuple[str, set[str]]],
    re_exports_by_package: list[tuple[str, set[str]]],
) -> tuple[float, int, str]:
    if exported_by_package(symbol, explicit_all_by_package):
        return 0.95, 1, "name is listed in package __all__"
    if exported_by_package(symbol, re_exports_by_package):
        return 0.9, 1, "name is re-exported from package __init__.py"
    if "__init__.py" in symbol.relative_path:
        return 0.8, 2, "public top-level symbol in package __init__.py"
    return 0.65, 3, "non-underscore top-level Python symbol"


def exported_by_package(symbol: SourceSymbol, exports_by_package: list[tuple[str, set[str]]]) -> bool:
    for package, names in exports_by_package:
        if symbol.name not in names:
            continue
        if symbol.qualified_name == f"{package}.{symbol.name}":
            return True
        if symbol.qualified_name.startswith(f"{package}."):
            return True
    return False


def extract_python_code_facts(repo_path: Path, python_files: list[PythonFileScan]) -> list[RepoFact]:
    facts: list[RepoFact] = []
    facts.extend(extract_cli_handler_facts(python_files))
    for py_file in python_files:
        if py_file.error:
            continue
        try:
            source = py_file.path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        lines = source.splitlines()
        facts.extend(extract_argparse_facts(py_file, lines, tree))
        facts.extend(extract_click_facts(py_file, lines, tree))
        facts.extend(extract_typer_facts(py_file, lines, tree))
        facts.extend(extract_env_var_facts(py_file, lines, tree))
        facts.extend(extract_config_key_facts(py_file, lines, tree))
    return facts


def extract_argparse_facts(py_file: PythonFileScan, lines: list[str], tree: ast.AST) -> list[RepoFact]:
    facts: list[RepoFact] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Attribute) and node.func.attr == "add_parser":
            command = first_constant_string(node.args)
            if command:
                facts.append(make_fact_from_call("cli_command", command, py_file, lines, node, 0.8, 1, "argparse subcommand"))
        elif isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
            option_names = [value for value in constant_strings(node.args) if value.startswith("-")]
            if not option_names:
                continue
            details = argparse_option_details(node)
            for option_name in option_names:
                facts.append(
                    make_fact_from_call(
                        "cli_option",
                        option_name,
                        py_file,
                        lines,
                        node,
                        0.85,
                        1,
                        "argparse option",
                        value=details,
                    )
                )
    return facts


def extract_click_facts(py_file: PythonFileScan, lines: list[str], tree: ast.AST) -> list[RepoFact]:
    facts: list[RepoFact] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            call = decorator if isinstance(decorator, ast.Call) else None
            name = dotted_name(call.func if call else decorator)
            if name in {"click.command", "click.group"}:
                command = keyword_string(call, "name") if call else None
                command = command or first_constant_string(call.args) if call else command
                command = command or node.name.replace("_", "-")
                facts.append(
                    make_fact_from_node(
                        "cli_command",
                        command,
                        py_file,
                        lines,
                        node,
                        0.82,
                        1,
                        f"{name} decorator",
                        value=f"handler={py_file.module_name}.{node.name}",
                    )
                )
            elif name == "click.option" and call is not None:
                option_names = [value for value in constant_strings(call.args) if value.startswith("-")]
                details = option_details(call)
                for option_name in option_names:
                    facts.append(
                        make_fact_from_node(
                            "cli_option",
                            option_name,
                            py_file,
                            lines,
                            node,
                            0.82,
                            1,
                            "click option decorator",
                            value=details,
                        )
                    )
            elif name == "click.argument" and call is not None:
                argument = first_constant_string(call.args)
                if argument:
                    facts.append(
                        make_fact_from_node(
                            "cli_option",
                            argument,
                            py_file,
                            lines,
                            node,
                            0.65,
                            2,
                            "click argument decorator",
                        )
                    )
    return facts


def extract_typer_facts(py_file: PythonFileScan, lines: list[str], tree: ast.AST) -> list[RepoFact]:
    facts: list[RepoFact] = []
    typer_apps = collect_typer_app_names(tree)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                if not is_typer_command_decorator(decorator, typer_apps):
                    continue
                command = keyword_string(decorator, "name") or first_constant_string(decorator.args)
                command = command or node.name.replace("_", "-")
                facts.append(
                    make_fact_from_node(
                        "cli_command",
                        command,
                        py_file,
                        lines,
                        node,
                        0.78,
                        1,
                        "typer command decorator",
                        value=f"handler={py_file.module_name}.{node.name}",
                    )
                )
                facts.extend(extract_typer_parameter_facts(py_file, lines, node))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and isinstance(node.value, ast.Call):
                    if dotted_name(node.value.func) == "typer.Typer":
                        facts.append(
                            make_fact_from_node(
                                "cli_command",
                                target.id,
                                py_file,
                                lines,
                                node,
                                0.65,
                                2,
                                "typer app declaration",
                            )
                        )
    return facts


def collect_typer_app_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not isinstance(node.value, ast.Call) or dotted_name(node.value.func) != "typer.Typer":
            continue
        for target in node.targets:
            if isinstance(target, ast.Name):
                names.add(target.id)
    return names


def is_typer_command_decorator(node: ast.Call, typer_apps: set[str]) -> bool:
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr != "command":
        return False
    return isinstance(func.value, ast.Name) and func.value.id in typer_apps


def extract_typer_parameter_facts(
    py_file: PythonFileScan,
    lines: list[str],
    node: ast.FunctionDef | ast.AsyncFunctionDef,
) -> list[RepoFact]:
    facts: list[RepoFact] = []
    positional = list(node.args.args)
    defaults = [None] * (len(positional) - len(node.args.defaults)) + list(node.args.defaults)
    parameters = list(zip(positional, defaults)) + list(zip(node.args.kwonlyargs, node.args.kw_defaults))
    for arg, default in parameters:
        annotation = dotted_name(arg.annotation) if arg.annotation is not None else ""
        default_call = default if isinstance(default, ast.Call) else None
        default_name = dotted_name(default_call.func) if default_call else None
        marker = default_name or annotation
        if marker not in {"typer.Option", "typer.Argument"}:
            continue
        kind_reason = "typer option" if marker == "typer.Option" else "typer argument"
        priority = 1 if marker == "typer.Option" else 2
        explicit_name = typer_parameter_name(default_call, marker) if default_call else None
        name = explicit_name or arg.arg.replace("_", "-")
        facts.append(
            make_fact_from_node(
                "cli_option",
                name,
                py_file,
                lines,
                node,
                0.68,
                priority,
                kind_reason,
                value=typer_option_details(default_call, marker),
            )
        )
    return facts


def typer_parameter_name(call: ast.Call | None, marker: str) -> str | None:
    if call is None:
        return None
    values = constant_strings(call.args)
    if marker == "typer.Option":
        for value in values:
            if value.startswith("-"):
                return value
        return None
    for value in values:
        if value and not value.startswith("-"):
            return value
    return None


def typer_option_details(call: ast.Call | None, marker: str) -> str | None:
    if call is None:
        return None
    pieces: list[str] = []
    if call.args:
        first_arg = call.args[0]
        first_value = constant_string(first_arg)
        if marker == "typer.Option" and not (first_value or "").startswith("-"):
            try:
                pieces.append(f"default={ast.unparse(first_arg)}")
            except Exception:
                pass
    for keyword in call.keywords:
        if keyword.arg in {"help", "show_default", "rich_help_panel"}:
            try:
                pieces.append(f"{keyword.arg}={ast.unparse(keyword.value)}")
            except Exception:
                continue
    return ", ".join(pieces) or None


def extract_env_var_facts(py_file: PythonFileScan, lines: list[str], tree: ast.AST) -> list[RepoFact]:
    facts: list[RepoFact] = []
    for node in ast.walk(tree):
        name = None
        if isinstance(node, ast.Call):
            name = env_var_name_from_call(node)
        elif isinstance(node, ast.Subscript):
            name = env_var_name_from_subscript(node)
        if not name:
            continue
        facts.append(make_fact_from_node("env_var", name, py_file, lines, node, 0.75, 2, "environment variable read"))
    return facts


def env_var_name_from_call(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Attribute) and node.func.attr == "getenv":
        if isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
            return first_constant_string(node.args)
    if isinstance(node.func, ast.Attribute) and node.func.attr == "get":
        value = node.func.value
        if isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name):
            if value.value.id == "os" and value.attr == "environ":
                return first_constant_string(node.args)
        if isinstance(value, ast.Name) and value.id == "environ":
            return first_constant_string(node.args)
    return None


def env_var_name_from_subscript(node: ast.Subscript) -> str | None:
    value = node.value
    if isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name):
        if value.value.id == "os" and value.attr == "environ":
            return constant_string(node.slice)
    if isinstance(value, ast.Name) and value.id == "environ":
        return constant_string(node.slice)
    return None


def extract_config_key_facts(py_file: PythonFileScan, lines: list[str], tree: ast.AST) -> list[RepoFact]:
    facts: list[RepoFact] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            facts.extend(config_keys_from_assignment(py_file, lines, node))
        elif isinstance(node, ast.ClassDef) and config_like_name(node.name):
            for child in node.body:
                if isinstance(child, (ast.Assign, ast.AnnAssign)):
                    facts.extend(config_keys_from_assignment(py_file, lines, child, class_name=node.name))
    return facts


def config_keys_from_assignment(
    py_file: PythonFileScan,
    lines: list[str],
    node: ast.Assign | ast.AnnAssign,
    *,
    class_name: str | None = None,
) -> list[RepoFact]:
    names = assignment_target_names(node)
    value = node.value
    if value is None:
        return []
    if not class_name and not any(config_like_name(name) for name in names):
        return []

    keys: list[str] = []
    if isinstance(value, ast.Dict):
        keys = [key for key in (constant_string(item) for item in value.keys) if key]
    elif class_name:
        keys = [name for name in names if name and not name.startswith("_")]

    facts: list[RepoFact] = []
    for key in keys:
        facts.append(
            make_fact_from_node(
                "config_key",
                key,
                py_file,
                lines,
                node,
                0.55 if class_name else 0.62,
                3,
                "configuration key candidate",
                value=f"class={class_name}" if class_name else None,
            )
        )
    return facts


def assignment_target_names(node: ast.Assign | ast.AnnAssign) -> list[str]:
    targets: list[ast.AST]
    if isinstance(node, ast.Assign):
        targets = list(node.targets)
    else:
        targets = [node.target]
    names: list[str] = []
    for target in targets:
        if isinstance(target, ast.Name):
            names.append(target.id)
        elif isinstance(target, ast.Attribute):
            names.append(target.attr)
    return names


def config_like_name(name: str) -> bool:
    lowered = name.lower()
    return any(part in lowered for part in ("config", "settings", "options", "defaults"))


def extract_pyproject_facts(repo_path: Path) -> list[RepoFact]:
    path = repo_path / "pyproject.toml"
    if not path.exists():
        return []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return []

    facts: list[RepoFact] = []
    project = data.get("project", {})
    scripts = project.get("scripts", {}) if isinstance(project, dict) else {}
    for script_name, target in sorted(scripts.items()):
        if not isinstance(script_name, str) or not isinstance(target, str):
            continue
        facts.append(
            RepoFact(
                kind="entry_point",
                name=script_name,
                qualified_name=script_name,
                module=target.split(":", 1)[0],
                file=path,
                relative_path="pyproject.toml",
                line_start=None,
                line_end=None,
                value=target,
                confidence=0.95,
                priority=1,
                reason="console script declared in pyproject.toml",
                evidence=[
                    SourceEvidence(
                        file=path,
                        relative_path="pyproject.toml",
                        line_start=None,
                        line_end=None,
                        snippet=f"{script_name} = {target}",
                        reason="project.scripts entry point",
                    )
                ],
            )
        )
    return facts


def make_fact_from_call(
    kind: str,
    name: str,
    py_file: PythonFileScan,
    lines: list[str],
    node: ast.Call,
    confidence: float,
    priority: int,
    reason: str,
    *,
    value: str | None = None,
) -> RepoFact:
    return make_fact_from_node(kind, name, py_file, lines, node, confidence, priority, reason, value=value)


def make_fact_from_node(
    kind: str,
    name: str,
    py_file: PythonFileScan,
    lines: list[str],
    node: ast.AST,
    confidence: float,
    priority: int,
    reason: str,
    *,
    value: str | None = None,
) -> RepoFact:
    line_start = getattr(node, "lineno", None)
    line_end = getattr(node, "end_lineno", line_start)
    snippet = snippet_for_lines(lines, line_start, line_end)
    return RepoFact(
        kind=kind,  # type: ignore[arg-type]
        name=name,
        qualified_name=name,
        module=py_file.module_name,
        file=py_file.path,
        relative_path=py_file.relative_path,
        line_start=line_start,
        line_end=line_end,
        value=value,
        confidence=confidence,
        priority=priority,
        reason=reason,
        evidence=[
            SourceEvidence(
                file=py_file.path,
                relative_path=py_file.relative_path,
                line_start=line_start,
                line_end=line_end,
                snippet=snippet,
                reason=reason,
            )
        ],
    )


def argparse_option_details(node: ast.Call) -> str | None:
    return option_details(node)


def option_details(node: ast.Call) -> str | None:
    pieces: list[str] = []
    for keyword in node.keywords:
        if keyword.arg in {"default", "choices", "required", "help", "action"}:
            try:
                pieces.append(f"{keyword.arg}={ast.unparse(keyword.value)}")
            except Exception:
                continue
    return ", ".join(pieces) or None


def keyword_string(node: ast.Call, keyword_name: str) -> str | None:
    for keyword in node.keywords:
        if keyword.arg == keyword_name:
            return constant_string(keyword.value)
    return None


def first_constant_string(nodes: list[ast.AST]) -> str | None:
    for value in constant_strings(nodes):
        return value
    return None


def constant_strings(nodes: list[ast.AST]) -> list[str]:
    values: list[str] = []
    for node in nodes:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            values.append(node.value)
    return values


def constant_string(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def dotted_name(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted_name(node.value)
        if base:
            return f"{base}.{node.attr}"
        return node.attr
    if isinstance(node, ast.Call):
        return dotted_name(node.func)
    if isinstance(node, ast.Subscript):
        return dotted_name(node.value)
    return None


def snippet_for_lines(lines: list[str], line_start: int | None, line_end: int | None) -> str:
    if line_start is None:
        return ""
    start = max(0, line_start - 1)
    end = min(len(lines), line_end or line_start)
    return "\n".join(lines[start:end]).strip()

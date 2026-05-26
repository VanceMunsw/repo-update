# facts.py 说明文档

这份文档解释 `doc_agent/scanning/facts.py`：它产出什么数据、每个函数如何工作，以及这些函数为什么目前有存在的必要。

`facts.py` 是 Day 2 / Day 3 的 "source facts" 层。它把较底层的 Python 扫描结果转换成结构化的 `RepoFact` 对象，供后续流程过滤、排序、匹配文档，并最终用于生成 patch proposals。

当前大小：`722` 行。

当前顶层函数数量：`37` 个。

## 整体职责

这个文件目前承担五类工作：

1. 根据 Python 扫描结果和 `pyproject.toml` 构建 repo 级别的 fact 列表。
2. 分类 public / developer-facing API facts。
3. 从 `argparse`、`click`、`typer` 中提取 terminal / CLI-facing facts。
4. 提取环境变量和配置 key 候选。
5. 提供有边界的报告、摘要统计，以及小型 AST helper utilities。

主要输出类型是 `RepoFact`，定义在 `doc_agent/core/models.py`。

## 函数数量和调用关系

`facts.py` 当前共有 `37` 个顶层函数，按职责大致可以分为：

- 入口和报告：`4` 个
- public API / CLI handler 分类：`7` 个
- AST 编排和 CLI framework 提取：`9` 个
- env / config / pyproject 提取：`7` 个
- fact 构造和 AST 字符串 helper：`10` 个

### 函数清单

```text
extract_repo_facts
filter_facts
summarize_facts
bounded_fact_report
extract_public_api_facts
extract_cli_handler_facts
is_cli_handler_name
command_name_from_handler
public_api_confidence
exported_by_package
extract_python_code_facts
extract_argparse_facts
extract_click_facts
extract_typer_facts
collect_typer_app_names
is_typer_command_decorator
extract_typer_parameter_facts
typer_parameter_name
typer_option_details
extract_env_var_facts
env_var_name_from_call
env_var_name_from_subscript
extract_config_key_facts
config_keys_from_assignment
assignment_target_names
config_like_name
extract_pyproject_facts
make_fact_from_call
make_fact_from_node
argparse_option_details
option_details
keyword_string
first_constant_string
constant_strings
constant_string
dotted_name
snippet_for_lines
```

### 高层调用链

最主要的调用入口是 `extract_repo_facts()`：

```text
extract_repo_facts
  -> extract_public_api_facts
  -> extract_python_code_facts
  -> extract_pyproject_facts
```

其中 `extract_python_code_facts()` 是 AST 提取的分发器：

```text
extract_python_code_facts
  -> extract_cli_handler_facts
  -> extract_argparse_facts
  -> extract_click_facts
  -> extract_typer_facts
  -> extract_env_var_facts
  -> extract_config_key_facts
```

报告相关函数不参与提取主链，它们消费已经生成的 facts：

```text
filter_facts
summarize_facts
bounded_fact_report
```

### 内部 Call Graph

下面只统计 `facts.py` 内部函数之间的调用关系，不包含 `ast.walk`、`Path`、`RepoFact` 这类外部 API 或类型构造。

```text
extract_repo_facts
  -> extract_public_api_facts
  -> extract_python_code_facts
  -> extract_pyproject_facts

filter_facts
  -> none

summarize_facts
  -> none

bounded_fact_report
  -> none

extract_public_api_facts
  -> is_cli_handler_name
  -> public_api_confidence

extract_cli_handler_facts
  -> command_name_from_handler
  -> is_cli_handler_name

is_cli_handler_name
  -> none

command_name_from_handler
  -> none

public_api_confidence
  -> exported_by_package

exported_by_package
  -> none

extract_python_code_facts
  -> extract_cli_handler_facts
  -> extract_argparse_facts
  -> extract_click_facts
  -> extract_typer_facts
  -> extract_env_var_facts
  -> extract_config_key_facts

extract_argparse_facts
  -> first_constant_string
  -> argparse_option_details
  -> make_fact_from_call
  -> constant_strings

extract_click_facts
  -> dotted_name
  -> keyword_string
  -> make_fact_from_node
  -> option_details
  -> first_constant_string
  -> constant_strings

extract_typer_facts
  -> collect_typer_app_names
  -> is_typer_command_decorator
  -> keyword_string
  -> first_constant_string
  -> make_fact_from_node
  -> extract_typer_parameter_facts
  -> dotted_name

collect_typer_app_names
  -> dotted_name

is_typer_command_decorator
  -> none

extract_typer_parameter_facts
  -> dotted_name
  -> typer_parameter_name
  -> make_fact_from_node
  -> typer_option_details

typer_parameter_name
  -> constant_strings

typer_option_details
  -> constant_string

extract_env_var_facts
  -> env_var_name_from_call
  -> make_fact_from_node
  -> env_var_name_from_subscript

env_var_name_from_call
  -> first_constant_string

env_var_name_from_subscript
  -> constant_string

extract_config_key_facts
  -> config_keys_from_assignment
  -> config_like_name

config_keys_from_assignment
  -> assignment_target_names
  -> make_fact_from_node
  -> config_like_name
  -> constant_string

assignment_target_names
  -> none

config_like_name
  -> none

extract_pyproject_facts
  -> none

make_fact_from_call
  -> make_fact_from_node

make_fact_from_node
  -> snippet_for_lines

argparse_option_details
  -> option_details

option_details
  -> none

keyword_string
  -> constant_string

first_constant_string
  -> constant_strings

constant_strings
  -> none

constant_string
  -> none

dotted_name
  -> none

snippet_for_lines
  -> none
```

### Mermaid 调用图

```mermaid
flowchart TD
  A["extract_repo_facts"] --> B["extract_public_api_facts"]
  A --> C["extract_python_code_facts"]
  A --> D["extract_pyproject_facts"]

  B --> B1["is_cli_handler_name"]
  B --> B2["public_api_confidence"]
  B2 --> B3["exported_by_package"]

  C --> H["extract_cli_handler_facts"]
  C --> I["extract_argparse_facts"]
  C --> J["extract_click_facts"]
  C --> K["extract_typer_facts"]
  C --> L["extract_env_var_facts"]
  C --> M["extract_config_key_facts"]

  H --> B1
  H --> H1["command_name_from_handler"]

  I --> U1["first_constant_string"]
  I --> U2["argparse_option_details"]
  I --> F1["make_fact_from_call"]
  I --> U3["constant_strings"]

  J --> U4["dotted_name"]
  J --> U5["keyword_string"]
  J --> F2["make_fact_from_node"]
  J --> U6["option_details"]
  J --> U1
  J --> U3

  K --> K1["collect_typer_app_names"]
  K --> K2["is_typer_command_decorator"]
  K --> U5
  K --> U1
  K --> F2
  K --> K3["extract_typer_parameter_facts"]
  K --> U4
  K1 --> U4
  K3 --> U4
  K3 --> K4["typer_parameter_name"]
  K3 --> F2
  K3 --> K5["typer_option_details"]
  K4 --> U3
  K5 --> U7["constant_string"]

  L --> L1["env_var_name_from_call"]
  L --> F2
  L --> L2["env_var_name_from_subscript"]
  L1 --> U1
  L2 --> U7

  M --> M1["config_keys_from_assignment"]
  M --> M2["config_like_name"]
  M1 --> M3["assignment_target_names"]
  M1 --> F2
  M1 --> M2
  M1 --> U7

  F1 --> F2
  F2 --> F3["snippet_for_lines"]
  U2 --> U6
  U5 --> U7
  U1 --> U3
```

## Fact 结构

`RepoFact` 表示一个源码侧事实，也就是一个可能影响文档的 source-side claim。

重要字段：

- `kind`：fact 类型，例如 `public_api`、`cli_command`、`cli_handler`、`cli_option`、`entry_point`、`env_var`、`config_key`。
- `name`：短名称，例如 `--profile`、`auth`、`connect`。
- `qualified_name`：完整源码名称；如果是 CLI / config fact，通常和 `name` 相同。
- `module`：fact 来源的 Python module。
- `relative_path`：相对目标 repo 的源码路径。
- `line_start` / `line_end`：源码证据所在行号。
- `signature`：函数或类相关签名。
- `value`：紧凑的额外信息，例如 default、help text、handler mapping、entry point target。
- `confidence`：这条 fact 的可靠程度。
- `priority`：这条 fact 对文档同步的重要程度。
- `reason`：为什么生成这条 fact。
- `evidence`：支持这条 fact 的源码片段。

后续文档对齐流程不应该盲目消费所有 facts。它应该结合 `kind`、`confidence`、`priority`、`relative_path` 和 git-diff scope 来缩小输入。

## 本地报告结构

### `FactReport`

作用：

保存一段被截断后的 facts，以及总数和 omitted count。

为什么需要：

项目必须避免无边界输出。大 repo 可能产生几千条 facts，所以报告需要明确的截断和 omitted count。

### `FactSummary`

作用：

保存 fact 总数，以及按 fact kind 分组后的数量。

为什么需要：

Day 3 需要快速检查提取质量，例如“我们识别出了多少 CLI commands？”，而不是每次都打印所有 facts。

## 入口和报告函数

### `extract_repo_facts(repo_path, python_files)`

作用：

fact 提取的顶层入口。
如何工作：

1. resolve repo path。
2. 从 `PythonFileScan` symbols 中提取 public API facts。
3. 从 AST 中提取代码相关 facts。
4. 从 `pyproject.toml` 中提取 entry points。
5. 按 `(priority, relative_path, kind, name)` 对所有 facts 排序。

为什么需要：

它让 `repo_scanner.scan_repo()` 只需要调用一个稳定入口，就能拿到完整的结构化 source fact index。

### `filter_facts(...)`

作用：

按 `kind`、`module`、minimum confidence、path substring 过滤 fact 列表。

如何工作：

按顺序应用每一个传入的过滤条件。

为什么需要：

debug 输出、未来 git-diff narrowing、prompt construction 都需要便宜、确定性的本地过滤能力。

### `summarize_facts(facts)`

作用：

按 kind 统计 facts。

如何工作：

遍历 facts，并递增 `counts[fact.kind]`。

为什么需要：

它提供了一个紧凑的质量检查视图，尤其适合在 `connectonion` 这类真实 repo 上看整体提取情况。

### `bounded_fact_report(facts, limit=80)`

作用：

只返回前 `limit` 条 facts，并附带 omitted count。

如何工作：

截取 `facts[:limit]`，并计算 `len(facts) - len(shown)`。

为什么需要：

避免 debug / report 输出刷屏，同时和未来 LLM prompt budget 的纪律保持一致。

## Public API 分类

### `extract_public_api_facts(python_files)`

作用：

把顶层 Python class / function 转换成 `public_api` facts，前提是它们看起来像 developer-facing API。

如何工作：

1. 从 package `__init__.py` 文件中收集 `__all__` 名称。
2. 从 package `__init__.py` 文件中收集 re-export 名称。
3. 遍历扫描到的 symbols。
4. 只保留顶层 class / function。
5. 跳过 private names 和看起来像 CLI handler 的名称。
6. 通过 `public_api_confidence()` 分配 confidence / priority。
7. 创建 `RepoFact(kind="public_api")`，并附带源码证据。

为什么需要：

文档经常需要跟踪 public importable APIs 和 changed signatures。这个函数创建 developer-facing fact stream。

### `public_api_confidence(symbol, explicit_all_by_package, re_exports_by_package)`

作用：

评估一个 symbol 多大概率是 public developer API。

如何工作：

- `__all__` export：confidence `0.95`，priority `1`。
- package re-export：confidence `0.90`，priority `1`。
- `__init__.py` 内部定义的公开 symbol：confidence `0.80`，priority `2`。
- 其他非下划线顶层 symbol：confidence `0.65`，priority `3`。

为什么需要：

不是每个非 private Python 函数都值得写进文档。confidence 和 priority 能帮助后续阶段优先处理更强的 public API 信号。

### `exported_by_package(symbol, exports_by_package)`

作用：

判断一个 symbol 是否属于某个导出其短名称的 package。

如何工作：

对每个 `(package, exported_names)` pair，检查：

- symbol name 是否被导出。
- symbol qualified name 是否位于该 package 内部。

为什么需要：

避免因为另一个 package 导出了同名函数，就把 repo 中无关位置的同名函数也误判成高置信 public API。

## CLI Handler 分类

### `extract_cli_handler_facts(python_files)`

作用：

为看起来像 command handler 的函数创建 `cli_handler` facts。

如何工作：

1. 遍历扫描到的 Python function symbols。
2. 只保留名称匹配 `cmd_*`、`handle_*`、`main`、`cli` 的函数。
3. 尽可能把 handler name 转换成可能的 command name。
4. 创建 `kind="cli_handler"`、confidence `0.72`、priority `2` 的 facts。

例子：

`handle_auth()` 会变成：

```text
cli_handler: handle_auth | command=auth, handler=package.module.handle_auth
```

为什么需要：

terminal UI 项目经常通过 handler functions 暴露命令。这些函数对文档来说是 user-facing 的，但它们不应该和 developer import APIs 混在一起。

### `is_cli_handler_name(name)`

作用：

识别 command handler 命名约定。

如何工作：

如果名称以 `cmd_` 或 `handle_` 开头，或者名称等于 `main` / `cli`，则返回 true。

为什么需要：

public API 提取和 CLI handler 提取都会用到它，保证 handler 的分类逻辑一致。

### `command_name_from_handler(name)`

作用：

从 handler function name 推断可能的用户命令名。

如何工作：

- `cmd_auth` -> `auth`
- `handle_google_auth` -> `google-auth`
- `main` -> `main`
- `cli` -> `cli`

为什么需要：

文档通常写的是 command，而不是 handler name。这个 helper 给后续匹配逻辑提供了一座从实现 symbol 到用户命令措辞的桥。

## Python AST 编排

### `extract_python_code_facts(repo_path, python_files)`

作用：

运行基于 AST 的 CLI、env var、config facts 提取。

如何工作：

1. 从 scan symbols 中添加 CLI handler facts。
2. 对每个 Python 文件读取源码并解析 AST。
3. 依次运行：
   - `extract_argparse_facts`
   - `extract_click_facts`
   - `extract_typer_facts`
   - `extract_env_var_facts`
   - `extract_config_key_facts`

为什么需要：

有些 facts 需要检查完整 AST call / decorator，而不仅仅是 Day 1 生成的 symbol list。

备注：

`repo_path` 参数目前在调用方 resolve 后没有实际使用。它以后可能用于 repo-relative cross-file analysis，但今天严格来说不是必须的。

## Argparse 提取

### `extract_argparse_facts(py_file, lines, tree)`

作用：

提取基础 `argparse` commands 和 options。

如何工作：

- 查找 `.func.attr == "add_parser"` 的 call。
  - 第一个常量字符串参数会变成 `cli_command`。
- 查找 `.func.attr == "add_argument"` 的 call。
  - 以 `-` 开头的字符串参数会变成 `cli_option`。
  - 额外细节来自 `argparse_option_details()`。

为什么需要：

`argparse` 是常见 Python CLI framework。这个函数可以在不执行目标 repo 的情况下检测 user-facing command 和 option surface。

当前限制：

它还没有深入追踪 parser 变量之间的关系。对于 Day 3 可以接受，但后续可能需要把每个 option 关联到它所属的 parent command。

## Click 提取

### `extract_click_facts(py_file, lines, tree)`

作用：

从常见 `click` decorators 中提取 facts。

如何工作：

对每个 function decorator：

- `@click.command(...)` 或 `@click.group(...)`
  - 生成 `cli_command`。
  - command name 来自 `name=`、第一个字符串参数，或者 function name。
- `@click.option("--flag", ...)`
  - 生成 `cli_option`。
  - 捕获 default / help / action 等细节。
- `@click.argument("target")`
  - 目前也生成较低 priority 的 `cli_option`，因为它仍然属于 CLI surface，虽然不是 option flag。

为什么需要：

Click commands / options 通常是高度 user-facing 的，并且经常需要写入文档。

当前限制：

arguments 和 options 目前共用 `cli_option`。未来可以考虑新增 `cli_argument` kind。

## Typer 提取

### `extract_typer_facts(py_file, lines, tree)`

作用：

从常见 `typer` app 和 command declarations 中提取 facts。

如何工作：

1. 调用 `collect_typer_app_names()` 找到赋值为 `typer.Typer()` 的变量名。
2. 查找类似 `@app.command(...)` 的 function decorators。
3. 生成 `cli_command` facts。
4. 调用 `extract_typer_parameter_facts()` 提取 function parameters。
5. 也会为 `app = typer.Typer()` 这种 app declaration 记录低置信度 `cli_command` facts。

为什么需要：

Typer 在 terminal UI apps 中很常见。在 `connectonion` 这类项目里，Typer commands 就是 user-facing product surface。

### `collect_typer_app_names(tree)`

作用：

找到 Typer app 变量名。

如何工作：

查找 value 是 `typer.Typer()` call 的 assignment，然后保存 assignment target name。

为什么需要：

为了识别 `@app.command(...)`，extractor 需要先知道 `app` 是一个 Typer application。

### `is_typer_command_decorator(node, typer_apps)`

作用：

判断一个 decorator call 是否是 Typer command decorator。

如何工作：

如果 call function 是 `<known_typer_app>.command`，则返回 true。

为什么需要：

避免把无关的 `.command()` decorators 误判成 Typer CLI commands。

### `extract_typer_parameter_facts(py_file, lines, node)`

作用：

从 Typer command function 的 parameters 中提取 Typer options / arguments。

如何工作：

1. 把 positional / keyword-only arguments 和 defaults 配对。
2. 通过 defaults 或 annotations 检测 `typer.Option` / `typer.Argument`。
3. 使用 `typer_parameter_name()` 选择 user-facing name。
4. 使用 `typer_option_details()` 捕获 default / help 等细节。
5. 生成 `cli_option` facts。

为什么需要：

Typer 通过 function parameters 声明 CLI options，所以 option 提取必须检查 function signatures，而不能只看 decorators。

### `typer_parameter_name(call, marker)`

作用：

从 Typer `Option` 或 `Argument` call 中选择最佳 CLI parameter name。

如何工作：

- 对 `typer.Option`，返回第一个以 `-` 开头的字符串参数。
- 对 `typer.Argument`，返回第一个非 flag 字符串参数。
- 如果找不到，外层逻辑会 fallback 到 Python parameter name。

为什么需要：

在 `typer.Option("127.0.0.1", "--host")` 中，第一个字符串是 default value，不是 option name。这个 helper 避免把 default 误分类成 flag。

### `typer_option_details(call, marker)`

作用：

从 Typer parameter declarations 中捕获紧凑细节。

如何工作：

- 对 `typer.Option`，如果第一个 positional argument 不是 flag，就捕获为 default。
- 捕获部分 keyword args，例如 `help`、`show_default`、`rich_help_panel`。

为什么需要：

文档通常不仅需要知道 option name，还需要知道 default values 和 help text。

## 环境变量提取

### `extract_env_var_facts(py_file, lines, tree)`

作用：

提取环境变量读取。

如何工作：

遍历 AST，并同时检查：

- function calls：通过 `env_var_name_from_call()`
- subscriptions：通过 `env_var_name_from_subscript()`

每个 match 都生成一条 `env_var` fact。

为什么需要：

环境变量是 user-facing configuration surface，通常需要文档说明。

### `env_var_name_from_call(node)`

作用：

从 call expressions 中提取 env var names。

如何工作：

识别：

- `os.getenv("KEY")`
- `os.environ.get("KEY")`
- `environ.get("KEY")`

为什么需要：

这些是常见的环境变量安全读取方式。

### `env_var_name_from_subscript(node)`

作用：

从 subscript expressions 中提取 env var names。

如何工作：

识别：

- `os.environ["KEY"]`
- `environ["KEY"]`

为什么需要：

一些项目会通过 subscript access 读取必需环境变量。

## Config Key 提取

### `extract_config_key_facts(py_file, lines, tree)`

作用：

提取可能的 configuration keys。

如何工作：

- 对 assignment，委托给 `config_keys_from_assignment()`。
- 对名称像 config 的 class definitions，扫描 class assignments 作为可能的 setting names。

为什么需要：

Config keys 可能是 user-facing 的，但可靠识别更难。这个函数提供低置信度候选，供后续阶段进一步过滤。

### `config_keys_from_assignment(py_file, lines, node, class_name=None)`

作用：

把 config-like assignments 转换成 `config_key` facts。

如何工作：

1. 读取 assignment target names。
2. 如果不在 config-like class 内，则要求 assignment target 看起来像 config / settings / options / defaults。
3. 如果 value 是 dict，字符串 keys 会变成 config facts。
4. 如果在 config-like class 内，公开 assignment names 会变成 config facts。

为什么需要：

它把“什么是 config container”的启发式判断从 AST 遍历中拆出来。

当前限制：

这是有意保持低置信度的规则。它可能发现一些不应该写入文档的 internal settings。

### `assignment_target_names(node)`

作用：

从 assignment nodes 中提取简单 target names。

如何工作：

支持：

- `NAME = ...`
- `self.name = ...` 或 `Class.name = ...` 这种 attribute target names
- annotated assignment targets

为什么需要：

config extraction 需要 assignment names，但不应该在多个地方重复写 AST target parsing。

### `config_like_name(name)`

作用：

判断一个名字是否暗示 configuration。

如何工作：

如果 lowercased name 包含以下任意片段，则返回 true：

- `config`
- `settings`
- `options`
- `defaults`

为什么需要：

它把 config extraction 限定在较可能的 configuration structures 上。

## Pyproject Entry Points

### `extract_pyproject_facts(repo_path)`

作用：

从 `pyproject.toml` 中提取 console script entry points。

如何工作：

1. 使用 `tomllib` 读取并解析 `pyproject.toml`。
2. 查找 `[project.scripts]`。
3. 创建 `entry_point` facts，例如：

```text
entry_point: mytool | package.cli:main
```

为什么需要：

Entry points 告诉 agent 安装后的 terminal command name 是什么，这对把 source handlers / options 映射到 user-facing docs 很关键。

## Fact 构造 Helpers

### `make_fact_from_call(...)`

作用：

从 `ast.Call` 创建 fact 的兼容包装函数。

如何工作：

直接委托给 `make_fact_from_node()`。

为什么需要：

它让早期以 call 为中心的 extractor 代码保持可读，同时共享通用构造路径。

### `make_fact_from_node(...)`

作用：

创建带有标准源码位置和 evidence 的 `RepoFact`。

如何工作：

1. 从 AST node 读取 `lineno` / `end_lineno`。
2. 用 `snippet_for_lines()` 提取源码片段。
3. 构建一个 `RepoFact`。
4. 添加一条 `SourceEvidence`。

为什么需要：

大多数 extractors 都需要同样的样板信息：file、line、snippet、confidence、priority、reason。集中到这里能让 facts 更一致。

## 细节和字符串 Helpers

### `argparse_option_details(node)`

作用：

`option_details()` 的薄包装，用于 argparse extraction。

为什么需要：

让调用方语义更清楚：argparse extraction 请求的是 argparse option details，尽管实现目前是共享的。

### `option_details(node)`

作用：

从 call keyword arguments 中提取紧凑 option metadata。

如何工作：

捕获部分 keywords：

- `default`
- `choices`
- `required`
- `help`
- `action`

值通过 `ast.unparse()` 渲染。

为什么需要：

文档对齐不仅需要知道某个 option 存在，也需要知道它的 documented behavior。

### `keyword_string(node, keyword_name)`

作用：

从 call 中返回一个字符串 keyword argument。

如何工作：

扫描 `node.keywords`，返回目标 keyword 的 constant string value。

为什么需要：

用于 `@click.command(name="deploy")` 这类模式。

### `first_constant_string(nodes)`

作用：

从 AST node 列表中返回第一个 string literal。

为什么需要：

很多 CLI API 会把名称放在第一个 positional string argument。

### `constant_strings(nodes)`

作用：

从 AST node 列表中返回所有 string literals。

为什么需要：

一个 option 可能有多个 alias，例如 `("--port", "-p")`。

### `constant_string(node)`

作用：

从单个 AST node 中返回 string literal，找不到则返回 `None`。

为什么需要：

env var、config key、keyword extraction 都会复用它。

### `dotted_name(node)`

作用：

把简单 AST expression 转换成 dotted name。

如何工作：

支持：

- `Name`
- `Attribute`
- `Call`
- `Subscript`

例子：

- `click.command` -> `"click.command"`
- `typer.Option` -> `"typer.Option"`
- `app.command(...)` -> `"app.command"`

为什么需要：

framework detection 依赖在不执行代码的情况下识别 call / decorator names。

### `snippet_for_lines(lines, line_start, line_end)`

作用：

为 evidence 提取源码片段。

如何工作：

使用 AST 的 1-based line numbers 来 slice source `lines` list。

为什么需要：

每条 fact 都应该携带可供人工 review 的源码证据。

## 当前设计备注

这个文件目前有用，但职责已经比较宽。它现在混合了几个领域：

- fact orchestration and reporting
- public API classification
- CLI framework extraction
- env / config extraction
- low-level AST helpers

这对当前 Day 3 milestone 是可以接受的，但后续很适合拆模块。一个可能的未来结构：

```text
doc_agent/scanning/facts/
  __init__.py
  models.py or report.py
  public_api.py
  cli_argparse.py
  cli_click.py
  cli_typer.py
  env_config.py
  ast_helpers.py
```

后续阶段应该继续把 facts 当作本地索引使用，然后再通过 git diff 和 doc chunk ranking 缩小范围，最后才进入 LLM 调用。

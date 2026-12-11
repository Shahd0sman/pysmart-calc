# PySmart Calc & Code Sandbox

A Python standard-library-only Tkinter desktop application that combines a smart calculator, a mini programming-language sandbox, and an interactive Developer & Internals Panel demonstrating advanced Python internals.

## Folder Structure

```text
pysmart/
├── main_app.py            # Tkinter GUI + wiring only (no business logic)
├── core_language.py       # Lexer, Parser, AST, Visitor/Interpreter, RuntimeEnvironment (+ `fact` function)
├── patterns.py            # @time_it, @log_activity, operation_counter(), dispatch table, StorageHandler (ABC), Exportable (Protocol)
├── inspector.py           # snapshot/undo helpers, collect_garbage(), memory_id(), inspect_bytecode()
├── custom_functions.py    # runtime custom functions via validated exec()/type()
├── reports.py             # SessionReport, VariableSummary (implement Exportable)
├── tests/test_core.py     # unit tests for engine, undo, dispatch table, and bytecode inspection
└── README.md
```

## Concept Mapping (`Concept -> File -> Feature`)

| Concept | File | Feature |
| --- | --- | --- |
| **Memory Management (Lab 4)** | `inspector.py` | `snapshot()` / `undo()` via `copy.deepcopy`, `history` list, `memory_id()` (`id()`), `collect_garbage()` (`gc.collect()`), reference-cycle demo |
| **Closures & Decorators (Lab 5)** | `patterns.py` | `operation_counter()` closure (`nonlocal` count -> status bar), `@time_it` (`perf_counter()` seconds), `@log_activity` |
| **Object Models & Dispatch (Lab 6)** | `patterns.py`, `reports.py` | Button dispatch table (`"run"`, `"undo"`, `"clear"`, `"export"`, `"gc"`, `"tax"`), `StorageHandler(ABC)` (`TextFileStorage`), `Exportable(Protocol)` (`SessionReport`, `VariableSummary` via `format_output()`) |
| **Metaprogramming (Lab 7)** | `custom_functions.py` | Validated runtime `exec()`, `exec_function_snippet()`, dynamic wrapper class via 3-arg `type()` and `DynamicFunctionMeta` |
| **Interpreter & Bytecode (Lab 8)** | `core_language.py`, `inspector.py` | `NodeVisitor` / `Interpreter` dynamic `visit_*` dispatch, `inspect_bytecode()` using `dis.Bytecode` and `__code__` (`co_varnames`, `co_stacksize`) |
| **Mini Language (Lab 9)** | `core_language.py` | `Lexer`, recursive-descent `Parser` (precedence: `()`, `* / // %`, `+ -`), AST nodes, `RuntimeEnvironment.execute()` & `fact(n)` |

## How to Run

From inside `pysmart/`:

```powershell
python main_app.py
```

Or from the parent directory:

```powershell
python pysmart/main_app.py
```

## Running Tests

```powershell
python -m unittest discover -s pysmart/tests -v
```

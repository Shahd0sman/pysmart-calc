"""Runtime custom function synthesis using validated exec() and 3-argument type() metaprogramming."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import keyword
import math
import time
from typing import Any, Callable

from core_language import RuntimeEnvironment, fact


_FORBIDDEN_AST_NODES = (
    ast.Import,
    ast.ImportFrom,
    ast.Global,
    ast.Nonlocal,
    ast.AsyncFunctionDef,
    ast.ClassDef,
)
_FORBIDDEN_CALL_NAMES = {"eval", "exec", "compile", "open", "__import__", "getattr", "setattr", "delattr"}


# Lab 7: Metaclass tracking dynamically created `type()` classes
class DynamicFunctionMeta(type):
    """Metaclass that automatically tracks every dynamically synthesized function class."""

    registry: dict[str, type] = {}

    def __new__(mcs, name: str, bases: tuple[type, ...], namespace: dict[str, Any]) -> type:
        cls = super().__new__(mcs, name, bases, namespace)
        if name != "DynamicFunctionBase":
            mcs.registry[name] = cls
        return cls


class DynamicFunctionBase(metaclass=DynamicFunctionMeta):
    """Base class inherited by dynamically created `type()` wrapper classes."""

    func_name: str = ""
    params: tuple[str, ...] = ()
    source_code: str = ""
    _impl: Callable[..., Any]

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self._impl(*args, **kwargs)

    @property
    def __code__(self) -> Any:
        return self._impl.__code__

    @property
    def __wrapped__(self) -> Callable[..., Any]:
        return self._impl

    def describe_metaprogramming(self) -> dict[str, Any]:
        cls = type(self)
        return {
            "class_name": cls.__name__,
            "metaclass": type(cls).__name__,
            "mro": [c.__name__ for c in cls.__mro__],
            "func_name": self.func_name,
            "params": self.params,
            "source_code": self.source_code,
        }

    def __repr__(self) -> str:
        sig = ", ".join(self.params)
        return f"<{type(self).__name__} {self.func_name}({sig})>"


def _validate_identifier(name: str, label: str) -> str:
    cleaned = name.strip()
    if not cleaned.isidentifier() or keyword.iskeyword(cleaned) or cleaned.startswith("__"):
        raise ValueError(f"Invalid {label} '{name}': must be a safe non-keyword Python identifier.")
    return cleaned


def _validate_safe_ast(source: str) -> None:
    """Ensure generated function source contains no unsafe imports, dunder access, or forbidden calls."""
    tree = ast.parse(source, mode="exec")
    for node in ast.walk(tree):
        if isinstance(node, _FORBIDDEN_AST_NODES):
            raise ValueError(f"Disallowed Python construct '{type(node).__name__}' in custom function.")
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError(f"Access to dunder attribute '{node.attr}' is not allowed.")
        if isinstance(node, ast.Name) and (node.id.startswith("__") or node.id in _FORBIDDEN_CALL_NAMES):
            raise ValueError(f"Use of restricted identifier '{node.id}' is not allowed.")


def _build_safe_namespace(extra_namespace: dict[str, Any] | None = None) -> dict[str, Any]:
    safe_builtins = {
        "abs": abs,
        "round": round,
        "min": min,
        "max": max,
        "pow": pow,
        "int": int,
        "float": float,
        "bool": bool,
        "sum": sum,
        "len": len,
        "range": range,
        "enumerate": enumerate,
    }
    ns: dict[str, Any] = {
        "__builtins__": safe_builtins,
        "math": math,
        "fact": fact,
        "sqrt": math.sqrt,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "log": math.log,
        "log10": math.log10,
        "exp": math.exp,
        "pi": math.pi,
        "e": math.e,
    }
    if extra_namespace:
        ns.update(extra_namespace)
    return ns


def build_function_source(name: str, params: list[str], body: str) -> str:
    """Format a Python function definition from name, parameter list, and expression or body."""
    fn_name = _validate_identifier(name, "function name")
    clean_params = [_validate_identifier(p, "parameter") for p in params]
    if len(set(clean_params)) != len(clean_params):
        raise ValueError("Duplicate parameter names are not allowed.")

    stripped = body.strip()
    if not stripped:
        raise ValueError("Function body cannot be empty.")

    lines = stripped.splitlines()
    if len(lines) == 1 and not stripped.startswith("return "):
        indented_body = f"    return {stripped}"
    else:
        indented_body = "\n".join(f"    {line}" for line in lines)

    param_sig = ", ".join(clean_params)
    return f"def {fn_name}({param_sig}):\n{indented_body}\n"


@dataclass
class CustomFunctionRecord:
    """Metadata and callable wrapper for a runtime-synthesized function."""

    name: str
    params: tuple[str, ...]
    source_code: str
    callable_target: Callable[..., Any]
    raw_function: Callable[..., Any]
    wrapper_instance: DynamicFunctionBase | None = None
    created_at: float = field(default_factory=time.time)


# Lab 7: Runtime function synthesis via validated `exec()` and optional `type()` class
def synthesize_custom_function(
    name: str,
    params: list[str],
    body: str,
    extra_namespace: dict[str, Any] | None = None,
    use_type_class: bool = True,
) -> CustomFunctionRecord:
    """Compile a validated function via `exec()` and optionally wrap it in a class created with `type()`."""
    fn_name = _validate_identifier(name, "function name")
    clean_params = tuple(_validate_identifier(p, "parameter") for p in params)
    source = build_function_source(fn_name, list(clean_params), body)
    _validate_safe_ast(source)

    namespace = _build_safe_namespace(extra_namespace)
    compiled = compile(source, f"<custom:{fn_name}>", "exec")
    exec(compiled, namespace, namespace)

    raw_fn = namespace.get(fn_name)
    if not callable(raw_fn):
        raise RuntimeError(f"exec() did not produce a callable named '{fn_name}'.")

    wrapper_instance: DynamicFunctionBase | None = None
    callable_target: Callable[..., Any] = raw_fn

    if use_type_class:
        pascal_name = "".join(part.capitalize() for part in fn_name.split("_") if part) or "Custom"
        class_name = f"Dynamic{pascal_name}Func"
        class_dict: dict[str, Any] = {
            "func_name": fn_name,
            "params": clean_params,
            "source_code": source,
            "_impl": staticmethod(raw_fn),
            "__doc__": f"Dynamically generated wrapper for {fn_name}({', '.join(clean_params)}).",
        }
        dynamic_cls = type(class_name, (DynamicFunctionBase,), class_dict)
        wrapper_instance = dynamic_cls()
        callable_target = wrapper_instance

    return CustomFunctionRecord(
        name=fn_name,
        params=clean_params,
        source_code=source,
        callable_target=callable_target,
        raw_function=raw_fn,
        wrapper_instance=wrapper_instance,
    )


def exec_function_snippet(source_code: str) -> tuple[str, Callable[..., Any]]:
    """Validate and `exec()` a small pasted `def ...` function snippet for bytecode inspection (Lab 7)."""
    cleaned = source_code.strip()
    if not cleaned:
        raise ValueError("Function snippet cannot be empty.")
    tree = ast.parse(cleaned, mode="exec")
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise ValueError("Paste a single Python `def function_name(...):` definition.")
    _validate_safe_ast(cleaned)
    fn_name = _validate_identifier(tree.body[0].name, "function name")
    namespace = _build_safe_namespace()
    compiled = compile(cleaned, f"<snippet:{fn_name}>", "exec")
    exec(compiled, namespace, namespace)
    fn = namespace.get(fn_name)
    if not callable(fn):
        raise RuntimeError(f"Failed to define function '{fn_name}'.")
    return fn_name, fn


class CustomFunctionRegistry:
    """Manages runtime custom functions and syncs them with a RuntimeEnvironment."""

    def __init__(self, runtime_env: RuntimeEnvironment | None = None) -> None:
        self._records: dict[str, CustomFunctionRecord] = {}
        self.runtime_env = runtime_env

    def create_and_register(
        self,
        name: str,
        params: list[str] | str,
        body: str,
        use_type_class: bool = True,
    ) -> CustomFunctionRecord:
        if isinstance(params, str):
            param_list = [p.strip() for p in params.split(",") if p.strip()]
        else:
            param_list = list(params)

        extra_ns: dict[str, Any] = {
            rec.name: rec.raw_function for rec in self._records.values()
        }
        record = synthesize_custom_function(
            name,
            param_list,
            body,
            extra_namespace=extra_ns,
            use_type_class=use_type_class,
        )
        self._records[record.name] = record

        if self.runtime_env is not None:
            self.runtime_env.register_function(
                record.name,
                record.callable_target,
                f"Custom ({', '.join(record.params)}) via exec()"
                + ("/type()" if use_type_class else ""),
            )
        return record

    def remove(self, name: str) -> bool:
        removed = self._records.pop(name, None) is not None
        if removed and self.runtime_env is not None:
            self.runtime_env.unregister_function(name)
        return removed

    def get(self, name: str) -> CustomFunctionRecord | None:
        return self._records.get(name)

    def list_records(self) -> list[CustomFunctionRecord]:
        return list(self._records.values())

"""Design patterns: @time_it, @log_activity, operation_counter closure, dispatch table, ABC, and Protocol."""

from __future__ import annotations

from abc import ABC, abstractmethod
from functools import wraps
from pathlib import Path
import time
from typing import Any, Callable, Protocol, runtime_checkable


ACTIVITY_LOG: list[str] = []
TIMING_LOG: list[dict[str, Any]] = []
BUTTON_ACTIONS: tuple[str, ...] = ("run", "undo", "clear", "export", "gc", "tax")


# Lab 5: Decorator measuring execution time in seconds via perf_counter()
def time_it(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator using time.perf_counter() to measure and store execution time (seconds)."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed_seconds = time.perf_counter() - start
            wrapper.last_elapsed = elapsed_seconds  # type: ignore[attr-defined]
            TIMING_LOG.append(
                {
                    "function": func.__qualname__,
                    "elapsed_seconds": elapsed_seconds,
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            if len(TIMING_LOG) > 200:
                del TIMING_LOG[0 : len(TIMING_LOG) - 200]

    wrapper.last_elapsed = 0.0  # type: ignore[attr-defined]
    return wrapper


# Lab 5: Decorator recording timestamped user actions into a log list
def log_activity(
    target: Callable[..., Any] | list[str] | None = None,
    *,
    action_name: str | None = None,
) -> Callable[..., Any]:
    """Decorator recording every user action with timestamp into a log list.

    Supports both `@log_activity` and `@log_activity(custom_list, action_name="...")`.
    """

    def make_decorator(log_list: list[str], label: str | None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            @wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                stamp = time.strftime("%Y-%m-%d %H:%M:%S")
                name = label or func.__name__
                arg_preview = _format_call_args(func.__name__, args, kwargs)
                entry = f"[{stamp}] {name}({arg_preview})" if arg_preview else f"[{stamp}] {name}"
                log_list.append(entry)
                return func(*args, **kwargs)

            return wrapper

        return decorator

    if callable(target):
        return make_decorator(ACTIVITY_LOG, action_name)(target)

    chosen_log = target if isinstance(target, list) else ACTIVITY_LOG
    return make_decorator(chosen_log, action_name)


def _format_call_args(func_name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    trimmed_args = args
    if args and hasattr(type(args[0]), func_name):
        trimmed_args = args[1:]
    parts = [repr(a)[:60] for a in trimmed_args]
    parts.extend(f"{k}={v!r}"[:60] for k, v in kwargs.items())
    return ", ".join(parts)


# Lab 5: Closure counter using nonlocal state
def operation_counter(initial: int = 0) -> tuple[Callable[[int], int], Callable[[], int]]:
    """Closure returning `(increment, get_count)` functions to count session operations."""
    count = initial

    def increment(step: int = 1) -> int:
        nonlocal count
        count += step
        return count

    def get_count() -> int:
        return count

    return increment, get_count


def inspect_closure_state(func: Callable[..., Any]) -> dict[str, Any]:
    """Inspect a closure function's free variables and current cell contents."""
    freevars = func.__code__.co_freevars
    cells = func.__closure__ or ()
    bindings = {name: cell.cell_contents for name, cell in zip(freevars, cells)}
    return {
        "function": func.__name__,
        "freevars": freevars,
        "cell_count": len(cells),
        "bindings": bindings,
    }


# Lab 6: Dispatch table mapping button names to handler callables (no if/elif)
def build_button_dispatch_table(
    handlers: dict[str, Callable[..., Any]],
) -> dict[str, Callable[..., Any]]:
    """Build and validate a dict mapping button names -> handler functions (no if/elif)."""
    missing = [name for name in BUTTON_ACTIONS if name not in handlers]
    if missing:
        raise ValueError(f"Missing button dispatch handlers for: {missing}")
    for name, fn in handlers.items():
        if not callable(fn):
            raise TypeError(f"Handler for '{name}' must be callable.")
    return dict(handlers)


def dispatch_button_action(
    dispatch_table: dict[str, Callable[..., Any]],
    action: str,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Invoke a button handler from the dispatch table without if/elif chains."""
    handler = dispatch_table.get(action)
    if handler is None:
        raise KeyError(f"Unknown dispatch action '{action}'.")
    return handler(*args, **kwargs)


class DispatchTable:
    """Dynamic dispatch table mapping operation/function names to Python callables."""

    def __init__(self) -> None:
        self._table: dict[str, tuple[Callable[..., Any], str]] = {}

    def register(self, name: str, func: Callable[..., Any], description: str = "") -> None:
        if not name or not callable(func):
            raise ValueError("Dispatch entry requires a non-empty name and callable.")
        doc = description or (func.__doc__.strip().splitlines()[0] if func.__doc__ else "")
        self._table[name] = (func, doc)

    def unregister(self, name: str) -> bool:
        return self._table.pop(name, None) is not None

    def has(self, name: str) -> bool:
        return name in self._table

    def get(self, name: str) -> Callable[..., Any]:
        if name not in self._table:
            raise KeyError(f"Operation '{name}' is not registered in dispatch table.")
        return self._table[name][0]

    def dispatch(self, name: str, *args: Any, **kwargs: Any) -> Any:
        return self.get(name)(*args, **kwargs)

    def list_entries(self) -> list[dict[str, str]]:
        return [
            {
                "name": name,
                "callable": getattr(fn, "__qualname__", repr(fn)),
                "description": desc,
            }
            for name, (fn, desc) in sorted(self._table.items())
        ]


# Lab 6: Abstract Base Class for storage handlers
class StorageHandler(ABC):
    """Abstract base class for persisting session/activity data."""

    @abstractmethod
    def save(self, data: Any) -> None:
        """Persist `data` to the backing storage medium."""


class TextFileStorage(StorageHandler):
    """Concrete StorageHandler that saves the activity log (or text data) to a .txt file."""

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)

    def save(self, data: Any) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, str):
            text = data
        elif isinstance(data, (list, tuple)):
            text = "\n".join(str(item) for item in data)
        else:
            text = str(data)
        self.file_path.write_text(text + ("\n" if text and not text.endswith("\n") else ""), encoding="utf-8")

    def read(self) -> str:
        if not self.file_path.exists():
            return ""
        return self.file_path.read_text(encoding="utf-8")


# Lab 6: Structural typing Protocol requiring format_output() -> str
@runtime_checkable
class Exportable(Protocol):
    """Structural typing protocol requiring `format_output() -> str`."""

    def format_output(self) -> str:
        """Return formatted string output for export or display."""

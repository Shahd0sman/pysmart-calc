"""Bytecode inspector, memory/GC helpers, and snapshot-based undo/redo."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
import dis
import gc
import io
import sys
import time
import types
from typing import Any


# Module-level snapshot history for standalone `snapshot()` / `undo()` helpers.
history: list[dict[str, Any]] = []


def sample_function(x: int | float, y: int | float) -> int | float:
    """Reference function from the lab for bytecode inspection."""
    total = x + y
    if total > 10:
        return total * 2
    return total - 2


# Lab 4: Memory identity (`id()`), GC collection, and deepcopy snapshots for undo
def memory_id(obj: Any) -> int:
    """Return the memory identity (`id(obj)`) of an object."""
    return id(obj)


def collect_garbage(generation: int = 2) -> int:
    """Run `gc.collect()` and return the number of collected unreachable objects."""
    if generation not in (0, 1, 2):
        raise ValueError("GC generation must be 0, 1, or 2.")
    return gc.collect(generation)


def snapshot(storage: dict[str, Any]) -> dict[str, Any]:
    """Deep-copy `storage` into `history` so later mutations never alias the snapshot (Lab 4)."""
    snap = copy.deepcopy(storage)
    history.append(snap)
    return copy.deepcopy(snap)


def undo() -> dict[str, Any]:
    """Restore the last snapshot from `history` without aliasing live storage (Lab 4)."""
    if not history:
        raise IndexError("Nothing to undo: snapshot history is empty.")
    last_snapshot = history.pop()
    return copy.deepcopy(last_snapshot)


@dataclass
class BytecodeInstruction:
    """Structured view of a single Python bytecode instruction."""

    offset: int
    opname: str
    argval: str
    argrepr: str
    starts_line: int | None


@dataclass
class BytecodeInspection:
    """Complete bytecode disassembly, structured OpCodes, and code-object metadata."""

    target_name: str
    formatted_report: str
    disassembly_text: str
    instructions: list[BytecodeInstruction]
    co_consts: tuple[Any, ...]
    co_varnames: tuple[str, ...]
    co_names: tuple[str, ...]
    co_freevars: tuple[str, ...]
    co_cellvars: tuple[str, ...]
    co_nlocals: int
    co_stacksize: int
    co_argcount: int
    closure_bindings: dict[str, Any]


def _resolve_code_and_closure(target: Any) -> tuple[str, types.CodeType, dict[str, Any]]:
    if isinstance(target, str):
        source = target.strip()
        if not source:
            raise ValueError("Cannot inspect empty source string.")
        try:
            code_obj = compile(source, "<sandbox_expr>", "eval")
        except SyntaxError:
            code_obj = compile(source, "<sandbox_exec>", "exec")
        return f"<source: {source[:40]}>", code_obj, {}

    if isinstance(target, types.CodeType):
        return target.co_name, target, {}

    unwrapped = getattr(target, "__wrapped__", target)
    closure_bindings: dict[str, Any] = {}

    if hasattr(unwrapped, "__code__"):
        code_obj = unwrapped.__code__
        cells = getattr(unwrapped, "__closure__", None) or ()
        for name, cell in zip(code_obj.co_freevars, cells):
            closure_bindings[name] = cell.cell_contents
        name = getattr(unwrapped, "__qualname__", code_obj.co_name)
        return name, code_obj, closure_bindings

    if callable(target) and hasattr(target, "__call__") and hasattr(target.__call__, "__code__"):
        call_fn = target.__call__
        code_obj = call_fn.__code__
        name = f"{type(target).__name__}.__call__"
        return name, code_obj, closure_bindings

    raise TypeError(f"Target {target!r} does not expose Python bytecode.")


def _format_bytecode_report(
    name: str,
    code_obj: types.CodeType,
    instructions: list[BytecodeInstruction],
) -> str:
    lines = [
        f"=== Bytecode Inspection: {name} ===",
        f"co_varnames : {code_obj.co_varnames}",
        f"co_stacksize: {code_obj.co_stacksize}",
        f"co_nlocals  : {code_obj.co_nlocals}",
        f"co_consts   : {code_obj.co_consts}",
        f"co_names    : {code_obj.co_names}",
        "",
        f"{'Offset':>6} | {'OpCode':<22} | {'Arg':<20} | {'Line'}",
        "-" * 62,
    ]
    for instr in instructions:
        arg_display = instr.argrepr or instr.argval
        line_display = "" if instr.starts_line is None else str(instr.starts_line)
        lines.append(
            f"{instr.offset:>6} | {instr.opname:<22} | {arg_display:<20} | {line_display}"
        )
    return "\n".join(lines)


# Lab 8: Bytecode inspection via `dis.Bytecode` and `__code__`
def inspect_bytecode_details(target: Any) -> BytecodeInspection:
    """Disassemble a function, callable, code object, or Python source string into structured data."""
    name, code_obj, closure_bindings = _resolve_code_and_closure(target)
    buf = io.StringIO()
    dis.dis(code_obj, file=buf)

    instructions: list[BytecodeInstruction] = []
    for instr in dis.Bytecode(code_obj):
        line_no = getattr(instr, "starts_line", None)
        if line_no is None:
            line_no = getattr(instr, "line_number", None)
        instructions.append(
            BytecodeInstruction(
                offset=instr.offset,
                opname=instr.opname,
                argval=repr(instr.argval),
                argrepr=instr.argrepr,
                starts_line=line_no,
            )
        )

    formatted_report = _format_bytecode_report(name, code_obj, instructions)
    return BytecodeInspection(
        target_name=name,
        formatted_report=formatted_report,
        disassembly_text=buf.getvalue(),
        instructions=instructions,
        co_consts=code_obj.co_consts,
        co_varnames=code_obj.co_varnames,
        co_names=code_obj.co_names,
        co_freevars=code_obj.co_freevars,
        co_cellvars=code_obj.co_cellvars,
        co_nlocals=code_obj.co_nlocals,
        co_stacksize=code_obj.co_stacksize,
        co_argcount=code_obj.co_argcount,
        closure_bindings=closure_bindings,
    )


def inspect_bytecode(func: Any) -> str:
    """Use `dis.Bytecode` and `__code__` to return a formatted OpCodes, co_varnames, and co_stacksize report."""
    return inspect_bytecode_details(func).formatted_report


# ==========================================
# SNAPSHOT & UNDO / REDO HELPERS
# ==========================================
@dataclass
class EnvironmentSnapshot:
    """Deep-copied snapshot of runtime environment state."""

    label: str
    state: dict[str, Any]
    memory_bytes: int
    timestamp: float = field(default_factory=time.time)


class UndoManager:
    """Manages deep-copied environment snapshots for reliable undo/redo."""

    def __init__(self, max_history: int = 50) -> None:
        self._undo_stack: list[EnvironmentSnapshot] = []
        self._redo_stack: list[EnvironmentSnapshot] = []
        self._max_history = max_history

    def _estimate_size(self, state: dict[str, Any]) -> int:
        total = sys.getsizeof(state)
        for key, val in state.items():
            total += sys.getsizeof(key) + sys.getsizeof(val)
        return total

    def push_snapshot(self, state: dict[str, Any], label: str = "execution") -> EnvironmentSnapshot:
        copied = copy.deepcopy(state)
        snap = EnvironmentSnapshot(
            label=label,
            state=copied,
            memory_bytes=self._estimate_size(copied),
        )
        self._undo_stack.append(snap)
        if len(self._undo_stack) > self._max_history:
            del self._undo_stack[0]
        self._redo_stack.clear()
        return snap

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def undo(self, current_state: dict[str, Any]) -> dict[str, Any]:
        if not self._undo_stack:
            raise IndexError("Nothing to undo.")
        current_copy = copy.deepcopy(current_state)
        self._redo_stack.append(
            EnvironmentSnapshot(
                label="redo-point",
                state=current_copy,
                memory_bytes=self._estimate_size(current_copy),
            )
        )
        previous = self._undo_stack.pop()
        return copy.deepcopy(previous.state)

    def redo(self, current_state: dict[str, Any]) -> dict[str, Any]:
        if not self._redo_stack:
            raise IndexError("Nothing to redo.")
        current_copy = copy.deepcopy(current_state)
        self._undo_stack.append(
            EnvironmentSnapshot(
                label="undo-point",
                state=current_copy,
                memory_bytes=self._estimate_size(current_copy),
            )
        )
        nxt = self._redo_stack.pop()
        return copy.deepcopy(nxt.state)

    @property
    def undo_depth(self) -> int:
        return len(self._undo_stack)

    @property
    def redo_depth(self) -> int:
        return len(self._redo_stack)

    def history_summary(self) -> list[dict[str, Any]]:
        return [
            {
                "index": idx,
                "label": snap.label,
                "var_count": len(snap.state),
                "memory_bytes": snap.memory_bytes,
                "timestamp": snap.timestamp,
            }
            for idx, snap in enumerate(self._undo_stack)
        ]

    def clear(self) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()


def compare_shallow_vs_deep(nested_data: dict[str, Any]) -> dict[str, Any]:
    """Illustrate shallow copy vs deep copy object identity (`id()`)."""
    shallow = copy.copy(nested_data)
    deep = copy.deepcopy(nested_data)
    nested_keys = [k for k, v in nested_data.items() if isinstance(v, (list, dict, set))]
    comparisons = {}
    for key in nested_keys:
        comparisons[key] = {
            "original_id": hex(memory_id(nested_data[key])),
            "shallow_id": hex(memory_id(shallow[key])),
            "deep_id": hex(memory_id(deep[key])),
            "shallow_shares_ref": nested_data[key] is shallow[key],
            "deep_shares_ref": nested_data[key] is deep[key],
        }
    return {
        "outer_original_id": hex(memory_id(nested_data)),
        "outer_shallow_id": hex(memory_id(shallow)),
        "outer_deep_id": hex(memory_id(deep)),
        "nested_comparisons": comparisons,
    }


# ==========================================
# MEMORY & GC HELPERS
# ==========================================
@dataclass
class VariableMemoryInfo:
    """Memory-management telemetry for a single variable binding."""

    name: str
    value_repr: str
    type_name: str
    mem_id_hex: str
    size_bytes: int
    ref_count: int


def inspect_variables_memory(storage: dict[str, Any]) -> list[VariableMemoryInfo]:
    """Return memory identity, size, and reference counts for environment variables."""
    results: list[VariableMemoryInfo] = []
    for name, value in sorted(storage.items()):
        raw_refs = sys.getrefcount(value)
        adjusted_refs = max(1, raw_refs - 2)
        results.append(
            VariableMemoryInfo(
                name=name,
                value_repr=repr(value),
                type_name=type(value).__name__,
                mem_id_hex=hex(memory_id(value)),
                size_bytes=sys.getsizeof(value),
                ref_count=adjusted_refs,
            )
        )
    return results


def get_gc_status() -> dict[str, Any]:
    """Return current Python garbage collector counters, thresholds, and tracked object count."""
    return {
        "enabled": gc.isenabled(),
        "counts": gc.get_count(),
        "thresholds": gc.get_threshold(),
        "tracked_objects": len(gc.get_objects()),
        "stats": gc.get_stats(),
    }


def run_gc_collect(generation: int = 2) -> dict[str, Any]:
    """Trigger garbage collection via `collect_garbage()` and report reclaimed metrics."""
    before_count = len(gc.get_objects())
    counts_before = gc.get_count()
    collected = collect_garbage(generation)
    after_count = len(gc.get_objects())
    return {
        "generation": generation,
        "collected": collected,
        "before_objects": before_count,
        "after_objects": after_count,
        "counts_before": counts_before,
        "counts_after": gc.get_count(),
    }


def demonstrate_reference_cycle() -> dict[str, Any]:
    """Create an isolated reference cycle and reclaim it via `collect_garbage()`."""

    class _CycleNode:
        def __init__(self, label: str) -> None:
            self.label = label
            self.partner: _CycleNode | None = None

    collect_garbage()
    counts_before = gc.get_count()

    node_a = _CycleNode("A")
    node_b = _CycleNode("B")
    node_a.partner = node_b
    node_b.partner = node_a
    ref_a = sys.getrefcount(node_a) - 1
    ref_b = sys.getrefcount(node_b) - 1

    del node_a
    del node_b

    reclaimed = collect_garbage()
    return {
        "node_a_refs_before_del": ref_a,
        "node_b_refs_before_del": ref_b,
        "counts_before_collect": counts_before,
        "objects_reclaimed": reclaimed,
        "counts_after_collect": gc.get_count(),
    }

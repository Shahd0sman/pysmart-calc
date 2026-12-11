"""Session and variable reports structurally implementing the Exportable Protocol."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

from core_language import RuntimeEnvironment
from inspector import VariableMemoryInfo, get_gc_status, inspect_variables_memory
from patterns import ACTIVITY_LOG, Exportable, StorageHandler


# Lab 6: Structurally implements `Exportable` Protocol via `format_output()`
@dataclass
class VariableSummary:
    """Summary of a single variable's value and memory footprint (implements Exportable)."""

    name: str
    value: Any
    type_name: str
    mem_id_hex: str
    size_bytes: int
    ref_count: int

    @classmethod
    def from_memory_info(cls, info: VariableMemoryInfo, raw_value: Any) -> VariableSummary:
        return cls(
            name=info.name,
            value=raw_value,
            type_name=info.type_name,
            mem_id_hex=info.mem_id_hex,
            size_bytes=info.size_bytes,
            ref_count=info.ref_count,
        )

    def format_output(self) -> str:
        return (
            f"{self.name} = {self.value!r} "
            f"[{self.type_name} | id={self.mem_id_hex} | {self.size_bytes}B | refs={self.ref_count}]"
        )

    def export_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value if isinstance(self.value, (int, float, str, bool, type(None))) else repr(self.value),
            "type": self.type_name,
            "memory_id": self.mem_id_hex,
            "size_bytes": self.size_bytes,
            "ref_count": self.ref_count,
        }


# Lab 6: Session report implementing `Exportable` Protocol (`format_output()`)
class SessionReport:
    """Comprehensive sandbox session report (structurally implements Exportable)."""

    def __init__(
        self,
        runtime_env: RuntimeEnvironment,
        custom_function_names: list[str] | None = None,
        undo_depth: int = 0,
        redo_depth: int = 0,
    ) -> None:
        self.generated_at = time.strftime("%Y-%m-%d %H:%M:%S")
        self.execution_count: int = runtime_env.get_op_count()
        self.history_items: list[dict[str, Any]] = [
            {
                "execution": rec.execution_number,
                "source": rec.source,
                "result": repr(rec.value),
                "elapsed_seconds": round(rec.elapsed_seconds, 6),
            }
            for rec in runtime_env.history
        ]
        mem_infos = inspect_variables_memory(runtime_env.storage)
        self.variable_summaries: list[VariableSummary] = [
            VariableSummary.from_memory_info(info, runtime_env.storage[info.name])
            for info in mem_infos
        ]
        self.custom_function_names = list(custom_function_names or [])
        self.undo_depth = undo_depth
        self.redo_depth = redo_depth
        self.gc_status = get_gc_status()

    def format_output(self) -> str:
        lines = [
            "=== PySmart Calc & Code Sandbox Session Report ===",
            f"Generated At      : {self.generated_at}",
            f"Session Operations: {self.execution_count} (operation_counter closure)",
            f"Undo / Redo Depth : {self.undo_depth} / {self.redo_depth}",
            f"GC Counts         : {self.gc_status['counts']} (tracked={self.gc_status['tracked_objects']})",
            f"Custom Functions  : {', '.join(self.custom_function_names) if self.custom_function_names else '(none)'}",
            "",
            "--- Variables ---",
        ]
        if self.variable_summaries:
            for var_summary in self.variable_summaries:
                lines.append("  " + var_summary.format_output())
        else:
            lines.append("  (none)")

        lines.append("")
        lines.append("--- Recent Executions ---")
        if self.history_items:
            for item in self.history_items[-10:]:
                lines.append(
                    f"  #{item['execution']}: {item['source']!r} -> {item['result']} ({item['elapsed_seconds']}s)"
                )
        else:
            lines.append("  (none)")

        lines.append("")
        lines.append("--- Recent Activity Log ---")
        if ACTIVITY_LOG:
            for entry in ACTIVITY_LOG[-10:]:
                lines.append(f"  {entry}")
        else:
            lines.append("  (empty)")
        return "\n".join(lines)

    def export_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "execution_count": self.execution_count,
            "undo_depth": self.undo_depth,
            "redo_depth": self.redo_depth,
            "custom_functions": self.custom_function_names,
            "gc_status": {
                "enabled": self.gc_status["enabled"],
                "counts": list(self.gc_status["counts"]),
                "thresholds": list(self.gc_status["thresholds"]),
                "tracked_objects": self.gc_status["tracked_objects"],
            },
            "variables": [vs.export_dict() for vs in self.variable_summaries],
            "executions": self.history_items,
        }


def render_exportable(item: Exportable) -> str:
    """Accept any object satisfying the Exportable protocol and return its formatted output."""
    if not isinstance(item, Exportable):
        raise TypeError(f"Object of type {type(item).__name__} does not satisfy Exportable protocol.")
    return item.format_output()


def persist_exportable(item: Exportable, handler: StorageHandler) -> None:
    """Save an Exportable object's formatted output using any StorageHandler ABC."""
    if not isinstance(item, Exportable):
        raise TypeError(f"Object of type {type(item).__name__} does not satisfy Exportable protocol.")
    handler.save(item.format_output())

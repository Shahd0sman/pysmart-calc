"""Tkinter GUI + wiring for PySmart Calc & Code Sandbox (presentation layer only)."""

from __future__ import annotations

from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

# Ensure sibling modules inside `pysmart/` resolve regardless of working directory.
_PACKAGE_DIR = Path(__file__).resolve().parent
if str(_PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(_PACKAGE_DIR))

from core_language import Interpreter, RuntimeEnvironment, fact  # noqa: E402
from custom_functions import CustomFunctionRegistry, exec_function_snippet  # noqa: E402
from inspector import (  # noqa: E402
    collect_garbage,
    compare_shallow_vs_deep,
    demonstrate_reference_cycle,
    get_gc_status,
    history as snapshot_history,
    inspect_bytecode,
    inspect_variables_memory,
    memory_id,
    sample_function,
    snapshot,
    undo,
)
from patterns import (  # noqa: E402
    ACTIVITY_LOG,
    TIMING_LOG,
    Exportable,
    StorageHandler,
    TextFileStorage,
    build_button_dispatch_table,
    dispatch_button_action,
    inspect_closure_state,
    log_activity,
    time_it,
)
from reports import SessionReport, VariableSummary, persist_exportable  # noqa: E402


DEFAULT_CODE = "tax = 0.14\nprice = 500\ntotal = price + (price * tax)"

SANDBOX_PRESETS: dict[str, str] = {
    "Tax & Total": DEFAULT_CODE,
    "Variables & Math": "x = 10\ny = x * 2\nz = y + 5",
    "Factorial & Powers": "n = 6\nf = fact(n)\np = 2 ** 10\nf + p",
    "Geometry": "a = 3\nb = 4\nh = sqrt(a ** 2 + b ** 2)",
}


class PySmartApp:
    """Three-tier Tkinter desktop UI wiring backend services without business logic."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PySmart Calc & Code Sandbox")
        self.root.geometry("1160x840")
        self.root.minsize(960, 700)

        # Backend state & services
        snapshot_history.clear()
        self.env = RuntimeEnvironment()
        self.custom_registry = CustomFunctionRegistry(runtime_env=self.env)
        self.text_storage: StorageHandler = TextFileStorage(_PACKAGE_DIR / "exported_report.txt")
        self.last_gc_collected: int | None = None

        # Lab 6: Dispatch table mapping action names -> handler functions (no if/elif chains)
        self.button_dispatch: dict[str, Callable[[], None]] = build_button_dispatch_table(
            {
                "run": self._on_run,
                "undo": self._on_undo,
                "clear": self._on_clear,
                "export": self._on_export_report,
                "gc": self._on_clean_memory,
                "tax": self._on_apply_tax,
            }
        )

        self._configure_styles()
        self._build_top_section()
        self._build_middle_section()
        self._build_bottom_internals_panel()
        self._build_status_bar()
        self._refresh_all_views()

    def _trigger(self, action_name: str) -> None:
        dispatch_button_action(self.button_dispatch, action_name)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self.root.configure(bg="#1e2430")
        style.configure("TFrame", background="#1e2430")
        style.configure("Card.TFrame", background="#252d3d")
        style.configure("TLabel", background="#1e2430", foreground="#e6edf3", font=("Segoe UI", 10))
        style.configure("Section.TLabel", background="#252d3d", foreground="#93c5fd", font=("Segoe UI", 10, "bold"))
        style.configure("Status.TLabel", background="#161b24", foreground="#9be9a8", font=("Consolas", 10, "bold"))
        style.configure("TButton", font=("Segoe UI", 9), padding=5)
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"), padding=5)
        style.configure("TNotebook", background="#1e2430")
        style.configure("TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=(10, 4))
        style.configure("Treeview", background="#181d27", fieldbackground="#181d27", foreground="#e6edf3", font=("Consolas", 9), rowheight=22)
        style.configure("Treeview.Heading", background="#2a3244", foreground="#cbd5e1", font=("Segoe UI", 9, "bold"))

    # ==========================================
    # 1. TOP SECTION: Multi-line input + action buttons
    # ==========================================
    def _build_top_section(self) -> None:
        top = ttk.Frame(self.root, style="Card.TFrame", padding=10)
        top.pack(fill="x", padx=10, pady=(10, 6))

        header_row = ttk.Frame(top, style="Card.TFrame")
        header_row.pack(fill="x", pady=(0, 6))
        ttk.Label(header_row, text="Code & Calculator Input (multi-line)", style="Section.TLabel").pack(side="left")

        self.preset_var = tk.StringVar(value="Tax & Total")
        preset_combo = ttk.Combobox(
            header_row,
            textvariable=self.preset_var,
            values=list(SANDBOX_PRESETS.keys()),
            state="readonly",
            width=20,
        )
        preset_combo.pack(side="right")
        preset_combo.bind("<<ComboboxSelected>>", self._on_preset_selected)
        ttk.Label(header_row, text="Preset:", background="#252d3d").pack(side="right", padx=(0, 6))

        self.input_text = tk.Text(
            top,
            height=4,
            bg="#141922",
            fg="#e6edf3",
            insertbackground="#7cc4ff",
            font=("Consolas", 11),
            relief="flat",
            padx=8,
            pady=6,
        )
        self.input_text.pack(fill="x", pady=(0, 8))
        self.input_text.insert("1.0", DEFAULT_CODE)

        btn_bar = ttk.Frame(top, style="Card.TFrame")
        btn_bar.pack(fill="x")

        ttk.Button(btn_bar, text="Run", style="Accent.TButton", command=lambda: self._trigger("run")).pack(
            side="left", padx=(0, 4)
        )
        self.undo_btn = ttk.Button(btn_bar, text="Undo (0)", command=lambda: self._trigger("undo"))
        self.undo_btn.pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Clear", command=lambda: self._trigger("clear")).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Tax (+14%)", command=lambda: self._trigger("tax")).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Clean Memory (GC)", command=lambda: self._trigger("gc")).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Create Custom Function", command=self._on_focus_custom_fn).pack(side="left", padx=4)

        self.report_choice_var = tk.StringVar(value="SessionReport")
        ttk.Button(btn_bar, text="Export Report", style="Accent.TButton", command=lambda: self._trigger("export")).pack(
            side="right", padx=(4, 0)
        )
        ttk.Combobox(
            btn_bar,
            textvariable=self.report_choice_var,
            values=["SessionReport", "VariableSummary"],
            state="readonly",
            width=16,
        ).pack(side="right", padx=4)

    # ==========================================
    # 2. MIDDLE SECTION: Results/Log + Variables side panel
    # ==========================================
    def _build_middle_section(self) -> None:
        mid = ttk.PanedWindow(self.root, orient="horizontal")
        mid.pack(fill="both", expand=True, padx=10, pady=4)

        log_frame = ttk.Frame(mid, style="Card.TFrame", padding=8)
        vars_frame = ttk.Frame(mid, style="Card.TFrame", padding=8)
        mid.add(log_frame, weight=3)
        mid.add(vars_frame, weight=2)

        ttk.Label(log_frame, text="Results & Execution Log", style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.log_text = tk.Text(
            log_frame,
            height=9,
            bg="#11151d",
            fg="#c9d1d9",
            font=("Consolas", 10),
            relief="flat",
            state="disabled",
            padx=8,
            pady=6,
        )
        self.log_text.pack(fill="both", expand=True)

        ttk.Label(vars_frame, text="Current Variables", style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.var_tree = ttk.Treeview(vars_frame, columns=("name", "value", "type"), show="headings", height=9)
        for col, title, width in [("name", "Variable", 100), ("value", "Value", 150), ("type", "Type", 75)]:
            self.var_tree.heading(col, text=title)
            self.var_tree.column(col, width=width, anchor="w")
        self.var_tree.pack(fill="both", expand=True)

    # ==========================================
    # 3. BOTTOM SECTION: Developer & Internals Panel
    # ==========================================
    def _build_bottom_internals_panel(self) -> None:
        bottom = ttk.Frame(self.root, style="Card.TFrame", padding=8)
        bottom.pack(fill="both", expand=True, padx=10, pady=(4, 6))

        ttk.Label(bottom, text="Developer & Internals Panel", style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.internals_notebook = ttk.Notebook(bottom)
        self.internals_notebook.pack(fill="both", expand=True)

        self._build_bytecode_tab()
        self._build_memory_tab()
        self._build_custom_functions_tab()
        self._build_ast_patterns_tab()

    def _build_bytecode_tab(self) -> None:
        tab = ttk.Frame(self.internals_notebook, padding=8)
        self.internals_notebook.add(tab, text="Bytecode Inspector")

        top_row = ttk.Frame(tab)
        top_row.pack(fill="x", pady=(0, 6))
        ttk.Label(top_row, text="Function:").pack(side="left", padx=(0, 6))
        self.bc_target_var = tk.StringVar(value="Interpreter.visit_BinOp")
        self.bc_combo = ttk.Combobox(top_row, textvariable=self.bc_target_var, state="readonly", width=28)
        self.bc_combo.pack(side="left", padx=(0, 6))
        ttk.Button(top_row, text="Inspect Bytecode", style="Accent.TButton", command=self._on_inspect_target).pack(
            side="left"
        )

        pane = ttk.PanedWindow(tab, orient="horizontal")
        pane.pack(fill="both", expand=True)

        snippet_frame = ttk.Frame(pane)
        output_frame = ttk.Frame(pane)
        pane.add(snippet_frame, weight=2)
        pane.add(output_frame, weight=3)

        ttk.Label(snippet_frame, text="Paste Python Function & exec() it:").pack(anchor="w", pady=(0, 4))
        self.bc_snippet_text = tk.Text(
            snippet_frame,
            height=7,
            bg="#141922",
            fg="#e6edf3",
            insertbackground="#7cc4ff",
            font=("Consolas", 9),
            relief="flat",
            padx=6,
            pady=4,
        )
        self.bc_snippet_text.pack(fill="both", expand=True, pady=(0, 4))
        self.bc_snippet_text.insert("1.0", "def square(n):\n    return n * n")
        ttk.Button(snippet_frame, text="exec() & Inspect Snippet", command=self._on_exec_and_inspect_snippet).pack(
            anchor="e"
        )

        self.bc_output_text = tk.Text(
            output_frame,
            height=9,
            bg="#11151d",
            fg="#a5d6ff",
            font=("Consolas", 9),
            relief="flat",
            state="disabled",
            padx=8,
            pady=6,
        )
        self.bc_output_text.pack(fill="both", expand=True)

    def _build_memory_tab(self) -> None:
        tab = ttk.Frame(self.internals_notebook, padding=8)
        self.internals_notebook.add(tab, text="Memory")

        actions = ttk.Frame(tab)
        actions.pack(fill="x", pady=(0, 6))
        ttk.Button(actions, text="Clean Memory (GC)", command=lambda: self._trigger("gc")).pack(side="left", padx=(0, 4))
        ttk.Button(actions, text="Demo Reference Cycle", command=self._on_demo_cycle).pack(side="left", padx=4)
        ttk.Button(actions, text="Shallow vs Deep Copy", command=self._on_demo_copy).pack(side="left", padx=4)

        self.memory_text = tk.Text(
            tab,
            height=9,
            bg="#11151d",
            fg="#d2e0ff",
            font=("Consolas", 9),
            relief="flat",
            state="disabled",
            padx=8,
            pady=6,
        )
        self.memory_text.pack(fill="both", expand=True)

    def _build_custom_functions_tab(self) -> None:
        tab = ttk.Frame(self.internals_notebook, padding=8)
        self.internals_notebook.add(tab, text="Custom Functions")

        form = ttk.Frame(tab)
        form.pack(fill="x", pady=(0, 6))

        ttk.Label(form, text="Name:").grid(row=0, column=0, sticky="w", padx=3)
        self.fn_name_var = tk.StringVar(value="double")
        ttk.Entry(form, textvariable=self.fn_name_var, width=14, font=("Consolas", 9)).grid(row=0, column=1, padx=3)

        ttk.Label(form, text="Params:").grid(row=0, column=2, sticky="w", padx=3)
        self.fn_params_var = tk.StringVar(value="x")
        ttk.Entry(form, textvariable=self.fn_params_var, width=14, font=("Consolas", 9)).grid(row=0, column=3, padx=3)

        ttk.Label(form, text="Body:").grid(row=0, column=4, sticky="w", padx=3)
        self.fn_body_var = tk.StringVar(value="x * 2")
        ttk.Entry(form, textvariable=self.fn_body_var, width=26, font=("Consolas", 9)).grid(
            row=0, column=5, sticky="ew", padx=3
        )

        self.use_type_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="type() class", variable=self.use_type_var).grid(row=0, column=6, padx=4)
        ttk.Button(form, text="Create", style="Accent.TButton", command=self._on_create_custom_function).grid(
            row=0, column=7, padx=3
        )
        form.columnconfigure(5, weight=1)

        self.fn_tree = ttk.Treeview(tab, columns=("name", "params", "cls", "source"), show="headings", height=5)
        for col, title, width in [
            ("name", "Function", 100),
            ("params", "Params", 100),
            ("cls", "Class (type)", 150),
            ("source", "Definition", 360),
        ]:
            self.fn_tree.heading(col, text=title)
            self.fn_tree.column(col, width=width, anchor="w")
        self.fn_tree.pack(fill="both", expand=True)

    def _build_ast_patterns_tab(self) -> None:
        tab = ttk.Frame(self.internals_notebook, padding=8)
        self.internals_notebook.add(tab, text="AST & Patterns")

        self.patterns_text = tk.Text(
            tab,
            height=9,
            bg="#11151d",
            fg="#c9d1d9",
            font=("Consolas", 9),
            relief="flat",
            state="disabled",
            padx=8,
            pady=6,
        )
        self.patterns_text.pack(fill="both", expand=True)

    # ==========================================
    # STATUS BAR (Closure counter)
    # ==========================================
    def _build_status_bar(self) -> None:
        status = tk.Frame(self.root, bg="#161b24", padx=12, pady=6)
        status.pack(fill="x", side="bottom")

        self.status_counter_var = tk.StringVar(value="Operations: 0")
        ttk.Label(status, textvariable=self.status_counter_var, style="Status.TLabel").pack(side="left")

        self.status_info_var = tk.StringVar(value="Ready")
        ttk.Label(status, textvariable=self.status_info_var, background="#161b24", foreground="#cbd5e1").pack(
            side="right"
        )

    # ==========================================
    # EVENT HANDLERS (WIRING ONLY)
    # ==========================================
    def _on_preset_selected(self, _event: Any = None) -> None:
        self.input_text.delete("1.0", tk.END)
        self.input_text.insert("1.0", SANDBOX_PRESETS.get(self.preset_var.get(), ""))

    def _on_focus_custom_fn(self) -> None:
        self.internals_notebook.select(2)

    @log_activity
    @time_it
    def _run_pipeline(self, code: str) -> Any:
        # Run flow: take snapshot -> execute -> return value
        snapshot(self.env.storage)
        return self.env.execute(code)

    def _on_run(self) -> None:
        code = self.input_text.get("1.0", tk.END).strip()
        if not code:
            return
        try:
            result = self._run_pipeline(code)
        except Exception as exc:
            # Restore unused snapshot cleanly if execution fails.
            if snapshot_history:
                self.env.restore_state(undo())
            self._append_log(f">>> {code}\n[Error] {type(exc).__name__}: {exc}\n")
            self.status_info_var.set(f"Error: {type(exc).__name__}")
            return

        elapsed_s = getattr(self._run_pipeline, "last_elapsed", 0.0)
        self._append_log(f">>> {code}\nResult: {result!r} [executed in {elapsed_s:.5f} s]\n")
        self.status_info_var.set(f"Last run executed in {elapsed_s:.5f} s")
        self._refresh_all_views()

    @log_activity
    def _on_undo(self) -> None:
        if not snapshot_history:
            self.status_info_var.set("Nothing to undo")
            return
        self.env.restore_state(undo())
        self._append_log("[Undo] Restored previous snapshot from history.\n")
        self.status_info_var.set("Restored snapshot")
        self._refresh_all_views()

    @log_activity
    def _on_clear(self) -> None:
        snapshot(self.env.storage)
        self.env.clear_variables(keep_constants=True)
        self._append_log("[Clear] Cleared user variables.\n")
        self.status_info_var.set("Variables cleared")
        self._refresh_all_views()

    @log_activity
    def _on_apply_tax(self) -> None:
        code = self.input_text.get("1.0", tk.END).strip()
        if not code:
            return
        self.input_text.insert(tk.END, "\ntaxed_result = total * 1.14" if "total" in code else "\ntaxed_result = 0")
        self._on_run()

    @log_activity
    def _on_clean_memory(self) -> None:
        self.last_gc_collected = collect_garbage()
        self._append_log(f"[GC] collect_garbage() reclaimed {self.last_gc_collected} object(s).\n")
        self.status_info_var.set(f"GC collected {self.last_gc_collected} object(s)")
        self._refresh_memory_panel()

    @log_activity
    def _on_export_report(self) -> None:
        choice = self.report_choice_var.get()
        exportable: Exportable
        if choice == "VariableSummary":
            mem_list = inspect_variables_memory(self.env.storage)
            if not mem_list:
                messagebox.showinfo("Export Report", "No variables to summarize.")
                return
            info = mem_list[0]
            exportable = VariableSummary.from_memory_info(info, self.env.storage[info.name])
        else:
            exportable = SessionReport(
                runtime_env=self.env,
                custom_function_names=[r.name for r in self.custom_registry.list_records()],
                undo_depth=len(snapshot_history),
            )

        persist_exportable(exportable, self.text_storage)
        self._append_log(f"[Export] Wrote {type(exportable).__name__} via {type(self.text_storage).__name__}.\n")
        self.status_info_var.set(f"Exported {type(exportable).__name__} to exported_report.txt")
        self._refresh_patterns_panel()

    def _on_inspect_target(self) -> None:
        target = self._resolve_bytecode_target(self.bc_target_var.get())
        if target is None:
            return
        self._set_text_widget(self.bc_output_text, inspect_bytecode(target))

    def _on_exec_and_inspect_snippet(self) -> None:
        snippet = self.bc_snippet_text.get("1.0", tk.END)
        try:
            fn_name, fn = exec_function_snippet(snippet)
        except Exception as exc:
            messagebox.showerror("Snippet exec() Error", str(exc))
            return
        self._set_text_widget(self.bc_output_text, inspect_bytecode(fn))
        self.status_info_var.set(f"exec()'d and inspected {fn_name}()")

    def _on_create_custom_function(self) -> None:
        try:
            rec = self.custom_registry.create_and_register(
                self.fn_name_var.get(),
                self.fn_params_var.get(),
                self.fn_body_var.get(),
                use_type_class=self.use_type_var.get(),
            )
        except Exception as exc:
            messagebox.showerror("Custom Function Error", str(exc))
            return
        self._append_log(f"[Meta] Registered {rec.name}({', '.join(rec.params)}).\n")
        self.bc_target_var.set(rec.name)
        self._refresh_all_views()

    def _on_demo_cycle(self) -> None:
        res = demonstrate_reference_cycle()
        self.last_gc_collected = res["objects_reclaimed"]
        self._refresh_memory_panel(extra=f"Reference Cycle Demo reclaimed {res['objects_reclaimed']} objects.")

    def _on_demo_copy(self) -> None:
        comp = compare_shallow_vs_deep({"items": [1, 2, 3]})
        info = comp["nested_comparisons"]["items"]
        self._refresh_memory_panel(
            extra=f"Shallow shares ref: {info['shallow_shares_ref']} | Deep shares ref: {info['deep_shares_ref']}"
        )

    # ==========================================
    # VIEW REFRESH HELPERS
    # ==========================================
    def _resolve_bytecode_target(self, name: str) -> Any:
        builtins_map: dict[str, Any] = {
            "Interpreter.visit_BinOp": Interpreter.visit_BinOp,
            "fact": fact,
            "sample_function": sample_function,
            "RuntimeEnvironment.execute": self.env.execute,
        }
        if name in builtins_map:
            return builtins_map[name]
        rec = self.custom_registry.get(name)
        return rec.callable_target if rec is not None else None

    def _refresh_all_views(self) -> None:
        self.status_counter_var.set(f"Operations: {self.env.get_op_count()}")
        self.undo_btn.configure(text=f"Undo ({len(snapshot_history)})")

        # Update Variables panel
        self.var_tree.delete(*self.var_tree.get_children())
        for name, val in sorted(self.env.storage.items()):
            self.var_tree.insert("", "end", values=(name, repr(val), type(val).__name__))

        # Update Custom Functions table & Bytecode dropdown
        self.fn_tree.delete(*self.fn_tree.get_children())
        custom_names: list[str] = []
        for rec in self.custom_registry.list_records():
            custom_names.append(rec.name)
            cls_name = type(rec.wrapper_instance).__name__ if rec.wrapper_instance is not None else "(plain fn)"
            self.fn_tree.insert("", "end", values=(rec.name, ", ".join(rec.params), cls_name, rec.source_code.strip()))

        targets = ["Interpreter.visit_BinOp", "fact", "sample_function", "RuntimeEnvironment.execute"] + custom_names
        self.bc_combo.configure(values=targets)
        if self.bc_target_var.get() not in targets:
            self.bc_target_var.set("Interpreter.visit_BinOp")

        self._on_inspect_target()
        self._refresh_memory_panel()
        self._refresh_patterns_panel()

    def _refresh_memory_panel(self, extra: str = "") -> None:
        gc_info = get_gc_status()
        storage_id = memory_id(self.env.storage)
        mem_rows = inspect_variables_memory(self.env.storage)
        lines = [
            f"id(runtime.storage) : {storage_id} ({hex(storage_id)})",
            f"Snapshot history len: {len(snapshot_history)}",
            f"Last GC collected   : {self.last_gc_collected if self.last_gc_collected is not None else '(not run yet)'}",
            f"GC counts / tracked : {gc_info['counts']} / {gc_info['tracked_objects']} objects",
        ]
        if extra:
            lines.append(f"Note                : {extra}")
        lines.append("")
        lines.append("--- Variable Memory Telemetry ---")
        for m in mem_rows:
            lines.append(f"  {m.name:<10} = {m.value_repr:<14} | {m.type_name:<6} | {m.mem_id_hex} | {m.size_bytes}B | refs={m.ref_count}")
        self._set_text_widget(self.memory_text, "\n".join(lines))

    def _refresh_patterns_panel(self) -> None:
        closure_info = inspect_closure_state(self.env.increment_op)
        ast_block = self.env.history[-1].ast_text if self.env.history else "(run code to inspect AST)"
        timings = [f"  {t['function']}: {t['elapsed_seconds']:.6f} s" for t in TIMING_LOG[-4:]]
        logs = ACTIVITY_LOG[-5:]
        lines = [
            "=== Latest Parsed AST ===",
            ast_block,
            "",
            "=== Closure (operation_counter) & @time_it / @log_activity ===",
            f"Closure bindings: {closure_info['bindings']} | Dispatch keys: {list(self.button_dispatch.keys())}",
            *timings,
            *logs,
        ]
        self._set_text_widget(self.patterns_text, "\n".join(lines))

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state="disabled")

    def _set_text_widget(self, widget: tk.Text, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.configure(state="disabled")


def main() -> None:
    """Launch the PySmart Calc & Code Sandbox Tkinter application."""
    root = tk.Tk()
    PySmartApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

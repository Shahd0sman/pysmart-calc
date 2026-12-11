"""Unit tests for PySmart Calc & Code Sandbox core engine, patterns, inspector, metaprogramming, and reports."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

# Ensure `pysmart/` modules are importable regardless of test runner cwd.
_PYSMART_DIR = Path(__file__).resolve().parents[1]
if str(_PYSMART_DIR) not in sys.path:
    sys.path.insert(0, str(_PYSMART_DIR))

from core_language import Interpreter, RuntimeEnvironment, fact  # noqa: E402
from custom_functions import CustomFunctionRegistry, DynamicFunctionMeta, exec_function_snippet  # noqa: E402
from inspector import (  # noqa: E402
    UndoManager,
    collect_garbage,
    compare_shallow_vs_deep,
    demonstrate_reference_cycle,
    get_gc_status,
    history as snapshot_history,
    inspect_bytecode,
    inspect_bytecode_details,
    inspect_variables_memory,
    memory_id,
    run_gc_collect,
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
    operation_counter,
    time_it,
)
from reports import SessionReport, VariableSummary, persist_exportable, render_exportable  # noqa: E402


class TestCoreLanguage(unittest.TestCase):
    def setUp(self) -> None:
        self.env = RuntimeEnvironment()

    def test_arithmetic_and_precedence(self) -> None:
        self.assertEqual(self.env.execute("3 + 5 * (10 - 4) / 2"), 18.0)
        self.assertEqual(self.env.execute("2 ** 3 ** 2"), 512)
        self.assertEqual(self.env.execute("-5 + 12 // 5 + 10 % 3"), -2)

    def test_variables_and_multiline_program(self) -> None:
        result = self.env.execute("x = 10\ny = x * 2\ny")
        self.assertEqual(result, 20)
        self.assertEqual(self.env.storage["x"], 10)
        self.assertEqual(self.env.storage["y"], 20)

    def test_fact_function(self) -> None:
        self.assertEqual(fact(0), 1)
        self.assertEqual(fact(5), 120)
        self.assertEqual(self.env.execute("fact(5) + 10"), 130)
        with self.assertRaises(ValueError):
            fact(-1)
        with self.assertRaises(ValueError):
            fact(2.5)

    def test_clear_errors_for_syntax_undefined_and_div_zero(self) -> None:
        with self.assertRaises(ValueError):
            self.env.execute("10 + * 2")
        with self.assertRaises(NameError):
            self.env.execute("missing_var + 1")
        with self.assertRaises(ZeroDivisionError):
            self.env.execute("10 / 0")
        with self.assertRaises(ZeroDivisionError):
            self.env.execute("10 // 0")
        with self.assertRaises(ZeroDivisionError):
            self.env.execute("10 % 0")


class TestUndoAndMemory(unittest.TestCase):
    def test_snapshot_undo_and_redo(self) -> None:
        env = RuntimeEnvironment()
        undo_mgr = UndoManager()

        undo_mgr.push_snapshot(env.get_state(), label="init")
        env.execute("x = 10")
        undo_mgr.push_snapshot(env.get_state(), label="x=10")
        env.execute("x = 99")
        self.assertEqual(env.get("x"), 99)

        env.restore_state(undo_mgr.undo(env.get_state()))
        self.assertEqual(env.get("x"), 10)
        self.assertTrue(undo_mgr.can_redo())

        env.restore_state(undo_mgr.undo(env.get_state()))
        self.assertFalse(env.has_var("x"))

        env.restore_state(undo_mgr.redo(env.get_state()))
        self.assertEqual(env.get("x"), 10)

    def test_module_snapshot_undo_collect_garbage_and_memory_id(self) -> None:
        snapshot_history.clear()
        live_storage: dict[str, object] = {"x": 10, "items": [1, 2]}
        self.assertEqual(memory_id(live_storage), id(live_storage))

        snap = snapshot(live_storage)
        self.assertEqual(len(snapshot_history), 1)
        self.assertIsNot(snap["items"], live_storage["items"])

        # Mutate live storage; snapshot in history must stay isolated.
        live_storage["x"] = 99
        live_storage["items"].append(3)  # type: ignore[union-attr]

        restored = undo()
        self.assertEqual(len(snapshot_history), 0)
        self.assertEqual(restored, {"x": 10, "items": [1, 2]})
        self.assertIsNot(restored, live_storage)
        self.assertIsNot(restored["items"], live_storage["items"])

        collected = collect_garbage()
        self.assertIsInstance(collected, int)
        self.assertGreaterEqual(collected, 0)

    def test_shallow_vs_deep_copy_and_gc_helpers(self) -> None:
        comp = compare_shallow_vs_deep({"items": [1, 2, 3]})
        self.assertTrue(comp["nested_comparisons"]["items"]["shallow_shares_ref"])
        self.assertFalse(comp["nested_comparisons"]["items"]["deep_shares_ref"])

        env = RuntimeEnvironment()
        env.execute("alpha = 42")
        mem_info = inspect_variables_memory(env.storage)
        names = {m.name for m in mem_info}
        self.assertIn("alpha", names)

        gc_status = get_gc_status()
        self.assertIn("counts", gc_status)
        gc_result = run_gc_collect(2)
        self.assertIn("collected", gc_result)

        cycle_result = demonstrate_reference_cycle()
        self.assertGreaterEqual(cycle_result["objects_reclaimed"], 2)


class TestPatternsBytecodeAndMetaprogramming(unittest.TestCase):
    def test_time_it_log_activity_and_operation_counter(self) -> None:
        inc, get_count = operation_counter(0)
        self.assertEqual(get_count(), 0)
        self.assertEqual(inc(1), 1)
        self.assertEqual(inc(2), 3)
        self.assertEqual(get_count(), 3)
        closure_info = inspect_closure_state(inc)
        self.assertEqual(closure_info["bindings"]["count"], 3)

        local_log: list[str] = []
        timings_before = len(TIMING_LOG)

        @log_activity(local_log)
        @time_it
        def add(a: int, b: int) -> int:
            return a + b

        self.assertEqual(add(2, 3), 5)
        self.assertGreaterEqual(add.last_elapsed, 0.0)  # type: ignore[attr-defined]
        self.assertEqual(len(TIMING_LOG), timings_before + 1)
        self.assertEqual(len(local_log), 1)
        self.assertIn("add(2, 3)", local_log[0])

    def test_button_dispatch_table_and_text_file_storage_abc(self) -> None:
        calls: list[str] = []
        table = build_button_dispatch_table(
            {
                "run": lambda: calls.append("run"),
                "undo": lambda: calls.append("undo"),
                "clear": lambda: calls.append("clear"),
                "export": lambda: calls.append("export"),
                "gc": lambda: calls.append("gc"),
                "tax": lambda: calls.append("tax"),
            }
        )
        dispatch_button_action(table, "run")
        dispatch_button_action(table, "tax")
        self.assertEqual(calls, ["run", "tax"])

        with self.assertRaises(TypeError):
            StorageHandler()  # type: ignore[abstract]

        with tempfile.TemporaryDirectory() as tmp_dir:
            log_path = Path(tmp_dir) / "activity.txt"
            storage = TextFileStorage(log_path)
            self.assertIsInstance(storage, StorageHandler)
            storage.save(["[2026-12-11] run", "[2026-12-11] tax"])
            content = storage.read()
            self.assertIn("run", content)
            self.assertIn("tax", content)

    def test_custom_function_exec_type_and_bytecode(self) -> None:
        env = RuntimeEnvironment()
        registry = CustomFunctionRegistry(runtime_env=env)
        rec = registry.create_and_register("hyp", "a, b", "sqrt(a ** 2 + b ** 2)")
        rec_plain = registry.create_and_register("double", "x", "x * 2", use_type_class=False)

        self.assertIn(type(rec.wrapper_instance).__name__, DynamicFunctionMeta.registry)
        self.assertAlmostEqual(env.execute("hyp(3, 4)"), 5.0)
        self.assertEqual(env.execute("double(21)"), 42)
        self.assertIsNone(rec_plain.wrapper_instance)

        # Unsafe constructs are rejected before exec().
        with self.assertRaises(ValueError):
            registry.create_and_register("bad", "x", "__import__('os')")
        with self.assertRaises(ValueError):
            registry.create_and_register("bad2", "x", "import os\nreturn x")

        bc_custom_str = inspect_bytecode(rec.callable_target)
        self.assertIn("co_varnames", bc_custom_str)
        self.assertIn("co_stacksize", bc_custom_str)
        self.assertIn("OpCode", bc_custom_str)

        bc_double_str = inspect_bytecode(rec_plain.callable_target)
        self.assertIn("('x',)", bc_double_str)

        bc_fact_str = inspect_bytecode(fact)
        self.assertIn("res", bc_fact_str)
        self.assertIn("co_stacksize", bc_fact_str)

        bc_visit_str = inspect_bytecode(Interpreter.visit_BinOp)
        self.assertGreater(len(bc_visit_str), 0)
        self.assertIn("co_varnames", bc_visit_str)

        fn_name, fn_obj = exec_function_snippet("def square(n):\n    return n * n")
        self.assertEqual(fn_name, "square")
        self.assertEqual(fn_obj(6), 36)
        self.assertIn("RETURN_VALUE", inspect_bytecode(fn_obj))

        bc_fact = inspect_bytecode_details(fact)
        self.assertEqual(bc_fact.target_name, "fact")
        self.assertIn("res", bc_fact.co_varnames)

        bc_sample = inspect_bytecode_details(sample_function)
        self.assertEqual(bc_sample.target_name, "sample_function")

        bc_source = inspect_bytecode_details("x + y * 2")
        self.assertGreater(len(bc_source.instructions), 0)

        self.assertTrue(registry.remove("hyp"))
        with self.assertRaises(NameError):
            env.execute("hyp(3, 4)")

    def test_reports_implement_exportable_protocol(self) -> None:
        env = RuntimeEnvironment()
        env.execute("x = 7")
        report = SessionReport(runtime_env=env, custom_function_names=["hyp"], undo_depth=1, redo_depth=0)
        self.assertIsInstance(report, Exportable)
        self.assertTrue(all(isinstance(vs, Exportable) for vs in report.variable_summaries))

        rendered = render_exportable(report)
        self.assertIn("PySmart Calc & Code Sandbox Session Report", rendered)
        self.assertIsInstance(VariableSummary("x", 7, "int", hex(id(7)), 28, 1), Exportable)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "report.txt"
            storage = TextFileStorage(out_path)
            persist_exportable(report, storage)
            self.assertIn("PySmart Calc & Code Sandbox Session Report", storage.read())
        self.assertGreater(len(ACTIVITY_LOG), 0)


if __name__ == "__main__":
    unittest.main()

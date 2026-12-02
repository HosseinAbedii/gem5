"""Regression tests for recorded hardware diagrams and run progress."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

import architecture
import runner
from catalog import BINARIES, LESSONS, expand
from internals import recorded_hardware
from measure import measured_core_activity


class StudyViews(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        self.parameters = expand(LESSONS["ram"]["template"])[1][0]

    def _recorded_config(self):
        directory = self.tmp / "case"
        directory.mkdir()
        (directory / "config.ini").write_text(
            """[board]
cache_line_size = 128

[board.processor.cores0.core]
fetchWidth = 6
decodeWidth = 4
renameWidth = 4
issueWidth = 5
commitWidth = 3
numROBEntries = 96
LQEntries = 24
decodeInputWidth = 2
fetch2ToDecodeForwardDelay = 2
decodeToExecuteForwardDelay = 1
width = 1

[board.processor.cores0.core.instQueues]
numEntries = 20

[board.cache_hierarchy.l1icaches]
size = 32768
assoc = 8

[board.cache_hierarchy.l1dcaches]
size = 16384
assoc = 4

[board.cache_hierarchy.l2cache]
size = 262144
assoc = 8

[board.cache_hierarchy.extra_l2]
size = 262144
assoc = 8

[board.memory.mem_ctrl0.dram]
ranks_per_channel = 2
banks_per_rank = 16
bank_groups_per_rank = 4
page_policy = OpenPage

[board.memory.mem_ctrl1.dram]
ranks_per_channel = 2
banks_per_rank = 16
bank_groups_per_rank = 4
page_policy = OpenPage
""",
            encoding="utf-8",
        )
        return directory

    def test_recorded_hardware_reads_instantiated_cpu_cache_and_dram(self):
        actual = recorded_hardware(self._recorded_config())

        self.assertEqual(actual["line"], 128)
        self.assertEqual(actual["cache"], {
            "l1i": (32768, 8, 1),
            "l1d": (16384, 4, 1),
            "l2": (524288, 8, 2),
        })
        self.assertEqual(actual["dram"], {
            "channels": 2, "ranks": 2, "banks": 16, "groups": 4, "policy": "OpenPage",
        })
        self.assertEqual(actual["cpu"], {
            "native_fetchWidth": 6,
            "native_decodeWidth": 4,
            "native_renameWidth": 4,
            "issue_width": 5,
            "commit_width": 3,
            "rob": 96,
            "lq": 24,
            "minor_width": 2,
            "fetch_delay": 2,
            "decode_delay": 1,
            "atomic_width": 1,
            "iq": 20,
        })

    def test_scene_uses_recorded_geometry_and_actual_cpu_overrides(self):
        actual = recorded_hardware(self._recorded_config())
        parameters = {
            **self.parameters,
            "cpu": "o3",
            "processor_name": "Recorded O3", "processor_class": "RiscvO3CPU",
            "native_fetchWidth": 1,
            "native_decodeWidth": 1,
            "native_renameWidth": 1,
            "issue_width": 1,
            "commit_width": 1,
            "iq": 1,
            "lq": 1,
            "rob": 1,
        }

        view = architecture.scene("ram", parameters, "l1d_kib", actual)
        self.assertEqual(view["hardware_source"], "recorded")

        cpu_text = [mark[3] for mark in view["internals"]["cpu"]["marks"] if mark[0] == "text"]
        for value in ("6 / cyc", "4 / cyc", "5 / cyc", "3 / cyc", "20", "24", "96"):
            with self.subTest(cpu_value=value):
                self.assertIn(value, cpu_text)

        expected_geometry = {
            "l1i": {"32 KiB", "32", "8", "128 B"},
            "l1d": {"16 KiB", "32", "4", "128 B"},
            "l2": {"512 KiB", "256", "8", "128 B", "2"},
        }
        for level, expected in expected_geometry.items():
            facts = {value for _, value in view["internals"][level]["facts"]}
            with self.subTest(cache_level=level):
                self.assertTrue(expected.issubset(facts), facts)

        dram_facts = {value for _, value in view["internals"]["ram"]["facts"]}
        self.assertTrue({"2", "16", "4", "OpenPage"}.issubset(dram_facts), dram_facts)

    def test_hello_scene_shows_direct_memory_without_cache_sets(self):
        parameters = expand(LESSONS["hello"]["template"])[1][0]
        view = architecture.scene("hello", parameters, "clock_mhz")

        self.assertEqual(view["hardware_source"], "settings")
        for level in ("l1i", "l1d", "l2"):
            with self.subTest(cache_level=level):
                diagram = view["internals"][level]
                self.assertEqual(diagram["facts"], [])
                self.assertEqual(diagram["metrics"], [])
                labels = [mark[3] for mark in diagram["marks"] if mark[0] == "text"]
                self.assertIn("CPU", labels)
                self.assertIn("DRAM", labels)

    def test_core_activity_maps_single_and_multicore_prefixes(self):
        for count in (1, 2, 4):
            with self.subTest(count=count):
                stats = {"simInsts": "9999", "hostTickRate": "123456"}
                expected = []
                for index in range(count):
                    prefix = ("board.processor.cores.core" if count == 1
                              else f"board.processor.cores{index}.core")
                    cycles = 100 + 100 * index
                    instructions = 50 + 25 * index
                    stats[prefix + ".numCycles"] = str(cycles)
                    stats[prefix + ".commitStats0.numInsts"] = str(instructions)
                    expected.append({
                        "core": index,
                        "cycles": cycles,
                        "instructions": instructions,
                        "ipc": instructions / cycles,
                    })
                self.assertEqual(measured_core_activity(stats, count), expected)

    def test_core_activity_uses_only_per_core_instruction_counters(self):
        stats = {
            "board.processor.cores0.core.numCycles": "10",
            "board.processor.cores0.core.committedInsts": "5",
            "board.processor.cores1.core.numCycles": "0",
            "board.processor.cores1.core.thread_0.numInsts": "9",
            "simInsts": "14",
            "hostInstRate": "4000",
        }
        self.assertEqual(measured_core_activity(stats, 2), [
            {"core": 0, "cycles": 10, "instructions": 5, "ipc": 0.5},
            {"core": 1, "cycles": 0, "instructions": 9, "ipc": None},
        ])

    def test_core_activity_preserves_missing_values_and_single_core_fallback(self):
        absent = measured_core_activity({"simInsts": "90", "hostTickRate": "10"}, 2)
        self.assertEqual(absent, [
            {"core": 0, "cycles": None, "instructions": None, "ipc": None},
            {"core": 1, "cycles": None, "instructions": None, "ipc": None},
        ])

        single = measured_core_activity({
            "board.processor.cores.core.numCycles": "8",
            "simInsts": "20",
        }, 1)
        self.assertEqual(single, [
            {"core": 0, "cycles": 8, "instructions": 20, "ipc": 2.5},
        ])


    def _prepare_run(self, lesson):
        doc = copy.deepcopy(LESSONS[lesson]["template"])
        binary = BINARIES[LESSONS[lesson]["workload"]]
        binary_path = self.fake_root / "bin" / binary
        binary_path.parent.mkdir(parents=True, exist_ok=True)
        binary_path.write_bytes(b"mock workload")
        return runner.new_run(self.output, doc, {"ready": True, "path": "mock-gem5", "version": "26.0"})

    def test_successful_energy_run_records_replay_and_completion(self):
        self.fake_root = self.tmp / "install"
        self.output = self.tmp / "runs"
        self.output.mkdir()

        with patch.object(runner, "ROOT", self.fake_root):
            prepared = self._prepare_run("energy")
            with patch.object(runner, "invoke") as invoke, \
                    patch.object(runner, "read_case", return_value=({"cycles": 12}, {"finalTick": 400, "simTicks": 250})), \
                    patch.object(runner, "energy_metrics", return_value={"cache_nj": 5}), \
                    patch("report.make_reports") as make_reports:
                state = runner.run_experiment(prepared)

        phases = [event["phase"] for event in state["events"]]
        cases = len(prepared[2])
        expected = ["queued", "prepare"] + [
            phase for _ in range(cases) for phase in ("simulate", "measure", "replay", "case_done")
        ] + ["report", "complete"]
        self.assertEqual(phases, expected)
        self.assertEqual(state["status"], "complete")
        self.assertEqual(state["done"], cases)
        self.assertEqual(invoke.call_count, cases * 2)
        make_reports.assert_called_once()

    def test_measurement_failure_records_failed_phase_and_skips_report(self):
        self.fake_root = self.tmp / "install"
        self.output = self.tmp / "runs"
        self.output.mkdir()

        with patch.object(runner, "ROOT", self.fake_root):
            prepared = self._prepare_run("ram")
            with patch.object(runner, "invoke") as invoke, \
                    patch.object(runner, "read_case", side_effect=ValueError("bad stats")), \
                    patch("report.make_reports") as make_reports:
                state = runner.run_experiment(prepared)

        phases = [event["phase"] for event in state["events"]]
        self.assertEqual(phases, ["queued", "prepare", "simulate", "measure", "failed"])
        self.assertEqual(state["status"], "failed")
        self.assertIn("bad stats", state["message"])
        invoke.assert_called_once()
        make_reports.assert_not_called()


if __name__ == "__main__":
    unittest.main()

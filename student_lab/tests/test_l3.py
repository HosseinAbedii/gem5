"""Focused regressions for the L3 lesson and scene."""
import copy
import configparser
import sys
import unittest
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

import architecture
from catalog import FIELDS, LESSONS, expand
from measure import l3_metrics


class L3Lesson(unittest.TestCase):
    def test_l3_field_defaults_comparison_and_legacy_off(self):
        expected = {
            "l3_kib": 0,
            "l3_assoc": 16,
            "l3_cycles": 24,
            "l3_mshrs": 32,
            "l3_replacement": "lru",
        }
        for name, value in expected.items():
            with self.subTest(field=name):
                self.assertEqual(FIELDS[name]["default"], value)
                if name != "l3_replacement":
                    self.assertIs(type(FIELDS[name]["default"]), int)
        self.assertEqual(set(FIELDS["l3_replacement"]["options"]), {"lru", "fifo", "random"})

        template = LESSONS["l3"]["template"]
        self.assertEqual(template["sweep"]["l3_kib"], [0, 256, 1024])

        legacy = {"version": 1, "lesson": "ram", "parameters": {}, "sweep": {}}
        _, cases = expand(legacy)
        self.assertTrue(cases)
        self.assertTrue(all(case["l3_kib"] == 0 for case in cases))

    def _comparison_cases(self):
        doc = copy.deepcopy(LESSONS["l3"]["template"])
        doc["sweep"] = {"l3_kib": [0, 256]}
        _, cases = expand(doc)
        return {case["l3_kib"]: case for case in cases}

    def test_scene_shows_l2_bypass_and_enabled_l3_geometry(self):
        cases = self._comparison_cases()
        off = architecture.scene("l3", cases[0], "l3_kib")
        on = architecture.scene("l3", cases[256], "l3_kib")

        self.assertIn("l3", off["internals"])
        self.assertIn("l3", on["internals"])
        off_walk = off["walk"]
        self.assertNotIn("l3", off_walk)
        off_l2 = off_walk.index("l2")
        self.assertEqual(off_walk[off_l2 + 1], "dram")
        on_walk = on["walk"]
        on_l2 = on_walk.index("l2")
        self.assertEqual(on_walk[on_l2:on_l2 + 3], ["l2", "l3", "dram"])

        facts = {value for _, value in on["internals"]["l3"]["facts"]}
        parameters = cases[256]
        expected_sets = (parameters["l3_kib"] * 1024
                         // (parameters["l3_assoc"] * parameters["cache_line_b"]))
        self.assertIn(f"{parameters['l3_kib']} KiB", facts)
        self.assertIn(str(expected_sets), facts)
        self.assertIn(str(parameters["l3_assoc"]), facts)
        self.assertIn(f"{parameters['cache_line_b']} B", facts)

    def test_recorded_l3_hardware_overrides_settings(self):
        parameters = self._comparison_cases()[256]
        actual = {"cache": {"l3": (512 * 1024, 8, 1)}, "line": 128}

        view = architecture.scene("l3", parameters, "l3_kib", actual)
        self.assertEqual(view["hardware_source"], "recorded")
        facts = {value for _, value in view["internals"]["l3"]["facts"]}
        self.assertIn("512 KiB", facts)
        self.assertIn("512", facts)
        self.assertIn("8", facts)
        self.assertIn("128 B", facts)
        self.assertNotIn("256 KiB", facts)
        self.assertNotIn("256", facts)
        self.assertNotIn("16", facts)
        self.assertNotIn("64 B", facts)

    def test_l3_metrics_handle_disabled_and_missing_zero_counters(self):
        parameters = {
            "cpu": "timing",
            "l3_kib": 256,
            "l3_assoc": 16,
            "l3_cycles": 24,
            "l3_mshrs": 32,
            "l3_replacement": "lru",
            "banks": 1,
        }
        self.assertEqual(l3_metrics(configparser.ConfigParser(), {},
                                    {**parameters, "l3_kib": 0}, 1e12), {})

        cfg = configparser.ConfigParser()
        cfg.read_dict({
            "board.cache_hierarchy.l3cache": {
                "type": "Cache",
                "size": "262144",
                "assoc": "16",
                "mshrs": "32",
                "tag_latency": "24",
                "data_latency": "24",
                "response_latency": "24",
                "replacement_policy": "board.cache_hierarchy.l3replacement_policy",
                "cpu_side": "board.cache_hierarchy.l3bus.mem_side_ports",
                "mem_side": "board.cache_hierarchy.membus.cpu_side_ports",
            },
            "board.cache_hierarchy.l3replacement_policy": {"type": "LRURP"},
            "board.cache_hierarchy.l2cache": {
                "mem_side": "board.cache_hierarchy.l3bus.cpu_side_ports[0]",
            },
        })
        self.assertEqual(l3_metrics(cfg, {}, parameters, 1e12), {
            "l3_accesses": 0,
            "l3_hits": 0,
            "l3_misses": 0,
            "l3_hit_rate": None,
            "l3_miss_latency_ns": None,
        })

        name = "board.cache_hierarchy.l3cache"
        stats = {
            name + ".demandHits::total": "7",
            name + ".demandMisses::total": "3",
            name + ".demandAccesses::total": "10",
            name + ".demandMissLatency::total": "6000",
        }
        self.assertEqual(l3_metrics(cfg, stats, parameters, 1e12), {
            "l3_accesses": 10,
            "l3_hits": 7,
            "l3_misses": 3,
            "l3_hit_rate": 70.0,
            "l3_miss_latency_ns": 2.0,
        })

    def test_non_caching_cpu_is_valid_with_l3_off_but_rejected_when_enabled(self):
        off = copy.deepcopy(LESSONS["l3"]["template"])
        off["parameters"]["cpu"] = "noncaching"
        off["sweep"] = {"l3_kib": [0]}
        expand(off)

        fixed_on = copy.deepcopy(off)
        fixed_on["sweep"] = {"l3_kib": [256]}
        with self.assertRaises(ValueError):
            expand(fixed_on)

    def test_non_caching_cpu_is_rejected_in_a_mixed_cpu_comparison(self):
        mixed = copy.deepcopy(LESSONS["l3"]["template"])
        mixed["sweep"] = {
            "cpu": ["timing", "noncaching"],
            "l3_kib": [0, 256],
        }
        with self.assertRaises(ValueError):
            expand(mixed)


if __name__ == "__main__":
    unittest.main()

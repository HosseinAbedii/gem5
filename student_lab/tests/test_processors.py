"""Regression cases for processor identity, configuration precedence and raw stats."""
import copy
import json
import sys
import unittest
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
from catalog import expand
from processors import measure_counters, stat_key, verify


class StudentProcessors(unittest.TestCase):
    def setUp(self):
        self.example = json.loads((LAB/"examples/o3-custom-processors.json").read_text())

    def test_two_instances_of_one_class_keep_their_own_identity(self):
        experiment, cases = expand(self.example)
        self.assertEqual([p["cpu"] for p in cases], ["o3", "o3"])
        self.assertEqual([p["commit_width"] for p in cases], [2, 8])
        ids = [p["processor_id"] for p in cases]
        self.assertNotEqual(*ids)
        self.assertEqual(experiment["sweep"]["cpu"], ids)
        self.assertEqual(expand(experiment, {}), (experiment, cases))
        experiment["sweep"]["commit_width"] = [5]
        self.assertEqual([p["commit_width"] for p in expand(experiment)[1]], [5, 5])

    def test_editing_exported_json_creates_a_new_identity(self):
        original, _ = expand(self.example)
        revision = copy.deepcopy(original)
        before = original["parameters"]["cpu"]
        revision["processors"][before]["parameters"]["commit_width"] = 4
        revised, cases = expand(revision, original["processors"])
        after = revised["parameters"]["cpu"]
        self.assertNotEqual(before, after)
        self.assertEqual((expand(original)[1][0]["commit_width"], cases[0]["commit_width"]), (2, 4))
        self.assertEqual(revised["sweep"]["cpu"][0], after)

    def test_only_parameters_present_on_the_connected_class_run(self):
        profile = self.example["processors"]["user_o3_two"]
        actual = {"RiscvO3CPU": {"family":"o3", "config_type":"BaseO3CPU", "native":{"fetchWidth":[1,16]}}}
        verify(profile, actual)
        for changes in ({"simobject":"MissingCore"}, {"native":{"myWidth":4}}, {"native":{"fetchWidth":17}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verify({**profile, **changes}, actual)
        with self.assertRaises(ValueError):
            expand({**self.example, "lesson":"parallel_roi", "parameters":{"cpu":"user_o3_two"}})

    def test_an_absent_or_nonfinite_counter_is_distinct_from_zero(self):
        core = "board.processor.cores0.core"
        profile = {"counters":["numCycles", "missing", "idle", "rate"]}
        stats = {core+".numCycles":"42", core+".idle":"0", core+".rate":"nan",
                 "board.processor.cores1.core.missing":"5"}
        values = measure_counters(profile, stats, core)
        self.assertEqual([values[stat_key(s)] for s in profile["counters"]], [42, None, 0, None])


if __name__ == "__main__":
    unittest.main()

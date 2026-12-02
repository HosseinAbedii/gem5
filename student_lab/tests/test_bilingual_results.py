"""Keep saved measurements, user-defined names and machine keys stable across languages."""
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalog import FIELDS, LESSONS, expand
from i18n import saved_message, using_language
from report import localized_result


class BilingualResults(unittest.TestCase):
    def test_request_languages_do_not_change_templates_or_other_requests(self):
        def read(code):
            with using_language(code):
                return FIELDS["cache_line_b"]["label"], expand(LESSONS["ram"]["template"])

        with ThreadPoolExecutor() as pool:
            fa, en = list(pool.map(read, ["fa", "en"]))
        self.assertNotEqual(fa[0], en[0])
        self.assertEqual(fa[1], en[1])
        self.assertEqual(FIELDS["cache_line_b"]["label"], fa[0])

    def test_memory_settings_validate_before_launch(self):
        for lesson, setting, rejected in (("ram", "mem_channels", 3), ("ram", "ram_mib", 129),
                                          ("cache_workshop", "cache_line_b", 96)):
            with self.subTest(setting=setting):
                template = LESSONS[lesson]["template"]
                with self.assertRaises(ValueError):
                    expand({**template, "sweep": {setting: [rejected]}})

    def test_archived_counter_definitions_can_be_translated_without_renaming_a_processor(self):
        import json
        from processors import metric_definitions
        example = Path(__file__).resolve().parents[1]/"examples/o3-custom-processors.json"
        doc = json.loads(example.read_text())
        profile = next(iter(doc["processors"].values()))
        profile["name"] = "حافظهٔ اصلی"
        experiment, cases = expand(doc)
        report = {"experiment": experiment, "workload": "roi",
                  "metric_definitions": metric_definitions(experiment["processors"].values()),
                  "rows": [dict(case=i, settings={"cpu": p["processor_id"]}, parameters=p,
                                metrics={"time_us": 10*i}) for i, p in enumerate(cases, 1)]}
        with using_language("en"):
            translated = localized_result(report)
            self.assertEqual(translated["rows"], report["rows"])
            self.assertIn("حافظهٔ اصلی", [p.get("processor_name") for p in cases])
            self.assertEqual(translated["recorded_language"], "fa")
            self.assertEqual(translated["language"], "en")
            self.assertNotEqual(translated["metric_definitions"], report["metric_definitions"])
            self.assertIn("simulated time", translated["observation"])
            self.assertIn("2", saved_message("شبیه‌سازی حالت 2 از 3"))
            self.assertEqual(saved_message("unmodified simulator diagnostic"), "unmodified simulator diagnostic")

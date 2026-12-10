"""Regression coverage for saved runs and classroom comparisons."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from architecture import default_field
from catalog import LESSONS, expand
from i18n import using_language
from lab import Handler
from report import observation
from runner import dump, history, new_run, read_result, status


class RunRecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.directory, _, _, self.state = new_run(
            self.root, LESSONS["cache"]["template"], {"ready": True}
        )

    def test_unreadable_history_entry_preserves_other_runs(self):
        broken = self.root / "20200101-000000-01234567"
        broken.mkdir()
        record = broken / "status.json"
        for content in ("{", "[]", "{}"):
            with self.subTest(content=content), using_language("en"):
                record.write_text(content)
                entries = {s["id"]: s["status"] for s in history(self.root)}
                self.assertEqual(entries, {broken.name: "unreadable", self.directory.name: "queued"})
                with self.assertRaisesRegex(ValueError, "status file"):
                    status(broken)

    def test_damaged_result_has_a_localized_message(self):
        for value in (None, {}, {"rows": []}):
            with self.subTest(value=value), using_language("en"):
                dump(self.directory / "result.json", value)
                with self.assertRaisesRegex(ValueError, "result file"):
                    read_result(self.directory)

    def test_stopped_run_can_download_partial_reports_without_result_json(self):
        self.state.update(status="cancelled", phase="cancelled")
        dump(self.directory / "status.json", self.state)
        (self.directory / "chart-time_us.svg").write_bytes(b"<svg/>")
        handler = Mock(wfile=io.BytesIO())
        Handler.bundle(handler, self.directory)
        with ZipFile(handler.wfile) as archive:
            self.assertEqual(archive.read("chart-time_us.svg"), b"<svg/>")
            self.assertIn("experiment.json", archive.namelist())
        handler.app.artifact_path.assert_not_called()


class ComparisonTests(unittest.TestCase):
    def test_single_value_first_axis_finds_actual_change(self):
        doc, _ = expand({**LESSONS["cache"]["template"], "sweep":{"clock_mhz":[1000], "l1d_kib":[8, 32]}})
        rows = [dict(case=i, settings={"clock_mhz":1000, "l1d_kib":size}, metrics={"time_us":elapsed})
                for i, size, elapsed in ((1,8,10), (2,32,8))]
        self.assertEqual(default_field(doc), "l1d_kib")
        with using_language("en"):
            self.assertIn("20", observation({"experiment":doc, "rows":rows}))

    def test_noncaching_l3_omits_inactive_cache_inputs(self):
        template = LESSONS["l3"]["template"]
        doc = {**template, "parameters":{**template["parameters"], "cpu":"noncaching"}, "sweep":{}}
        normalized, _ = expand(doc)
        self.assertNotIn("l2_kib", normalized["parameters"])
        self.assertIn("ram_mib", normalized["parameters"])
        with self.assertRaises(ValueError):
            expand({**doc, "sweep":{"banks":[1,2]}})
